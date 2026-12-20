# Kabel und Winde des BlueROV2

Sobald die Zugkraft an der Kabelführung die Bremse löst, gibt die Winde an der Oberfläche Kabel frei. Wendet das ROV, bleibt das überschüssige Kabel im Wasser, bis Sie den Befehl zum Einholen geben.

Bereiten Sie [zwei Terminals](terminals.md) vor. Zum Kompilieren im POSIM-Arbeitsbereich benötigen Sie Cargo und Rust. Laden Sie die Umgebung des Arbeitsbereichs in jedem Terminal.

{{CODE:tether:0}}

## bluerov2 playground

Das BlueROV2 taucht von der Oberfläche bis zum Boden ab, setzt auf und steigt dann auf 2,32 m Wassertiefe. Nach 4 s auf dieser Tiefe taucht es wieder ab und richtet sich auf den Tunneleingang aus. Erst wenn auch das Heck den Tunnel verlassen hat, dreht sich das ROV um 180° und fährt vorwärts durch denselben Tunnel zurück. Die Winde holt auf dem Rückweg kein Kabel ein. Die Querströmung von 0,17 m/s legt das lose Kabel in Schlaufen.

Die Tabelle `stage` in `control.py` legt für jede Phase die Zielposition (x, y, z) in Metern im Weltkoordinatensystem von Gazebo fest. Die externe Steuerung schätzt die Position durch Integration der Geschwindigkeiten im fahrzeugfesten Koordinatensystem. Vor dem Phasenwechsel prüft sie die Abstandsmessung des Frontsonars und den Kabelstatus. Sie sendet MAVLink-Befehle vom Typ `MANUAL_CONTROL` an ArduSub SITL, ohne Wegpunkte hochzuladen. ArduSub steuert die Antriebe. Die Kamera zeichnet die Durchfahrt auf.

Alle drei Demos streben Echtzeit an (1×). Im Playground behält das Frontsonar seinen horizontalen Öffnungswinkel von 130°. Der vertikale Öffnungswinkel beträgt 2°. Das Sonar ist um 5° nach oben geneigt, damit die unteren Strahlen nicht über den Beckenboden streifen.

<figure><video controls preload="none" playsinline aria-label="Hin- und Rückfahrt des BlueROV2 durch denselben Tunnel" width="1600" height="926" poster="{{ASSET_PREFIX}}media/tether/stern.jpg" src="{{ASSET_PREFIX}}media/tether/de/tunnel.mp4"></video><figcaption>Die Außenkamera in Gazebo, die Bordkamera des ROV und das Sonar zeichneten dieselbe Fahrt in POSIM gleichzeitig auf. In der Außenansicht verdecken die Wände des Beckens und des Tunnels Teile des Kabels. Damit das Kabel besser sichtbar ist, erscheint es mit 14 mm Durchmesser. Für die Berechnung gelten 7,6 mm.</figcaption></figure>

Beide Beispiele setzen eine vollständige POSIM-Installation mit ROS 2, `gz-sim10` und POSIM Underwater sowie das oben erstellte Rust-Paket für die Kabelsimulation voraus. Native Plugins haben unter macOS die Endung `.dylib` und unter Linux `.so`. Für die Tunnelfahrt muss `ardusub` über `PATH` erreichbar sein. Installieren Sie die Python-Pakete `numpy`, `Pillow` und `pymavlink` und halten Sie den lokalen Port 9232 frei.

{{CODE:tether:1}}

Bei der ersten Warnung nach der zweiten Tunneldurchfahrt korrigiert die Steuerung den Sollkurs entgegen der Verdrillung. Sie behält die Korrektur auch beim Halten der Position bei. Starten Sie `mission.py` zum Vergleich mit `--no-twist-avoidance`. Warnung und automatische Abschaltung bleiben aktiv.

Die Mission startet einen lokalen Gazebo-Server ohne grafische Oberfläche. Um die Fahrt live zu verfolgen, laden Sie die Umgebung desselben Arbeitsbereichs in einem zweiten Terminal. Setzen Sie `GZ_PARTITION` auf den im ersten Terminal ausgegebenen Wert und `GZ_IP` auf `127.0.0.1`. Starten Sie dann `gz sim -g`. Im Ausführungsverzeichnis finden Sie die Navigationsschätzungen in `nav.csv` und den Kabelzustand in `cable.csv`. Wird ein Sicherheitsgrenzwert für das Kabel überschritten, stoppt die Mission.

## Messfahrt unter dem Meereis der MOSAiC-Expedition

Die Eisgeometrie stammt aus den [MOSAiC-Meereismessungen](https://doi.org/10.1594/PANGAEA.971872) vom 5. Mai 2020 (Anhaus et al., 2024, CC BY 4.0). Der Ausschnitt mit 99 × 99 Messpunkten bewahrt den gemessenen Eistiefgang und die ursprünglichen, leicht unterschiedlichen Abstände von etwa 0,5 m zwischen den Messpunkten. Farbe und Textur des Eises dienen der Veranschaulichung. Für das Fahrzeug und das Sonargehäuse verwenden die Live-Demo und das Video dieselben physikalisch basierten Materialien.

<figure><video controls preload="none" playsinline aria-label="BlueROV2 Heavy vermisst die Unterseite des Meereises" width="1600" height="900" poster="{{ASSET_PREFIX}}media/tether/ice.jpg" src="{{ASSET_PREFIX}}media/tether/ice.mp4"></video><figcaption>Das BlueROV2 Heavy unterquert in 5,45 m Tiefe einen Presseisrücken, hält 4 s lang an und fährt 1,4 m rückwärts. Dann fährt es auf demselben Kurs wieder vorwärts und steigt dabei auf 3,85 m Tiefe. Das Mehrstrahlsonar zeigt nach oben.</figcaption></figure>

{{CODE:tether:2}}

In der Welt `ice` tritt das Kabel 30 cm unter der Eisunterseite in 1,87 m Tiefe aus. Die Simulation nimmt ein ummanteltes Glasfaserkabel mit 3 mm Außendurchmesser und einer Masse von 8,2 g/m an. Im Meerwasser mit einer Dichte von 1.025 kg/m³ wirken nach Abzug des Auftriebs etwa 0,0094 N/m nach unten. Je weiter sich das ROV entfernt, desto stärker hängt das Kabel durch. Bei 0,35 N Zugkraft beginnt die Trommel, Kabel abzugeben. Dabei wirkt ein Reibungswiderstand von 0,28 N. Beim Rückwärtsfahren zieht die Winde das Kabel nicht automatisch ein. Der lose Teil sinkt langsam ab. Der angezeigte Durchmesser beträgt 16 mm. Über `/ice/tether` können Sie Kabellänge und Zugkraft ablesen.

## Winde ausprobieren

In der [Beispielwelt](https://github.com/IOES-Lab/POSIM/blob/main/gazebo/posim_gz_tether/examples/bluerov2_tether.sdf) können Sie die Winde separat testen. Ein mit Ballast versehenes BlueROV2 sinkt durch sein Eigengewicht und zieht Kabel durch die Führung. Das Beispiel modelliert das Fahrzeug als einen einzigen Körper und kommt ohne Tunnel, Autopilot und Sonar aus.

Starten Sie Gazebo. Beobachten Sie, wie sich das Kabel von der orangefarbenen Heckführung aus verlängert, während das ROV absinkt.

{{CODE:tether:3}}

<figure><img src="{{ASSET_PREFIX}}media/tether/bluerov2.png" width="420" loading="lazy" alt="Gelbes Kabel zwischen der Führung an der Oberfläche und dem Heck des abtauchenden BlueROV2"></figure>

Warten Sie, bis das ROV auf dem Boden aufsetzt. Fragen Sie in einem zweiten Terminal den Status ab. Starten Sie das Einholen und fragen Sie den Status erneut ab, während das ROV aufsteigt.

{{CODE:tether:4}}

Warten Sie, bis `mode` den Wert `min` erreicht. Geben Sie die Winde frei, damit das Fahrzeug wieder absinken kann.

{{CODE:tether:5}}

## SDF-Vorlage

Fügen Sie dieses Plugin in das Element `<model>` des Fahrzeugs ein. Geben Sie `anchor` in Weltkoordinaten an. Für `attachment` und `hull_center` gilt das Koordinatensystem des mit `link_name` angegebenen Links. Alle drei Positionen sind in Metern angegeben. Wählen Sie zwei verschiedene Endpunkte und einen Wert für `initial_length`, der ausreicht, um sie zu verbinden. Die Winde kann in diesem Beispiel bis zu 300 m Kabel abgeben. Der Befestigungspunkt muss außerhalb des Kollisionsquaders des Rumpfs liegen. Sein Abstand zur Oberfläche muss größer sein als der Kabelradius.

Mit `<spacing>0.05</spacing>` legen Sie wie in bluerov2 playground den angestrebten Knotenabstand in Metern fest. Bei gleicher Kabellänge verdoppelt sich die Anzahl der Segmente ungefähr, wenn Sie den Abstand halbieren. Die Knotenzahl ändert sich beim Abrollen und Einholen. In `cable.csv` stehen die aktuelle Knotenzahl (`nodes`) und die Rechenzeit pro Schritt in Mikrosekunden (`solver_us`). Die Meereis-Demo verwendet `<spacing>0.06</spacing>`.

Mit `<visual_brightness>1.55</visual_brightness>` stellen Sie wie in bluerov2 playground nur die Helligkeit des Kabels ein. Die Demos unter dem Meereis und mit der Winde verwenden `1.25`. Der Standardwert ist 1, der Bereich reicht von 0 bis 2. Bei 0 wird das Kabel ausgeblendet, die Berechnung läuft weiter. Die Szenenbeleuchtung wirkt weiterhin auf das Kabel. `visual_diameter` legt den dargestellten Durchmesser in Metern fest. Beide Werte lassen Wasserwiderstand, Auftrieb und Sonar unverändert.

{{CODE:tether:6}}

Die Beispielwerte gelten für ein sinkendes Kabel. Kalibrieren Sie die Parameter für Ihr Kabel. Für die physikalischen Berechnungen gilt `diameter`. Bei einem positiven Wert für `visual_diameter` zeichnet Gazebo das Kabel über den `MarkerManager`. Behalten Sie dieses GUI-Plugin bei, wenn Sie eine eigene Welt erstellen.

## Welche Kräfte das Kabel auf das ROV ausübt

- **Gewicht und Auftrieb.** Die nach unten gerichtete Last pro Meter beträgt `(mass_per_m − density × displaced_area) × 9.81` N/m. Ist der Wert negativ, steigt das Kabel auf. Messen Sie Trockenmasse und verdrängtes Wasservolumen pro Meter getrennt. Die Zusatzmasse erhöht die Trägheit um `added_mass × density × displaced_area` kg/m.
- **Strömung.** Der Rust-Code zerlegt die Geschwindigkeit des Wassers relativ zum bewegten Kabel in eine Normal- und eine Tangentialkomponente. Der quadratische Strömungswiderstand hängt in Normalrichtung von `cd_normal` und in Tangentialrichtung von `cd_tangent` ab. Geben Sie `current` im Weltkoordinatensystem an (m/s). Eine Nachricht vom Typ `gz.msgs.Vector3d` auf `/ocean_current` ersetzt diesen Wert.
- **Dehnung und Biegung.** Der Löser fügt an der Führung Segmente hinzu oder entfernt sie. Für die axialen Zwangsbedingungen mit der Dehnsteifigkeit `ea` (N) löst er ein tridiagonales Gleichungssystem. Er berücksichtigt auch die Biegesteifigkeit `ei` (N·m²). Ein kleinerer Wert für `spacing` (m) ermöglicht engere Biegungen und erhöht den Rechenaufwand. Bevor Sie ein längeres Kabel einsetzen, prüfen Sie die maximale Zugkraft und die Kontakte erneut mit kleinerem Knotenabstand und kürzerem Zeitschritt `substep` (s).
- **Verdrillung.** Der Löser führt ein Bezugssystem entlang des Kabels und erfasst die Drehung der Heckführung relativ zu diesem System. Das Rückstellmoment um die Achse des letzten Segments beträgt `−gj × twist / length` (N·m). Eine Kursänderung um 180° muss das Kabel dabei nicht um eine halbe Umdrehung verdrillen.

Vor jedem Physikschritt übergibt der [Gazebo-Adapter](https://github.com/IOES-Lab/POSIM/blob/main/gazebo/posim_gz_tether/src/TetherSystem.cc) die Position und Orientierung der Heckführung an den [Rust-Löser](https://github.com/IOES-Lab/TetherDyn/tree/3e434868dda0debfa5ca258e55818d994bf312c9/src). Mit `AddWorldWrench` lässt er die berechnete Kraft und das Drehmoment am Befestigungspunkt wirken.

## Signale der Winde und der Kontakte auswerten

Das Topic `status` überträgt Nachrichten vom Typ `gz.msgs.Param`. Wenn Sie den Modellnamen ändern, ersetzen Sie `bluerov2` in den Befehlen.

| Signal | Bedeutung |
| --- | --- |
| `mode`, `length` | Ab `payout_on` (N) beginnt die Trommel, Kabel abzurollen. Unterhalb von `payout_off` wird sie bis zum Stillstand abgebremst. Bei `max` ist das gesamte verfügbare Kabel abgerollt. Die Länge ist in Metern angegeben. |
| `anchor_N`, `peak_N` | Mittlere Zugkraft an der Führung und höchste Zugkraft in den Segmenten während des Physikschritts. Unter Last holt die Winde das Kabel langsamer ein. Bei `retrieve_limit` hält sie an und läuft bei nachlassender Last wieder an. Bei `min_length` endet das Einholen. |
| `floor_drag_N`, `self_N`, `hull_N` | Reibungskraft am Meeresboden und Kontaktkräfte bei Berührung des Kabels mit sich selbst oder mit dem Rumpf. Stellen Sie `floor_z` auf die Höhe des Meeresbodens ein und legen Sie mit `hull_size` die Abmessungen des Quaders fest, der sich mit dem Rumpf bewegt. |
| `twist`, `wrap` | Axiale Verdrillung mit Vorzeichen und lokales Maß für die Biegung um Hindernisse, jeweils im Bogenmaß. An diesen Winkeln lässt sich kein Knoten erkennen. |
| `twist_ratio`, `twist_warning` | Der Anteil am Grenzwert beträgt `abs(twist) / max_twist`. Erreicht oder überschreitet er die Warnschwelle, steht das Warnsignal auf `true`. Der Playground protokolliert beide Werte in `cable.csv`. |

Fügen Sie für einen Tunnel `<mesh_model>tunnel</mesh_model>` in das Plugin ein und stellen Sie ein statisches Modell namens `tunnel` mit einem Dreiecksnetz als Kollisionsgeometrie bereit. Verwenden Sie für eine statische zylindrische Kollisionsgeometrie `<cylinder_model>post</cylinder_model>`. Geben Sie jedes Hindernis einzeln an. Die sichtbare Geometrie allein hält das Kabel nicht auf.

Standardmäßig stoppt die Simulation, wenn das Kabel sich selbst berührt. In der Vorlage ist `resolve_self_contact` aktiviert. Dadurch können sich lose Kabelabschnitte biegen, berühren und unter Reibung aneinander entlanggleiten. Bleibt eine starke Überlappung bestehen, kann die Simulation dennoch stoppen. Die Ursache finden Sie in `event`. Das Plugin stoppt Gazebo auch beim Erreichen von `max_tension` (N), `max_twist` (Betrag im Bogenmaß) oder `max_wrap` (Bogenmaß).

`max_twist` legt den Abschaltwinkel fest. Der Standardwert ist 4π rad (zwei Umdrehungen), im Playground sind es 3,14 rad (etwa eine halbe Umdrehung). Mit `<twist_warning_ratio>0.8</twist_warning_ratio>` (Standardwert) legen Sie die Warnschwelle in der SDF-Datei des Plugins fest. Der Wert muss größer als 0 und kleiner als 1 sein. Die Winde löst die Verdrehung nicht automatisch.
