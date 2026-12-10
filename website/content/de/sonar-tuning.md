# Sonar konfigurieren und abstimmen

Wähle ein Rechenbackend und vergleiche anschließend Reichweite, Detailgrad und Aktualisierungsrate. Die [Mehrstrahlsonar-Referenz](sonar.md) enthält Schnellstart, SDF und Parameter.

## Ausführungsumgebung wählen

Nutze die [vorbereiteten POSIM-Terminals](terminals.md). Bearbeite, baue und starte in derselben Ubuntu-, WSL- oder Docker-Umgebung; `POSIM_WS` bezeichnet deren Workspace. Alle Rechenbackends benötigen Gazebos Rendering-Sensoren.

| Umgebung | Möglichkeiten |
| --- | --- |
| Natives Linux | CPU; WGPU mit nutzbarem Vulkan-Adapter; CUDA mit geeigneter NVIDIA-GPU und Toolkit |
| WSL 2 oder Linux-Container | CPU; für GPU-Berechnungen müssen Adapter und Treiber **innerhalb** der Umgebung verfügbar sein |
| macOS mit Docker/RDP | Beginne mit CPU. Der Linux-Container stellt das Metal-Gerät des Macs nicht bereit. |
| Natives macOS | WGPU kann Metal mit einer separat eingerichteten nativen ROS-/Gazebo-Werkzeugkette nutzen; die [macOS-Anleitung](install-macos.md) beschreibt Docker/RDP. |

Für das Standardmodell mit Strahlenraster versucht `auto` die Backends in der Reihenfolge CUDA → WGPU → CPU. Wähle für Vergleichsmessungen ausdrücklich `cpu`, `wgpu` oder `cuda`. Ist das gewählte Backend nicht verfügbar, schlägt die Sensorinitialisierung fehl. Siehe die [Auswahltabelle](sonar.md#compute-backend).

Wähle `wgpu`, um die Empfangsbreite unabhängig vom Strahlenraster festzulegen. Füge dazu `<receiveDirectivityBeamWidth>0.02</receiveDirectivityBeamWidth>` in `<spec>` ein. Das Beispiel setzt die volle Halbwertsbreite der Leistung auf 0,02 Radiant. Der Fächer muss symmetrisch und auf jeder Achse schmaler als 180° sein.

Bei einer positiven Breite helfen diese Meldungen, das Startverhalten einzuordnen.

| Backend | Verhalten bei positiver Breite |
| --- | --- |
| `cuda` | Weist das zweite Empfangsmodell zurück und meldet `CUDA backend requested but failed to initialize.` |
| `auto` | Wählt WGPU, wenn dessen Initialisierung gelingt, und meldet `SUCCESS: Auto-selected WGPU backend (CUDA unavailable)`. Andernfalls erscheint `No backend supports the configured readout.` und der Sensor startet nicht. |
| `wgpu` | Ist WGPU nicht verfügbar, scheitert die Prüfung des physikalischen Empfangsmodells. Im Protokoll stehen `Physical readout probe failed` und `WGPU backend requested but FAILED to initialize.` Der Sensor startet nicht. |
| `cpu` | Weist den Sensor beim Laden zurück und meldet `The CPU sonar backend requires receiveDirectivityBeamWidth to be unset or zero. Use WGPU or unset receiveDirectivityBeamWidth. To use WGPU, set POSIM_SONAR_COMPUTE_BACKEND=wgpu.` |

Wenn `cuda`, `auto` oder `wgpu` das Empfangsmodell nicht initialisieren kann, meldet der Sensor `Sonar backend [BACKEND] cannot initialize the configured area-sinc-v1 readout (N frequencies).` Dabei steht `BACKEND` für die gewählte Einstellung und `N` für die interne Zahl der Frequenzwerte. Die nächste Meldung empfiehlt, auf einem Rechner mit unterstütztem Grafikadapter `POSIM_SONAR_COMPUTE_BACKEND=wgpu` zu setzen oder `receiveDirectivityBeamWidth` auf 0 zu setzen. Gazebo entfernt den Sensor. Die übrigen Sensoren und die Simulation laufen weiter.

## Sonarpakete bauen {#build-the-sonar-packages}

Ausgangspunkt ist die [Installation aus dem Quellcode](install.md) mit allen Abhängigkeiten. `wgpu_vendor` baut die Rust-Bibliothek auch für CPU-Betrieb. Prüfe Rust und Cargo; fehlen sie, folge der [offiziellen Installationsanleitung](https://www.rust-lang.org/tools/install).

{{CODE:sonar-tuning:0}}

Baue Bibliothek, Sensor, Weltsystem und Beispiel im Workspace mit geladener Umgebung:

{{CODE:sonar-tuning:1}}

CUDA ist optional. Um ein installiertes Toolkit beim CPU-/WGPU-Build auszulassen, ergänze `--cmake-args -DCMAKE_DISABLE_FIND_PACKAGE_CUDAToolkit=ON`. `Cargo.lock` fixiert die Rust-Abhängigkeiten; der erste Download benötigt Internet.

{{CODE:sonar-tuning:2}}

Prüfe alle vier Pakete und starte das [Beispiel](sonar.md#run-a-sonar-example), bis Bilder und Rohdaten ankommen. Ein Paketeintrag bestätigt noch keinen geladenen Sensor. Prüfe die Pakete im Container; fehlen sie, baue aus den Quellen. Ein Image-Tag allein bestätigt ihren Inhalt nicht.

## WGPU-Adapter auswählen

Führe unter Linux `vulkaninfo --summary` in Gazebos Umgebung aus. Nutze die Vulkan-Treiber und -Werkzeuge des Systems. Softwareadapter wie llvmpipe können Vulkan ohne Hardwarebeschleunigung ausführen. WGPU nennt den gewählten Adapter beim Start.

{{CODE:sonar-tuning:3}}

| Variable | Bedeutung |
| --- | --- |
| `WGPU_BACKEND` | `vulkan` unter Linux, `metal` im nativen macOS-Prozess; ohne Angabe gelten Plattformvorgaben |
| `WGPU_ADAPTER_NAME` | Erster Adapter, dessen Name den Text enthält, unabhängig von Groß-/Kleinschreibung; verwende einen Namen aus Treiber- oder Startausgabe |
| `WGPU_POWER_PREF` | `high`, `low` oder `none`; ohne Adapternamen standardmäßig `high` |

Setze die Variablen vor dem Start. Beende und starte die Simulation nach Änderungen erneut: Die Initialisierung wird im Prozess gemeinsam genutzt. Das [wgpu-Projekt](https://github.com/gfx-rs/wgpu) beschreibt die APIs. Prüfe bei Initialisierungs- oder Ressourcenfehlern den Adapter und seine Grenzen. Verkleinere die Sensordimensionen oder setze die Empfangsbreite auf 0, bevor du `cpu` wählst.

## CUDA optional einrichten

Benötigt werden NVIDIA-Treiber, CUDA-Compiler und -Laufzeit, cuFFT und cuBLAS. Prüfe die Ausführungsumgebung:

{{CODE:sonar-tuning:4}}

Richte für Linux-Container das [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html) auf dem Host ein. Unter Windows gelten [CUDA unter WSL](https://docs.nvidia.com/cuda/wsl-user-guide/index.html) und gegebenenfalls die [GPU-Einrichtung von Docker Desktop](https://docs.docker.com/desktop/features/gpu/). Installiere den Windows-Anzeigetreiber, keinen Linux-Anzeigetreiber in WSL. Auch der Container braucht CUDA-Bibliotheken.

Wähle eine von GPU und Toolkit unterstützte Architektur. Ersetze im SM-75-Beispiel `75` durch den Wert deiner GPU. `OFF` aktiviert die Toolkit-Suche nach einem reinen CPU-/WGPU-Build wieder.

{{CODE:sonar-tuning:5}}

`nvcc --list-gpu-code` zeigt unterstützte Ziele. Ohne Angabe gilt die Compilervorgabe. Wähle bei mehreren Toolkits `-DCUDAToolkit_ROOT=/path/to/cuda` und nimm dessen `bin` in `PATH` auf. Starte das Beispiel mit `compute_backend:=cuda`.

## Ausgangsmessung aufnehmen

Halte Szene, Zielentfernung und Sensorpose konstant. Miss in Terminal B:

{{CODE:sonar-tuning:6}}

Beende mit Strg+C und prüfe die Simulationsgeschwindigkeit:

{{CODE:sonar-tuning:7}}

Die Weltentität heißt `default`. Erfasse `real_time_factor` zusammen mit der Empfangsrate: Angeforderte 30 Hz Simulationszeit garantieren keine 30 Bilder pro realer Sekunde. Beende die Anzeige mit Strg+C.

## Abtastung und Reichweite abstimmen

Ändere jeweils einen Wert in einer Kopie des [SDF](sonar.md#sensor-configuration), baue neu, lade die Umgebung und starte mit derselben Pose.

| Versuch | Vergleich | Beobachtung |
|---|---|---|
| Winkeldetail | 512 gegen 256 horizontale Strahlen bei gleichem Sichtfeld | Zieltrennung und empfangene Rate |
| Vertikale Abtastung | 300 gegen 150 Strahlen | Zielkontinuität und Rechenzeit |
| Abdeckung | Strahlreichweite und `maxDistance` gemeinsam ändern | Entferntestes Ziel und Entfernungsachse |
| Aktualisierung | 30 gegen 10 Hz | Empfangsrate und Echtzeitfaktor |
| Strahlen überspringen | `raySkips` 10 gegen 5 | Vertikale Details und Rechenaufwand |

Der Entfernungsabstand ist `soundSpeed / (2 × bandwidth)`; das Raster hat `ceil(maxDistance / Abstand) + 1` Zellen. Bei 1500 m/s, 29.9 kHz und 15 m sind es 599. Die letzte Koordinate kann `maxDistance` leicht überschreiten; Echos außerhalb der Reichweite werden ausgeschlossen. Lies Entfernungen und Strahlzahl aus Rohdaten oder CSV.

WGPU erhält die angeforderte Transformationslänge auch bei Nicht-Zweierpotenzen und wählt die FFT-Stufen automatisch. Größere Reichweite und Bandbreite erhöhen Speicherbedarf und Rechenaufwand. Im Standardraster ordnet CPU Echos der nächsten Entfernungszelle zu; GPU verarbeitet im Frequenzbereich. Vergleiche beim Backendwechsel auch Amplitude und Entfernungsantwort.

Bei einer dem Sensor zugewandten Fläche geht der Faktor `√μ × cos θ × sensorGain` in allen Backends in die Echoamplitude ein. Dabei ist μ das Reflexionsvermögen (0,001) und θ der Einfallswinkel zur Oberflächennormalen. Auf der Strahlachse beträgt der Gewinn des Strahlmusters 1.

## Vergleich reproduzierbar aufzeichnen

Lass den Renderer warmlaufen. Schalte `writeLog` und `debugFlag` für Durchsatzmessungen aus; zeichne getrennt mit [CSV](sonar.md) oder [ROS](visualization.md) auf. Bei CUDA hält `randomizeSpeckleNoise=false` das Specklemuster mit Startwert 1234 fest. Bei `true` liest CUDA für jede Berechnung die Systemzeit mit Sekundenauflösung als Startwert. WGPU erzeugt das Specklemuster für jedes Bild mit Philox neu (Startwert 12345). Das CPU-Backend verwendet ein festes Phasenmuster. Bei `randomizeSpeckleNoise=true` und einem anderen Backend als CUDA erscheint beim Start `Only the CUDA backend uses randomizeSpeckleNoise.`

Bewahre SDF, POSIM-Revision, Backend/Adapter, Treiber-/Toolkit-Versionen, Bildzeit, Empfangsrate, Echtzeitfaktor und Speichernutzung auf. Vergleiche rohe Intensitäts-/Entfernungsdaten zusätzlich zu Screenshots. Die [Quellenangaben](citation.md) nennen das Forschungsmodell.

## GPU-Verarbeitung

{{MEDIA:sonar-tuning}}

Die Stufen umfassen Strahlsummierung, Strahlkorrektur und FFT. Beim Empfangsmodell mit Strahlenraster wenden WGPU und CUDA dasselbe periodische Hamming-Fenster auf die Empfangsspektren an. Das CPU-Backend wendet es entlang der Entfernungszellen an. Miss Berechnung und Speichertransfers getrennt. Abbildung: POSIM Notion Wiki.

Mit dem getesteten macOS-SDK von Gazebo Sim 10.5 können Welten mit Sonar als einzigem Sensor bei der Ogre2-Initialisierung abstürzen. Fügen Sie bei diesem SDK eine kleine integrierte Kamera zur Welt hinzu.

## ROS-Transport unter nativem macOS {#native-macos-ros-transport}

Wenn unter nativem macOS mit Fast DDS große Best-Effort-Sonarnachrichten fehlen, verwende das installierte lokale Profil. Es stellt ein Shared-Memory-Segment mit 16 MiB und Transportnachrichtenpuffer mit 1 MiB bereit. Für UDP über localhost nutzt es 8192 Byte große Datagramme und Sende- und Empfangspuffer mit jeweils 2 MiB. Setze die Variable vor dem Start in jedem Terminal für Simulator, Bridge und Abonnent:

{{CODE:sonar-tuning:8}}

Das Profil ist optional und auf Prozesse auf demselben Mac beschränkt. Verwende für die Kommunikation mit anderen Rechnern ein geeignetes Netzwerkprofil. Falls `FASTDDS_DEFAULT_PROFILES_FILE` bereits gesetzt ist, übernimm die Shared-Memory-Einstellungen in dieses Profil. Diese ROS-Transporteinstellungen gelten für CPU- und WGPU-Sonar.
