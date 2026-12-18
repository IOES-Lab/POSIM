# Cable umbilical y cabrestante del BlueROV2

Cuando la tensión en la guía libera el freno, el cabrestante de superficie suelta cable. Si el ROV da la vuelta, el cable sobrante se queda en el agua hasta que ordenes la recogida.

<figure><video controls preload="none" playsinline aria-label="Paso del BlueROV2 por el túnel a la ida y a la vuelta" width="1600" height="926" poster="{{ASSET_PREFIX}}media/tether/stern.jpg" src="{{ASSET_PREFIX}}media/tether/es/tunnel.mp4"></video><figcaption>Reproducción en Gazebo con ArduSub SITL y sonar multihaz. Una vez que la popa sale del túnel, el ROV gira 180° y vuelve a atravesarlo en marcha adelante. Observa cómo se pliega el cable amarillo en la corriente transversal con la recogida desactivada.</figcaption></figure>

## Prueba el cabrestante

El [mundo de ejemplo](https://github.com/IOES-Lab/POSIM/blob/main/gazebo/posim_gz_tether/examples/bluerov2_tether.sdf) permite probar el cabrestante por separado. Un BlueROV2 lastrado se hunde por su propio peso y tira del cable a través de la guía. El ejemplo utiliza un solo cuerpo y funciona sin túnel, piloto automático ni sonar.

Prepara [dos terminales](terminals.md). Para compilar en el espacio de trabajo de POSIM, necesitas Cargo y Rust. Carga el entorno del espacio de trabajo en cada terminal.

{{CODE:tether:0}}

Inicia Gazebo. Observa cómo se extiende el cable desde la guía naranja de popa al descender el ROV.

{{CODE:tether:1}}

<figure><img src="{{ASSET_PREFIX}}media/tether/bluerov2.png" width="420" loading="lazy" alt="Cable amarillo entre la guía de superficie y la popa del BlueROV2 durante el descenso"></figure>

Espera a que el ROV se pose en el fondo. En una segunda terminal, consulta el estado, inicia la recogida y vuelve a consultar el estado mientras sube el ROV.

{{CODE:tether:2}}

Espera a que `mode` pase a `min`. Suelta el cabrestante para que el vehículo vuelva a descender.

{{CODE:tether:3}}

## Plantilla SDF

Coloca este plugin dentro del elemento `<model>` del vehículo. Define `anchor` en coordenadas del mundo. Para `attachment` y `hull_center`, usa el sistema de referencia de `link_name`. Expresa las tres posiciones en metros. Sitúa los extremos en puntos distintos y elige un valor de `initial_length` suficiente para cubrir la distancia entre ellos. El límite de cable que se puede soltar es de 300 m. Coloca el punto de unión fuera de la caja de colisión del casco, a una distancia de la superficie mayor que el radio del cable.

{{CODE:tether:4}}

Con estos valores, el cable se hunde. Calibra los parámetros para tu cable. Usa `diameter` en los cálculos físicos. Con un valor positivo de `visual_diameter`, Gazebo dibuja el cable mediante `MarkerManager`. Si creas tu propio mundo, conserva ese plugin de la interfaz gráfica.

## Cómo transmite el cable las cargas al ROV

- **Peso y empuje.** La carga hacia abajo por metro es `(mass_per_m − density × displaced_area) × 9.81` N/m. Si es negativa, el cable asciende. Mide por separado la masa en seco y el volumen desplazado por metro. La masa añadida aumenta la inercia en `added_mass × density × displaced_area` kg/m.
- **Corriente.** El código en Rust descompone la velocidad del agua respecto al cable en movimiento en sus componentes normal y tangencial. La resistencia cuadrática en cada dirección depende de `cd_normal` y `cd_tangent`, respectivamente. Define `current` según los ejes del mundo (m/s) o publica un mensaje `gz.msgs.Vector3d` en `/ocean_current` para sustituir ese valor.
- **Alargamiento y flexión.** El solucionador añade o retira segmentos en la guía. Resuelve un sistema tridiagonal de restricciones axiales con rigidez `ea` (N) y tiene en cuenta la rigidez a flexión `ei` (N·m²). Al reducir `spacing` (m), se representan curvas más cerradas y aumenta el coste de cálculo. Antes de usar un cable más largo, reduce la separación y el paso de tiempo `substep` (s) y vuelve a comprobar la tensión máxima y los contactos.
- **Torsión.** El solucionador transporta un sistema de referencia a lo largo del cable y mide el giro de la guía de popa respecto a él. El par de restitución sobre el eje del último segmento es `−gj × twist / length` (N·m). Un cambio de rumbo de 180° no implica necesariamente media vuelta de torsión.

Antes de cada actualización de la física, el [adaptador de Gazebo](https://github.com/IOES-Lab/POSIM/blob/main/gazebo/posim_gz_tether/src/TetherSystem.cc) envía la posición y la orientación de la guía de popa al [solucionador en Rust](https://github.com/IOES-Lab/POSIM/tree/main/gazebo/posim_gz_tether/src). Con `AddWorldWrench` aplica la fuerza y el par resultantes en el punto de unión.

## Interpreta las señales del cabrestante y de contacto

El tópico `status` transmite mensajes `gz.msgs.Param`. Si cambias el nombre del modelo, sustituye `bluerov2` en los comandos.

| Señal | Interpretación |
| --- | --- |
| `mode`, `length` | Al alcanzar `payout_on` (N), el tambor empieza a soltar cable. Por debajo de `payout_off`, se frena hasta detenerse. `max` indica que se ha soltado todo el cable disponible. La longitud se expresa en metros. |
| `anchor_N`, `peak_N` | Carga media en la guía y tensión máxima de los segmentos durante el paso de simulación. La recogida se ralentiza con la carga, se interrumpe al alcanzar `retrieve_limit` y se reanuda al disminuir la carga. Termina al llegar a `min_length`. |
| `floor_drag_N`, `self_N`, `hull_N` | Fuerzas de fricción con el fondo, de autocontacto del cable y de contacto con el casco. Ajusta `floor_z` a la altura del fondo y define las dimensiones de la caja que se mueve con el casco mediante `hull_size`. |
| `twist`, `wrap` | Torsión axial con signo y medida local de la flexión alrededor de obstáculos, ambas en radianes. Estos ángulos no permiten identificar un nudo. |

Para un túnel, añade `<mesh_model>tunnel</mesh_model>` dentro del plugin y proporciona un modelo estático llamado `tunnel` con una malla triangular de colisión. Usa `<cylinder_model>post</cylinder_model>` para una geometría de colisión cilíndrica estática. Enumera cada obstáculo de forma explícita. La geometría visual por sí sola no bloquea el cable.

Por defecto, el autocontacto detiene la simulación. La plantilla activa `resolve_self_contact` para que el cable flojo pueda doblarse, entrar en contacto consigo mismo y deslizarse con fricción. Si persiste un solapamiento profundo, la simulación aún puede detenerse. Consulta `event` para conocer la causa. El plugin también detiene Gazebo al alcanzar `max_tension` (N), `max_twist` (valor absoluto en radianes) o `max_wrap` (radianes).
