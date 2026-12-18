# Câble ombilical et treuil du BlueROV2

Lorsque la tension au niveau du guide libère le frein, le treuil de surface dévide le câble. Si le ROV fait demi-tour, le surplus de câble reste dans l’eau jusqu’à ce que vous commandiez l’enroulement.

<figure><video controls preload="none" playsinline aria-label="Traversée du tunnel par le BlueROV2 à l’aller et au retour" width="1600" height="926" poster="{{ASSET_PREFIX}}media/tether/stern.jpg" src="{{ASSET_PREFIX}}media/tether/fr/tunnel.mp4"></video><figcaption>Relecture dans Gazebo avec ArduSub SITL et un sonar multifaisceau. Dès que la poupe est sortie du tunnel, le ROV pivote de 180° et retraverse le même tunnel en marche avant. Observez comment le câble jaune se replie sous l’effet du courant traversier lorsque l’enroulement est désactivé.</figcaption></figure>

## Essayer le treuil

Le [monde d’exemple](https://github.com/IOES-Lab/POSIM/blob/main/gazebo/posim_gz_tether/examples/bluerov2_tether.sdf) permet de tester le treuil séparément. Un BlueROV2 lesté descend sous son propre poids et tire le câble à travers le guide. Cet exemple à un seul corps fonctionne sans tunnel, sans pilote automatique et sans sonar.

Préparez [deux terminaux](terminals.md). Pour compiler dans l’espace de travail POSIM, vous devez disposer de Cargo et de Rust. Chargez l’environnement de cet espace de travail dans chaque terminal.

{{CODE:tether:0}}

Démarrez Gazebo. Observez le câble qui s’étend depuis le guide orange à la poupe pendant la descente du ROV.

{{CODE:tether:1}}

<figure><img src="{{ASSET_PREFIX}}media/tether/bluerov2.png" width="420" loading="lazy" alt="Câble jaune reliant le guide en surface à la poupe du BlueROV2 pendant la descente"></figure>

Attendez que le ROV se pose sur le fond. Dans un deuxième terminal, consultez l’état du treuil, lancez l’enroulement et consultez de nouveau l’état pendant la remontée du ROV.

{{CODE:tether:2}}

Attendez que `mode` passe à `min`. Relâchez le treuil pour laisser le véhicule redescendre.

{{CODE:tether:3}}

## Modèle SDF

Placez ce plugin dans l’élément `<model>` du véhicule. Définissez `anchor` dans le repère du monde et les deux paramètres `attachment` et `hull_center` dans le repère de `link_name`. Les trois positions s’expriment en mètres. Placez les extrémités en deux points distincts et choisissez une valeur de `initial_length` suffisante pour les relier. La longueur maximale de câble que le treuil peut dévider est de 300 m. Placez le point de fixation à l’extérieur de la boîte de collision de la coque, à une distance de la surface supérieure au rayon du câble.

{{CODE:tether:4}}

Dans cet exemple, le câble coule. Étalonnez les paramètres en fonction de votre câble. Utilisez `diameter` pour les calculs physiques. Si `visual_diameter` est positif, Gazebo affiche le câble à l’aide de `MarkerManager`. Conservez ce plugin de l’interface graphique si vous créez votre propre monde.

## Comment le câble transmet les efforts au ROV

- **Poids et poussée d’Archimède.** La charge par mètre orientée vers le bas vaut `(mass_per_m − density × displaced_area) × 9.81` N/m. Si elle est négative, le câble remonte. Mesurez séparément la masse à sec et le volume d’eau déplacé par mètre de câble. La masse ajoutée augmente l’inertie de `added_mass × density × displaced_area` kg/m.
- **Courant.** Le code Rust décompose la vitesse de l’eau par rapport au câble en mouvement en deux composantes, normale et tangentielle. La traînée quadratique dans ces deux directions dépend respectivement de `cd_normal` et de `cd_tangent`. Définissez `current` dans le repère du monde (m/s) ou publiez un message `gz.msgs.Vector3d` sur `/ocean_current` pour remplacer cette valeur.
- **Allongement et flexion.** Le solveur ajoute ou retire des segments au niveau du guide. Il résout un système tridiagonal pour les contraintes axiales de raideur `ea` (N) et tient compte de la rigidité en flexion `ei` (N·m²). Réduire `spacing` (m) permet de représenter des courbes plus serrées et augmente le coût de calcul. Avant d’utiliser un câble plus long, réduisez l’espacement et le pas de temps `substep` (s), puis vérifiez à nouveau la tension maximale et les contacts.
- **Torsion.** Le solveur déplace un repère le long du câble et mesure la rotation du guide de poupe par rapport à ce repère. Le couple de rappel autour de l’axe du dernier segment vaut `−gj × twist / length` (N·m). Un changement de cap de 180° n’entraîne pas nécessairement un demi-tour de torsion.

Avant chaque mise à jour de la physique, l’[adaptateur Gazebo](https://github.com/IOES-Lab/POSIM/blob/main/gazebo/posim_gz_tether/src/TetherSystem.cc) transmet la position et l’orientation du guide de poupe au [solveur Rust](https://github.com/IOES-Lab/POSIM/tree/main/gazebo/posim_gz_tether/src). Il applique la force et le couple obtenus au point d’attache à l’aide de `AddWorldWrench`.

## Interpréter les signaux du treuil et des contacts

Le topic `status` transmet des messages `gz.msgs.Param`. Si vous changez le nom du modèle, remplacez `bluerov2` dans les commandes.

| Signal | Interprétation |
| --- | --- |
| `mode`, `length` | Au seuil `payout_on` (N), le tambour commence à dévider le câble. En dessous de `payout_off`, il ralentit jusqu’à l’arrêt. `max` indique que tout le câble disponible est dévidé. La longueur s’exprime en mètres. |
| `anchor_N`, `peak_N` | Charge moyenne au guide et tension maximale parmi les segments au cours du pas de simulation. L’enroulement ralentit sous charge, s’interrompt au seuil `retrieve_limit` et reprend lorsque la charge diminue. Il s’arrête à `min_length`. |
| `floor_drag_N`, `self_N`, `hull_N` | Forces dues au frottement sur le fond, au contact du câble avec lui-même et au contact avec la coque. Réglez `floor_z` à la hauteur du fond et utilisez `hull_size` pour dimensionner la boîte qui se déplace avec la coque. |
| `twist`, `wrap` | Angle de torsion axiale signé et mesure locale de la flexion autour des obstacles, tous deux en radians. Ces angles ne permettent pas de détecter un nœud. |

Pour un tunnel, ajoutez `<mesh_model>tunnel</mesh_model>` dans le plugin et fournissez un modèle statique nommé `tunnel` dont la géométrie de collision est un maillage triangulaire. Utilisez `<cylinder_model>post</cylinder_model>` pour une géométrie de collision cylindrique statique. Indiquez chaque obstacle explicitement. La géométrie visuelle seule ne bloque pas le câble.

Par défaut, le contact du câble avec lui-même arrête la simulation. Le modèle SDF active `resolve_self_contact` pour permettre aux brins détendus de se plier, de se toucher et de glisser avec frottement. Une interpénétration importante que le solveur ne parvient pas à corriger peut encore arrêter la simulation. Consultez `event` pour en connaître la cause. Le plugin arrête également Gazebo lorsque la valeur de `max_tension` (N), de `max_twist` (valeur absolue en radians) ou de `max_wrap` (radians) est atteinte.
