# Configurare e regolare il sonar

Scegli il backend di calcolo, poi confronta copertura, dettaglio e frequenza di aggiornamento. Il [riferimento del sonar multibeam](sonar.md) contiene avvio rapido, SDF e parametri.

## Scegliere l'ambiente

Usa i [terminali POSIM preparati](terminals.md). Modifica, compila ed esegui nella stessa installazione Ubuntu, WSL o Docker; `POSIM_WS` ne indica lo spazio di lavoro. Tutti i backend richiedono i sensori di rendering di Gazebo.

| Ambiente | Opzioni |
| --- | --- |
| Linux nativo | CPU; WGPU con un adattatore Vulkan utilizzabile; CUDA con GPU NVIDIA e toolkit compatibili |
| WSL 2 o container Linux | CPU; per il calcolo GPU, adattatore e driver devono essere accessibili **dentro** l'ambiente |
| Docker/RDP su macOS | Inizia con CPU. Il container Linux non espone il dispositivo Metal del Mac. |
| macOS nativo | WGPU può usare Metal con una toolchain ROS/Gazebo nativa preparata a parte; la [guida macOS](install-macos.md) descrive Docker/RDP. |

Con il modello di ricezione predefinito, basato sulla griglia dei raggi, `auto` prova CUDA → WGPU → CPU. Per confronti controllati, seleziona esplicitamente `cpu`, `wgpu` o `cuda`. Se il backend scelto non è disponibile, il sensore non si inizializza. Consulta la [tabella delle opzioni](sonar.md#compute-backend).

Per impostare la larghezza di ricezione indipendentemente dalla griglia dei raggi, seleziona `wgpu` e aggiungi `<receiveDirectivityBeamWidth>0.02</receiveDirectivityBeamWidth>` in `<spec>`. L'esempio imposta la larghezza totale a metà potenza a 0,02 radianti. Il campo deve restare simmetrico e avere un'ampiezza inferiore a 180° su ciascun asse.

Con una larghezza positiva consulta i seguenti messaggi di avvio.

| Backend | Comportamento con una larghezza positiva |
| --- | --- |
| `cuda` | Rifiuta il secondo modello di ricezione e mostra `CUDA backend requested but failed to initialize.` |
| `auto` | Se l'inizializzazione di WGPU riesce, seleziona WGPU e mostra `SUCCESS: Auto-selected WGPU backend (CUDA unavailable)`. Altrimenti mostra `No backend supports the configured readout.` e il sensore non si avvia. |
| `wgpu` | Se WGPU non è disponibile, la verifica del modello fisico fallisce. Il log mostra `Physical readout probe failed` e `WGPU backend requested but FAILED to initialize.` Il sensore non si avvia. |
| `cpu` | Rifiuta il sensore durante il caricamento e mostra `The CPU sonar backend requires receiveDirectivityBeamWidth to be unset or zero. Use WGPU or unset receiveDirectivityBeamWidth. To use WGPU, set POSIM_SONAR_COMPUTE_BACKEND=wgpu.` |

Se `cuda`, `auto` o `wgpu` non riesce a inizializzare il modello di ricezione configurato, il sensore mostra `Sonar backend [BACKEND] cannot initialize the configured area-sinc-v1 readout (N frequencies).` `BACKEND` è l'opzione richiesta e `N` il numero interno di campioni di frequenza. Il messaggio successivo indica di impostare `POSIM_SONAR_COMPUTE_BACKEND=wgpu` su un computer con un adattatore grafico compatibile oppure di impostare `receiveDirectivityBeamWidth` a 0. Gazebo rimuove il sensore che non si è inizializzato. Gli altri sensori e la simulazione continuano a funzionare.

## Compilare i pacchetti del sonar {#build-the-sonar-packages}

Parti dall'[installazione dai sorgenti](install.md) con le dipendenze già installate. `wgpu_vendor` compila la libreria Rust anche per usare CPU. Verifica Rust e Cargo; se mancano, segui l'[installazione ufficiale](https://www.rust-lang.org/tools/install).

{{CODE:sonar-tuning:0}}

Dallo spazio di lavoro con l'ambiente caricato, compila libreria, sensore, sistema del mondo ed esempio:

{{CODE:sonar-tuning:1}}

CUDA è facoltativo. Per ignorare un toolkit installato e compilare CPU/WGPU, aggiungi `--cmake-args -DCMAKE_DISABLE_FIND_PACKAGE_CUDAToolkit=ON`. `Cargo.lock` fissa le dipendenze Rust; il primo download richiede Internet.

{{CODE:sonar-tuning:2}}

Controlla tutti e quattro i pacchetti, poi esegui l'[esempio](sonar.md#run-a-sonar-example) e ricevi immagini e dati grezzi. La presenza di un pacchetto non conferma che il sensore si carichi. Verifica i pacchetti dentro il container; se mancano, compila i sorgenti senza presumere che un tag dell'immagine li includa.

## Scegliere l'adattatore WGPU

Su Linux, esegui `vulkaninfo --summary` nell'ambiente di Gazebo, con driver e strumenti Vulkan del sistema. Un adattatore software come llvmpipe può eseguire Vulkan senza accelerazione hardware. WGPU mostra all'avvio l'adattatore selezionato.

{{CODE:sonar-tuning:3}}

| Variabile | Uso |
| --- | --- |
| `WGPU_BACKEND` | `vulkan` su Linux, `metal` in un processo macOS nativo; omettila per le impostazioni della piattaforma |
| `WGPU_ADAPTER_NAME` | Primo adattatore il cui nome contiene il testo, senza distinguere maiuscole; usa un nome mostrato dal driver o all'avvio |
| `WGPU_POWER_PREF` | `high`, `low` o `none`; predefinito `high` quando non è indicato un nome |

Imposta le variabili prima dell'avvio. Dopo averle cambiate, arresta e rilancia la simulazione: l'inizializzazione è condivisa nel processo. Il progetto [wgpu](https://github.com/gfx-rs/wgpu) descrive le API. Se l'inizializzazione o il controllo delle risorse fallisce, esamina l'adattatore e i suoi limiti. Riduci le dimensioni del sensore oppure imposta la larghezza di ricezione a 0 prima di scegliere `cpu`.

## Configurare CUDA, se necessario

Servono driver NVIDIA, compilatore/runtime CUDA, cuFFT e cuBLAS. Verifica l'ambiente di esecuzione:

{{CODE:sonar-tuning:4}}

Per i container Linux configura [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html) sull'host. Su Windows segui [CUDA su WSL](https://docs.nvidia.com/cuda/wsl-user-guide/index.html) e, se necessario, la [configurazione GPU di Docker Desktop](https://docs.docker.com/desktop/features/gpu/). Installa il driver video Windows, non un driver Linux dentro WSL. Anche il container deve avere le librerie CUDA.

Scegli un'architettura compatibile. L'esempio usa SM 75: sostituisci `75` con il valore della tua GPU. `OFF` riattiva la ricerca del toolkit dopo una compilazione solo CPU/WGPU.

{{CODE:sonar-tuning:5}}

`nvcc --list-gpu-code` elenca i target disponibili. Senza scelta esplicita vale il valore predefinito del compilatore. Con più toolkit, usa `-DCUDAToolkit_ROOT=/path/to/cuda` e aggiungi il relativo `bin` a `PATH`. Avvia l'esempio con `compute_backend:=cuda`.

## Misurare un riferimento

Mantieni fissi scena, distanza dal bersaglio e posa del sensore. Nel terminale B:

{{CODE:sonar-tuning:6}}

Interrompi con Ctrl+C, poi controlla la velocità della simulazione:

{{CODE:sonar-tuning:7}}

L'entità del mondo si chiama `default`. Registra `real_time_factor` insieme alla frequenza ricevuta: richiedere 30 Hz nel tempo simulato non garantisce 30 immagini al secondo reale. Esci con Ctrl+C.

## Regolare campionamento e portata

Modifica un valore alla volta in una copia del [SDF](sonar.md#sensor-configuration), ricompila, carica l'ambiente e avvia con la stessa posa.

| Esperimento | Confronto | Cosa osservare |
|---|---|---|
| Dettaglio angolare | 512 contro 256 fasci orizzontali, stesso campo visivo | Separazione dei bersagli e frequenza |
| Campionamento verticale | 300 contro 150 raggi | Continuità dei bersagli e tempo di calcolo |
| Copertura | Cambiare insieme portata dei raggi e `maxDistance` | Bersaglio più lontano e scala delle distanze |
| Aggiornamento | 30 contro 10 Hz | Frequenza ricevuta e fattore di tempo reale |
| Salto dei raggi | `raySkips` 10 contro 5 | Dettaglio verticale e costo di calcolo |

Il passo in distanza è `soundSpeed / (2 × bandwidth)`; la griglia ha `ceil(maxDistance / passo) + 1` celle. Con 1500 m/s, 29.9 kHz e 15 m sono 599. L'ultima coordinata può superare leggermente `maxDistance`, ma gli echi oltre portata vengono esclusi. Leggi distanze e numero di fasci dal messaggio grezzo o dal CSV.

WGPU conserva la lunghezza richiesta, anche se non è una potenza di due, e sceglie automaticamente gli stadi FFT. Portata e larghezza di banda maggiori aumentano memoria e lavoro. Nella modalità a griglia predefinita, CPU assegna gli echi alla cella di distanza più vicina; GPU elabora nel dominio delle frequenze. Confronta anche ampiezza e risposta in distanza tra backend.

Per una superficie rivolta verso il sensore, tutti i backend includono il fattore `√μ × cos θ × sensorGain` nel calcolo dell'ampiezza degli echi. La riflettività μ vale 0,001 e l'angolo di incidenza θ si misura rispetto alla normale alla superficie. Il diagramma del fascio ha guadagno unitario sull'asse.

## Conservare un confronto riproducibile

Attendi che il rendering si stabilizzi. Disattiva `writeLog` e `debugFlag` per misurare il throughput; registra separatamente con [CSV](sonar.md) o [ROS](visualization.md). In CUDA, `randomizeSpeckleNoise=false` mantiene fisso il motivo di speckle con il seme 1234. Con `true`, CUDA ricava il seme per ogni calcolo dall'orologio di sistema, con risoluzione di un secondo. WGPU genera di nuovo lo speckle a ogni fotogramma con Philox (seme 12345). Il backend CPU usa uno schema di fase fisso. Se `randomizeSpeckleNoise=true` e il backend in uso è diverso da CUDA, all'avvio compare `Only the CUDA backend uses randomizeSpeckleNoise.`

Salva SDF, revisione POSIM, backend/adattatore, versioni driver/toolkit, tempo per immagine, frequenza ricevuta, fattore di tempo reale e memoria. Confronta dati grezzi di intensità/distanza oltre alle schermate. Le [citazioni](citation.md) riportano il modello scientifico.

## Elaborazione GPU

{{MEDIA:sonar-tuning}}

Le fasi comprendono somma dei raggi, correzione dei fasci e FFT. Nel modello di ricezione su griglia di raggi, WGPU e CUDA applicano la stessa finestra periodica di Hamming agli spettri dei fasci. Il backend CPU la applica lungo le celle di distanza. Misura separatamente calcolo e trasferimenti di memoria. Figura: POSIM Notion Wiki.

Con l’SDK macOS di Gazebo Sim 10.5 testato, i mondi in cui il sonar è l’unico sensore possono arrestarsi durante l’inizializzazione di Ogre2. Se usi questo SDK, aggiungi al mondo una piccola telecamera integrata.

## Trasporto ROS su macOS nativo {#native-macos-ros-transport}

Con Fast DDS su macOS nativo, usa il profilo locale installato se non arrivano i messaggi sonar di grandi dimensioni con QoS best-effort. Il profilo prevede un segmento di memoria condivisa da 16 MiB e buffer dei messaggi di trasporto da 1 MiB. UDP su localhost usa datagrammi da 8192 byte e buffer dei socket di invio e ricezione da 2 MiB ciascuno. Imposta la variabile in ogni terminale del simulatore, del bridge e del sottoscrittore prima di avviare i processi:

{{CODE:sonar-tuning:8}}

Il profilo è facoltativo ed è limitato ai processi sullo stesso Mac. Per comunicare con altri computer, usa un profilo di rete adeguato. Se `FASTDDS_DEFAULT_PROFILES_FILE` è già impostata, integra le impostazioni della memoria condivisa in quel profilo. Queste impostazioni di trasporto ROS si applicano sia al sonar CPU sia al sonar WGPU.
