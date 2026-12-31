# Câble ombilical et treuil du BlueROV2

Lorsque la tension au niveau du guide libère le frein, le treuil de surface dévide le câble. Si le ROV fait demi-tour, le surplus de câble reste dans l’eau jusqu’à ce que vous commandiez l’enroulement.

Préparez [deux terminaux](terminals.md). Pour compiler dans l’espace de travail POSIM, vous devez disposer de Cargo et de Rust. Chargez l’environnement de cet espace de travail dans chaque terminal.

{{CODE:tether:0}}

## bluerov2 playground

Le BlueROV2 quitte la surface, se pose sur le fond, puis remonte à 2,32 m de profondeur. Il maintient cette profondeur pendant 4 s avant de redescendre pour s’aligner sur l’entrée du tunnel. Il attend que la poupe soit entièrement sortie du tunnel pour pivoter de 180° et le retraverser en marche avant. Au retour, le treuil ne rembobine pas le câble. La partie détendue se replie sous l’effet du courant traversier de 0,17 m/s.

Dans `control.py`, la table `stage` indique pour chaque phase la position cible (x, y, z) en mètres dans le repère du monde Gazebo. Le contrôleur externe estime la position en intégrant les vitesses dans le repère du véhicule. Il vérifie la distance mesurée par le sonar frontal et l’état du câble avant de changer de phase. Il envoie des commandes MAVLink `MANUAL_CONTROL` à ArduSub SITL sans transférer de points de passage. ArduSub commande les propulseurs. La caméra filme la traversée.

Les trois démonstrations visent une exécution en temps réel (1×). Dans le Playground, le sonar frontal conserve une ouverture horizontale de 130° et son ouverture verticale passe à 2°. Il est incliné de 5° vers le haut pour que les faisceaux inférieurs ne rasent pas le fond.

<figure><video controls preload="none" playsinline aria-label="Aller-retour du BlueROV2 dans le même tunnel" width="1600" height="926" poster="{{ASSET_PREFIX}}media/tether/stern.jpg" src="{{ASSET_PREFIX}}media/tether/fr/tunnel.mp4"></video><figcaption>La caméra extérieure de Gazebo, la caméra du ROV et le sonar ont enregistré simultanément le même trajet dans POSIM. En vue extérieure, les parois du bassin et du tunnel masquent certaines parties du câble. Le câble de 7,6 mm de diamètre apparaît à l’écran avec un diamètre de 14 mm pour faciliter le suivi.</figcaption></figure>

Les deux exemples nécessitent une installation complète de POSIM avec ROS 2, `gz-sim10`, POSIM Underwater et le paquet Rust de simulation du câble compilé plus haut. Les plugins natifs portent l’extension `.dylib` sous macOS et `.so` sous Linux. Pour le tunnel, rendez `ardusub` accessible via `PATH`, installez les paquets Python `numpy`, `Pillow` et `pymavlink`, puis vérifiez que le port local 9232 est libre.

{{CODE:tether:1}}

À la première alerte après la seconde traversée du tunnel, le contrôleur corrige le cap de consigne dans le sens opposé à la torsion. Il conserve cette correction pendant le maintien en position. Pour comparer, lancez `mission.py` avec `--no-twist-avoidance`. L’alerte et l’arrêt automatique restent actifs.

La mission lance un serveur Gazebo local sans interface graphique. Pour suivre la simulation, chargez le même espace de travail dans un second terminal. Affectez à `GZ_PARTITION` la valeur affichée dans le premier terminal et à `GZ_IP` la valeur `127.0.0.1`, puis lancez `gz sim -g`. Le répertoire d’exécution contient les estimations de navigation dans `nav.csv` et l’état du câble dans `cable.csv`. La mission s’arrête si la protection du câble se déclenche.

## Relevé sous la banquise de MOSAiC

La géométrie de la glace provient des [observations de la banquise de MOSAiC](https://doi.org/10.1594/PANGAEA.971872) du 5 mai 2020 (Anhaus et al., 2024, CC BY 4.0). L’extrait de 99 × 99 points conserve le tirant d’eau mesuré et l’espacement d’origine entre les points, qui varie légèrement autour de 0,5 m. La texture de la glace est illustrative. La démo en direct et la vidéo utilisent les mêmes matériaux de rendu physique pour le véhicule et le boîtier du sonar.

<figure><video controls preload="none" playsinline aria-label="Relevé de la face inférieure de la banquise par le BlueROV2 Heavy" width="1600" height="900" poster="{{ASSET_PREFIX}}media/tether/ice.jpg" src="{{ASSET_PREFIX}}media/tether/ice.mp4"></video><figcaption>À 5,45 m de profondeur, le BlueROV2 Heavy passe sous une crête de pression, s’arrête pendant 4 s et recule de 1,4 m. Il repart ensuite en marche avant sans changer de cap et remonte à 3,85 m de profondeur. Le sonar multifaisceau reste orienté vers le haut.</figcaption></figure>

{{CODE:tether:2}}

Dans le monde `ice`, le câble sort à 1,87 m de profondeur, soit 30 cm sous la glace. La simulation suppose une fibre optique gainée de 3 mm de diamètre extérieur et de 8,2 g/m de masse linéique. Dans une eau de mer de 1 025 kg/m³, son poids apparent est d’environ 0,0094 N/m. La flèche du câble augmente à mesure que le ROV s’éloigne. Le treuil commence à dévider le câble à 0,35 N de tension. Le frottement oppose alors une résistance de 0,28 N. Quand le ROV recule, le treuil ne rembobine pas automatiquement le câble et la partie détendue descend lentement. Le diamètre affiché est de 16 mm. Suivez la longueur dévidée et la tension sur `/ice/tether`.

## Essayer le treuil

Le [monde d’exemple](https://github.com/IOES-Lab/POSIM/blob/main/gazebo/posim_gz_tether/examples/bluerov2_tether.sdf) permet de tester le treuil séparément. Un BlueROV2 lesté descend sous son propre poids et tire le câble à travers le guide. Cet exemple à un seul corps fonctionne sans tunnel, sans pilote automatique et sans sonar.

Démarrez Gazebo. Observez le câble qui s’étend depuis le guide orange à la poupe pendant la descente du ROV.

{{CODE:tether:3}}

<figure><img src="{{ASSET_PREFIX}}media/tether/bluerov2.png" width="420" loading="lazy" alt="Câble jaune reliant le guide en surface à la poupe du BlueROV2 pendant la descente"></figure>

Attendez que le ROV se pose sur le fond. Dans un deuxième terminal, consultez l’état du treuil, lancez l’enroulement et consultez de nouveau l’état pendant la remontée du ROV.

{{CODE:tether:4}}

Attendez que `mode` passe à `min`. Relâchez le treuil pour laisser le véhicule redescendre.

{{CODE:tether:5}}

## Modèle SDF

Placez ce plugin dans l’élément `<model>` du véhicule. Définissez `anchor` dans le repère du monde et les deux paramètres `attachment` et `hull_center` dans le repère de `link_name`. Les trois positions s’expriment en mètres. Placez les extrémités en deux points distincts et choisissez une valeur de `initial_length` suffisante pour les relier. La longueur maximale de câble que le treuil peut dévider est de 300 m. Placez le point de fixation à l’extérieur de la boîte de collision de la coque, à une distance de la surface supérieure au rayon du câble.

Réglez l’espacement nominal des nœuds en mètres avec `<spacing>0.05</spacing>`, comme dans bluerov2 playground. À longueur égale, diviser cet espacement par deux double environ le nombre de segments. Le nombre de nœuds varie avec la longueur dévidée. Le fichier `cable.csv` indique le nombre réel de nœuds (`nodes`) et le temps de calcul par pas en microsecondes (`solver_us`). La démonstration sous la glace utilise `<spacing>0.06</spacing>`.

Pour régler uniquement la luminosité du câble, utilisez `<visual_brightness>1.55</visual_brightness>` comme dans bluerov2 playground. Les démonstrations sous la banquise et avec le treuil utilisent `1.25`. La valeur par défaut est 1 et la plage va de 0 à 2. La valeur 0 masque le câble sans interrompre le calcul. Le câble reste soumis à l’éclairage de la scène. `visual_diameter` règle le diamètre affiché en mètres. Ces réglages ne changent ni la traînée, ni la flottabilité, ni le sonar.

{{CODE:tether:6}}

Dans cet exemple, le câble coule. Étalonnez les paramètres en fonction de votre câble. Utilisez `diameter` pour les calculs physiques. Si `visual_diameter` est positif, Gazebo affiche le câble à l’aide de `MarkerManager`. Conservez ce plugin de l’interface graphique si vous créez votre propre monde.

## Comment le câble transmet les efforts au ROV

- **Poids et poussée d’Archimède.** La charge par mètre orientée vers le bas vaut `(mass_per_m − density × displaced_area) × 9.81` N/m. Si elle est négative, le câble remonte. Mesurez séparément la masse à sec et le volume d’eau déplacé par mètre de câble. La masse ajoutée augmente l’inertie de `added_mass × density × displaced_area` kg/m.
- **Courant.** Le code Rust décompose la vitesse de l’eau par rapport au câble en mouvement en deux composantes, normale et tangentielle. La traînée quadratique dans ces deux directions dépend respectivement de `cd_normal` et de `cd_tangent`. Définissez `current` dans le repère du monde (m/s) ou publiez un message `gz.msgs.Vector3d` sur `/ocean_current` pour remplacer cette valeur.
- **Allongement et flexion.** Le solveur ajoute ou retire des segments au niveau du guide. Il résout un système tridiagonal pour les contraintes axiales de raideur `ea` (N) et tient compte de la rigidité en flexion `ei` (N·m²). Réduire `spacing` (m) permet de représenter des courbes plus serrées et augmente le coût de calcul. Avant d’utiliser un câble plus long, réduisez l’espacement et le pas de temps `substep` (s), puis vérifiez à nouveau la tension maximale et les contacts.
- **Torsion.** Le solveur déplace un repère le long du câble et mesure la rotation du guide de poupe par rapport à ce repère. Le couple de rappel autour de l’axe du dernier segment vaut `−gj × twist / length` (N·m). Un changement de cap de 180° n’entraîne pas nécessairement un demi-tour de torsion.

Avant chaque mise à jour de la physique, l’[adaptateur Gazebo](https://github.com/IOES-Lab/POSIM/blob/main/gazebo/posim_gz_tether/src/TetherSystem.cc) transmet la position et l’orientation du guide de poupe au [solveur Rust](https://github.com/IOES-Lab/TetherDyn/tree/3e434868dda0debfa5ca258e55818d994bf312c9/src). Il applique la force et le couple obtenus au point d’attache à l’aide de `AddWorldWrench`.

## Interpréter les signaux du treuil et des contacts

Le topic `status` transmet des messages `gz.msgs.Param`. Si vous changez le nom du modèle, remplacez `bluerov2` dans les commandes.

| Signal | Interprétation |
| --- | --- |
| `mode`, `length` | Au seuil `payout_on` (N), le tambour commence à dévider le câble. En dessous de `payout_off`, il ralentit jusqu’à l’arrêt. `max` indique que tout le câble disponible est dévidé. La longueur s’exprime en mètres. |
| `anchor_N`, `peak_N` | Charge moyenne au guide et tension maximale parmi les segments au cours du pas de simulation. L’enroulement ralentit sous charge, s’interrompt au seuil `retrieve_limit` et reprend lorsque la charge diminue. Il s’arrête à `min_length`. |
| `floor_drag_N`, `self_N`, `hull_N` | Forces dues au frottement sur le fond, au contact du câble avec lui-même et au contact avec la coque. Réglez `floor_z` à la hauteur du fond et utilisez `hull_size` pour dimensionner la boîte qui se déplace avec la coque. |
| `twist`, `wrap` | Angle de torsion axiale signé et mesure locale de la flexion autour des obstacles, tous deux en radians. Ces angles ne permettent pas de détecter un nœud. |
| `twist_ratio`, `twist_warning` | Le rapport vaut `abs(twist) / max_twist`. Dès qu’il atteint ou dépasse le seuil, le signal d’alerte vaut `true`. Le Playground enregistre les deux valeurs dans `cable.csv`. |

Pour un tunnel, ajoutez `<mesh_model>tunnel</mesh_model>` dans le plugin et fournissez un modèle statique nommé `tunnel` dont la géométrie de collision est un maillage triangulaire. Utilisez `<cylinder_model>post</cylinder_model>` pour une géométrie de collision cylindrique statique. Indiquez chaque obstacle explicitement. La géométrie visuelle seule ne bloque pas le câble.

Par défaut, le contact du câble avec lui-même arrête la simulation. Le modèle SDF active `resolve_self_contact` pour permettre aux brins détendus de se plier, de se toucher et de glisser avec frottement. Une interpénétration importante que le solveur ne parvient pas à corriger peut encore arrêter la simulation. Consultez `event` pour en connaître la cause. Le plugin arrête également Gazebo lorsque la valeur de `max_tension` (N), de `max_twist` (valeur absolue en radians) ou de `max_wrap` (radians) est atteinte.

`max_twist` définit l’angle de torsion qui arrête la simulation. La valeur par défaut est de 4π rad (deux tours). Dans Playground, elle est de 3,14 rad (environ un demi-tour). Réglez le seuil d’alerte dans le fichier SDF du plugin avec `<twist_warning_ratio>0.8</twist_warning_ratio>` (valeur par défaut). Choisissez une valeur strictement comprise entre 0 et 1. Le treuil ne supprime pas automatiquement la torsion.
