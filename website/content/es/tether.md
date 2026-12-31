# Cable umbilical y cabrestante del BlueROV2

Cuando la tensión en la guía libera el freno, el cabrestante de superficie suelta cable. Si el ROV da la vuelta, el cable sobrante se queda en el agua hasta que ordenes la recogida.

Prepara [dos terminales](terminals.md). Para compilar en el espacio de trabajo de POSIM, necesitas Cargo y Rust. Carga el entorno del espacio de trabajo en cada terminal.

{{CODE:tether:0}}

## bluerov2 playground

El BlueROV2 parte de la superficie, se posa en el fondo y asciende hasta una profundidad de 2,32 m. Se mantiene ahí durante 4 s y vuelve a bajar para alinearse con la entrada del túnel. Solo cuando la popa ha salido por completo, el ROV gira 180° y regresa en marcha adelante por el mismo túnel. El cabrestante no recoge el cable en el trayecto de vuelta, así que la corriente transversal de 0,17 m/s pliega el tramo que queda flojo.

En `control.py`, la tabla `stage` define la posición objetivo (x, y, z) de cada fase en el sistema de coordenadas del mundo de Gazebo, en metros. El controlador externo estima la posición integrando las velocidades en el sistema de referencia del vehículo. Antes de cambiar de fase, comprueba la distancia medida por el sonar frontal y el estado del cable. Envía comandos MAVLink `MANUAL_CONTROL` a ArduSub SITL sin cargar puntos de paso. ArduSub acciona los propulsores. La cámara graba la travesía.

Las tres demostraciones tienen como objetivo ejecutarse en tiempo real (1×). En el Playground, el sonar frontal conserva un campo horizontal de 130° y reduce el vertical a 2°. Apunta 5° hacia arriba para que los haces inferiores no rocen el fondo.

<figure><video controls preload="none" playsinline aria-label="El BlueROV2 atraviesa el mismo túnel a la ida y a la vuelta" width="1600" height="926" poster="{{ASSET_PREFIX}}media/tether/stern.jpg" src="{{ASSET_PREFIX}}media/tether/es/tunnel.mp4"></video><figcaption>La cámara exterior de Gazebo, la cámara del ROV y el sonar registraron a la vez el mismo recorrido en POSIM. En la vista exterior, las paredes del tanque y del túnel ocultan partes del cable. Para que se vea mejor, el cable de 7,6 mm de diámetro se muestra con un diámetro de 14 mm.</figcaption></figure>

Ambos ejemplos requieren una instalación completa de POSIM con ROS 2, `gz-sim10`, POSIM Underwater y el paquete de Rust para el cable compilado en el paso anterior. Los complementos nativos usan la extensión `.dylib` en macOS y `.so` en Linux. Para el túnel, comprueba que `ardusub` esté en `PATH`, instala los paquetes de Python `numpy`, `Pillow` y `pymavlink` y deja libre el puerto local 9232.

{{CODE:tether:1}}

Al detectar el primer aviso tras salir del túnel a la vuelta, el controlador corrige el rumbo objetivo en sentido contrario a la torsión. Conserva la corrección mientras mantiene la posición. Para comparar, ejecuta `mission.py` con `--no-twist-avoidance`. El aviso y la parada automática siguen activos.

La misión inicia un servidor local de Gazebo sin interfaz gráfica. Para verla en directo, carga el entorno del mismo espacio de trabajo en una segunda terminal. Asigna a `GZ_PARTITION` el valor que aparece en la primera terminal y a `GZ_IP` el valor `127.0.0.1`. Después, ejecuta `gz sim -g`. En el directorio de ejecución encontrarás las estimaciones de navegación en `nav.csv` y el estado del cable en `cable.csv`. Si se activa la protección del cable, la misión se detiene.

## Exploración bajo la banquisa de MOSAiC

La geometría del hielo procede de las [observaciones de hielo marino de MOSAiC](https://doi.org/10.1594/PANGAEA.971872) del 5 de mayo de 2020 (Anhaus et al., 2024, CC BY 4.0). El recorte de 99 × 99 puntos conserva el calado medido del hielo y la separación original entre los puntos, que varía ligeramente en torno a 0,5 m. La textura del hielo es ilustrativa. La demostración en directo y el vídeo usan los mismos materiales de renderizado físico para el vehículo y la carcasa del sonar.

<figure><video controls preload="none" playsinline aria-label="El BlueROV2 Heavy explora la cara inferior de la banquisa" width="1600" height="900" poster="{{ASSET_PREFIX}}media/tether/ice.jpg" src="{{ASSET_PREFIX}}media/tether/ice.mp4"></video><figcaption>A 5,45 m de profundidad, el BlueROV2 Heavy pasa bajo una cresta de hielo, se detiene durante 4 s y retrocede 1,4 m. Después vuelve a avanzar sin cambiar de rumbo y asciende hasta los 3,85 m de profundidad. El sonar multihaz apunta hacia arriba.</figcaption></figure>

{{CODE:tether:2}}

En el mundo `ice`, el cable sale a 1,87 m de profundidad, 30 cm por debajo del hielo. Se supone un cable de fibra óptica con cubierta de 3 mm de diámetro exterior y 8,2 g/m de masa lineal. En agua de mar de 1.025 kg/m³, la fuerza neta hacia abajo es de unos 0,0094 N/m. A medida que se aleja el ROV, aumenta la flecha del cable. El carrete empieza a soltar cable cuando la tensión alcanza 0,35 N y ofrece una resistencia por fricción de 0,28 N durante el giro. Al retroceder el ROV, el cable sobrante se hunde lentamente porque no se recoge de forma automática. En pantalla, el diámetro es de 16 mm. Consulta la longitud y la tensión en `/ice/tether`.

## Prueba el cabrestante

El [mundo de ejemplo](https://github.com/IOES-Lab/POSIM/blob/main/gazebo/posim_gz_tether/examples/bluerov2_tether.sdf) permite probar el cabrestante por separado. Un BlueROV2 lastrado se hunde por su propio peso y tira del cable a través de la guía. El ejemplo utiliza un solo cuerpo y funciona sin túnel, piloto automático ni sonar.

Inicia Gazebo. Observa cómo se extiende el cable desde la guía naranja de popa al descender el ROV.

{{CODE:tether:3}}

<figure><img src="{{ASSET_PREFIX}}media/tether/bluerov2.png" width="420" loading="lazy" alt="Cable amarillo entre la guía de superficie y la popa del BlueROV2 durante el descenso"></figure>

Espera a que el ROV se pose en el fondo. En una segunda terminal, consulta el estado, inicia la recogida y vuelve a consultar el estado mientras sube el ROV.

{{CODE:tether:4}}

Espera a que `mode` pase a `min`. Suelta el cabrestante para que el vehículo vuelva a descender.

{{CODE:tether:5}}

## Plantilla SDF

Coloca este plugin dentro del elemento `<model>` del vehículo. Define `anchor` en coordenadas del mundo. Para `attachment` y `hull_center`, usa el sistema de referencia de `link_name`. Expresa las tres posiciones en metros. Sitúa los extremos en puntos distintos y elige un valor de `initial_length` suficiente para cubrir la distancia entre ellos. El límite de cable que se puede soltar es de 300 m. Coloca el punto de unión fuera de la caja de colisión del casco, a una distancia de la superficie mayor que el radio del cable.

Usa `<spacing>0.05</spacing>` para fijar la separación nominal entre nodos en metros, como en bluerov2 playground. Con la misma longitud de cable, reducir la separación a la mitad casi duplica el número de segmentos. La cantidad de nodos cambia al soltar o recoger cable. Consulta en `cable.csv` el número real de nodos (`nodes`) y el tiempo de cálculo por paso en microsegundos (`solver_us`). La demostración bajo el hielo usa `<spacing>0.06</spacing>`.

Para ajustar solo el brillo del cable, usa `<visual_brightness>1.55</visual_brightness>` como en bluerov2 playground. Las demostraciones bajo el hielo y con el cabrestante usan `1.25`. El valor predeterminado es 1 y el intervalo va de 0 a 2. El valor 0 oculta el cable sin detener el cálculo. El cable sigue recibiendo la luz de la escena. `visual_diameter` ajusta el diámetro visible en metros. Ninguno de estos ajustes modifica el arrastre, la flotabilidad ni el sonar.

{{CODE:tether:6}}

Con estos valores, el cable se hunde. Calibra los parámetros para tu cable. Usa `diameter` en los cálculos físicos. Con un valor positivo de `visual_diameter`, Gazebo dibuja el cable mediante `MarkerManager`. Si creas tu propio mundo, conserva ese plugin de la interfaz gráfica.

## Cómo transmite el cable las cargas al ROV

- **Peso y empuje.** La carga hacia abajo por metro es `(mass_per_m − density × displaced_area) × 9.81` N/m. Si es negativa, el cable asciende. Mide por separado la masa en seco y el volumen desplazado por metro. La masa añadida aumenta la inercia en `added_mass × density × displaced_area` kg/m.
- **Corriente.** El código en Rust descompone la velocidad del agua respecto al cable en movimiento en sus componentes normal y tangencial. La resistencia cuadrática en cada dirección depende de `cd_normal` y `cd_tangent`, respectivamente. Define `current` según los ejes del mundo (m/s) o publica un mensaje `gz.msgs.Vector3d` en `/ocean_current` para sustituir ese valor.
- **Alargamiento y flexión.** El solucionador añade o retira segmentos en la guía. Resuelve un sistema tridiagonal de restricciones axiales con rigidez `ea` (N) y tiene en cuenta la rigidez a flexión `ei` (N·m²). Al reducir `spacing` (m), se representan curvas más cerradas y aumenta el coste de cálculo. Antes de usar un cable más largo, reduce la separación y el paso de tiempo `substep` (s) y vuelve a comprobar la tensión máxima y los contactos.
- **Torsión.** El solucionador transporta un sistema de referencia a lo largo del cable y mide el giro de la guía de popa respecto a él. El par de restitución sobre el eje del último segmento es `−gj × twist / length` (N·m). Un cambio de rumbo de 180° no implica necesariamente media vuelta de torsión.

Antes de cada actualización de la física, el [adaptador de Gazebo](https://github.com/IOES-Lab/POSIM/blob/main/gazebo/posim_gz_tether/src/TetherSystem.cc) envía la posición y la orientación de la guía de popa al [solucionador en Rust](https://github.com/IOES-Lab/TetherDyn/tree/3e434868dda0debfa5ca258e55818d994bf312c9/src). Con `AddWorldWrench` aplica la fuerza y el par resultantes en el punto de unión.

## Interpreta las señales del cabrestante y de contacto

El tópico `status` transmite mensajes `gz.msgs.Param`. Si cambias el nombre del modelo, sustituye `bluerov2` en los comandos.

| Señal | Interpretación |
| --- | --- |
| `mode`, `length` | Al alcanzar `payout_on` (N), el tambor empieza a soltar cable. Por debajo de `payout_off`, se frena hasta detenerse. `max` indica que se ha soltado todo el cable disponible. La longitud se expresa en metros. |
| `anchor_N`, `peak_N` | Carga media en la guía y tensión máxima de los segmentos durante el paso de simulación. La recogida se ralentiza con la carga, se interrumpe al alcanzar `retrieve_limit` y se reanuda al disminuir la carga. Termina al llegar a `min_length`. |
| `floor_drag_N`, `self_N`, `hull_N` | Fuerzas de fricción con el fondo, de autocontacto del cable y de contacto con el casco. Ajusta `floor_z` a la altura del fondo y define las dimensiones de la caja que se mueve con el casco mediante `hull_size`. |
| `twist`, `wrap` | Torsión axial con signo y medida local de la flexión alrededor de obstáculos, ambas en radianes. Estos ángulos no permiten identificar un nudo. |
| `twist_ratio`, `twist_warning` | La proporción se calcula con `abs(twist) / max_twist`. Si alcanza o supera el umbral, el aviso toma el valor `true`. El Playground registra ambos valores en `cable.csv`. |

Para un túnel, añade `<mesh_model>tunnel</mesh_model>` dentro del plugin y proporciona un modelo estático llamado `tunnel` con una malla triangular de colisión. Usa `<cylinder_model>post</cylinder_model>` para una geometría de colisión cilíndrica estática. Enumera cada obstáculo de forma explícita. La geometría visual por sí sola no bloquea el cable.

Por defecto, el autocontacto detiene la simulación. La plantilla activa `resolve_self_contact` para que el cable flojo pueda doblarse, entrar en contacto consigo mismo y deslizarse con fricción. Si persiste un solapamiento profundo, la simulación aún puede detenerse. Consulta `event` para conocer la causa. El plugin también detiene Gazebo al alcanzar `max_tension` (N), `max_twist` (valor absoluto en radianes) o `max_wrap` (radianes).

`max_twist` fija el ángulo de torsión que detiene la simulación. El valor predeterminado es 4π rad (dos vueltas). En Playground es de 3,14 rad (aproximadamente media vuelta). En el SDF del plugin, `<twist_warning_ratio>0.8</twist_warning_ratio>` fija el umbral de aviso predeterminado. El valor debe ser mayor que 0 y menor que 1. El cabrestante no elimina la torsión automáticamente.
