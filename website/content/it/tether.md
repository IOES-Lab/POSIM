# Cavo ombelicale e verricello del BlueROV2

Quando la tensione sul guidacavo sblocca il freno, il verricello in superficie fila il cavo. Se il ROV inverte la rotta, il cavo in eccesso rimane in acqua finché non dai il comando di recupero.

Prepara [due terminali](terminals.md). Per compilare nell’area di lavoro di POSIM servono Cargo e Rust. Carica l’ambiente dell’area di lavoro in ogni terminale.

{{CODE:tether:0}}

## bluerov2 playground

Il BlueROV2 parte dalla superficie, si posa sul fondo e risale fino a 2,32 m di profondità. Rimane a quella quota per 4 s, poi ridiscende e si allinea all’ingresso del tunnel. Solo quando anche la poppa è uscita dal tunnel, il ROV vira di 180° e lo ripercorre in marcia avanti. Al ritorno il verricello non recupera il cavo, che si allenta e si ripiega per effetto della corrente trasversale di 0,17 m/s.

In `control.py`, la tabella `stage` definisce per ogni fase la posizione di destinazione (x, y, z) in metri nel sistema di riferimento globale di Gazebo. Il controllore esterno stima la posizione integrando le velocità nel sistema di riferimento del veicolo. Prima di cambiare fase verifica la distanza misurata dal sonar frontale e lo stato del cavo. Invia comandi MAVLink `MANUAL_CONTROL` ad ArduSub SITL senza caricare punti di passaggio. ArduSub aziona i propulsori. La telecamera registra il passaggio.

Le tre dimostrazioni puntano a funzionare in tempo reale (1×). Nel Playground il sonar frontale mantiene un’apertura orizzontale di 130° e riduce quella verticale a 2°. È inclinato di 5° verso l’alto per evitare che i fasci inferiori sfiorino il fondo.

<figure><video controls preload="none" playsinline aria-label="Il BlueROV2 attraversa lo stesso tunnel all’andata e al ritorno" width="1600" height="926" poster="{{ASSET_PREFIX}}media/tether/stern.jpg" src="{{ASSET_PREFIX}}media/tether/it/tunnel.mp4"></video><figcaption>La telecamera esterna di Gazebo, la telecamera del ROV e il sonar hanno registrato contemporaneamente lo stesso percorso in POSIM. Nella vista esterna, le pareti della vasca e del tunnel nascondono alcuni tratti del cavo. Per renderlo più visibile, il cavo da 7,6 mm appare sullo schermo con un diametro di 14 mm.</figcaption></figure>

Per entrambi gli esempi servono un’installazione completa di POSIM con ROS 2, `gz-sim10` e POSIM Underwater e il pacchetto Rust per il cavo compilato in precedenza. I plugin nativi hanno estensione `.dylib` su macOS e `.so` su Linux. Per il tunnel, verifica che `ardusub` sia nel `PATH`, installa i pacchetti Python `numpy`, `Pillow` e `pymavlink` e lascia libera la porta locale 9232.

{{CODE:tether:1}}

Al primo preavviso dopo il secondo passaggio nel tunnel, il controllore corregge la prua desiderata in senso opposto alla torsione. Mantiene la correzione anche durante lo stazionamento. Per un confronto, esegui `mission.py` con `--no-twist-avoidance`. Il preavviso e l’arresto automatico restano attivi.

La missione avvia un server Gazebo locale senza interfaccia grafica. Per seguirla in diretta, carica lo stesso ambiente di lavoro in un secondo terminale. Imposta `GZ_PARTITION` sul valore visualizzato nel primo terminale e `GZ_IP` su `127.0.0.1`, poi esegui `gz sim -g`. Nella directory di esecuzione trovi le stime di navigazione in `nav.csv` e lo stato del cavo in `cable.csv`. La missione si arresta se interviene la protezione del cavo.

## Rilievo sotto la banchisa di MOSAiC

La geometria del ghiaccio deriva dalle [osservazioni del ghiaccio marino della spedizione MOSAiC](https://doi.org/10.1594/PANGAEA.971872) del 5 maggio 2020 (Anhaus et al., 2024, CC BY 4.0). La porzione di griglia di 99 × 99 punti conserva la profondità misurata della faccia inferiore del ghiaccio e la distanza originale tra i punti, che varia leggermente intorno a 0,5 m. La trama del ghiaccio è illustrativa. La demo in tempo reale e il video usano gli stessi materiali per il rendering fisico del veicolo e della custodia del sonar.

<figure><video controls preload="none" playsinline aria-label="Il BlueROV2 Heavy rileva la superficie inferiore della banchisa" width="1600" height="900" poster="{{ASSET_PREFIX}}media/tether/ice.jpg" src="{{ASSET_PREFIX}}media/tether/ice.mp4"></video><figcaption>A 5,45 m di profondità il BlueROV2 Heavy passa sotto una cresta di ghiaccio, si ferma per 4 s e arretra di 1,4 m. Poi riprende la marcia avanti senza cambiare rotta e risale fino a 3,85 m di profondità. Il sonar multifascio è rivolto verso l’alto.</figcaption></figure>

{{CODE:tether:2}}

Nel mondo `ice` il cavo esce a 1,87 m di profondità, 30 cm sotto la superficie inferiore del ghiaccio. La simulazione ipotizza una fibra ottica con guaina, diametro esterno di 3 mm e massa lineare di 8,2 g/m. In acqua di mare con densità di 1.025 kg/m³ il peso apparente è di circa 0,0094 N/m. Il cavo si incurva verso il basso man mano che il ROV si allontana. A 0,35 N di tensione il verricello inizia a svolgere il cavo, con una resistenza per attrito di 0,28 N. Quando il ROV arretra, il verricello non recupera il cavo automaticamente e la parte allentata affonda lentamente. Il diametro visualizzato è di 16 mm. Puoi controllare la lunghezza svolta e la tensione su `/ice/tether`.

## Prova il verricello

Il [mondo di esempio](https://github.com/IOES-Lab/POSIM/blob/main/gazebo/posim_gz_tether/examples/bluerov2_tether.sdf) permette di provare il verricello separatamente. Un BlueROV2 zavorrato scende per effetto del proprio peso e tira il cavo attraverso la guida. L’esempio usa un solo corpo e funziona senza tunnel, pilota automatico o sonar.

Avvia Gazebo. Osserva come si estende il cavo a partire dalla guida arancione a poppa mentre il ROV scende.

{{CODE:tether:3}}

<figure><img src="{{ASSET_PREFIX}}media/tether/bluerov2.png" width="420" loading="lazy" alt="Cavo giallo tra il guidacavo in superficie e la poppa del BlueROV2 in discesa"></figure>

Attendi che il ROV si posi sul fondo. In un secondo terminale, leggi lo stato, avvia il recupero e leggi di nuovo lo stato mentre il ROV risale.

{{CODE:tether:4}}

Attendi che `mode` passi a `min`. Sblocca il verricello per far scendere di nuovo il veicolo.

{{CODE:tether:5}}

## Modello SDF

Inserisci questo plugin nell’elemento `<model>` del veicolo. Imposta `anchor` nelle coordinate del mondo. Per `attachment` e `hull_center` usa il sistema di riferimento di `link_name`. Esprimi tutte e tre le posizioni in metri. Scegli punti distinti per le due estremità e un valore di `initial_length` sufficiente a coprire la distanza che le separa. In questo esempio il verricello può filare fino a 300 m di cavo. Posiziona il punto di attacco all’esterno del volume di collisione dello scafo, a una distanza dalla superficie superiore al raggio del cavo.

Imposta la distanza nominale tra i nodi in metri con `<spacing>0.05</spacing>`, come in bluerov2 playground. A parità di lunghezza, dimezzando la distanza si ottiene circa il doppio dei segmenti. Il numero di nodi varia quando il verricello svolge o recupera il cavo. In `cable.csv` trovi il numero effettivo di nodi (`nodes`) e il tempo di calcolo per passo in microsecondi (`solver_us`). La dimostrazione sotto il ghiaccio usa `<spacing>0.06</spacing>`.

Per regolare solo la luminosità del cavo, imposta `<visual_brightness>1.55</visual_brightness>` come in bluerov2 playground. Le demo sotto il ghiaccio e con il verricello usano `1.25`. Il valore predefinito è 1 e l’intervallo va da 0 a 2. Con 0 il cavo scompare dalla vista e il calcolo prosegue. Il cavo risente ancora della luce della scena. `visual_diameter` regola il diametro visibile in metri. Queste impostazioni non modificano la resistenza, la spinta di galleggiamento o il sonar.

{{CODE:tether:6}}

Con questi valori il cavo affonda. Calibra i parametri in base al tuo cavo. Usa `diameter` per i calcoli fisici. Se `visual_diameter` è positivo, Gazebo disegna il cavo tramite `MarkerManager`. Mantieni questo plugin dell’interfaccia grafica anche nei mondi personalizzati.

## Come il cavo trasmette le forze al ROV

- **Peso e spinta idrostatica.** Il carico per metro diretto verso il basso è `(mass_per_m − density × displaced_area) × 9.81` N/m. Se il valore è negativo, il cavo risale. Misura separatamente la massa a secco e il volume d’acqua spostato per metro di cavo. La massa aggiunta aumenta l’inerzia di `added_mass × density × displaced_area` kg/m.
- **Corrente.** Il codice in Rust scompone la velocità dell’acqua rispetto al cavo in movimento nelle componenti normale e tangenziale. La resistenza quadratica nelle due direzioni dipende rispettivamente da `cd_normal` e `cd_tangent`. Imposta `current` lungo gli assi del mondo (m/s) oppure pubblica un messaggio `gz.msgs.Vector3d` su `/ocean_current` per sostituire il valore impostato.
- **Allungamento e flessione.** Il solutore aggiunge o rimuove segmenti in corrispondenza del guidacavo. Risolve un sistema tridiagonale per i vincoli assiali con rigidezza `ea` (N) e tiene conto della rigidezza flessionale `ei` (N·m²). Riducendo `spacing` (m) si rappresentano curve più strette a un costo di calcolo maggiore. Prima di usare un cavo più lungo, riduci la distanza tra i nodi e il passo temporale `substep` (s) e ricontrolla la tensione massima e i contatti.
- **Torsione.** Il solutore trasporta un sistema di riferimento lungo il cavo e misura la rotazione della guida di poppa rispetto a tale sistema. Il momento di richiamo lungo l’asse dell’ultimo segmento è `−gj × twist / length` (N·m). Una variazione di rotta di 180° non comporta necessariamente mezzo giro di torsione.

Prima di ogni aggiornamento della fisica, l’[adattatore di Gazebo](https://github.com/IOES-Lab/POSIM/blob/main/gazebo/posim_gz_tether/src/TetherSystem.cc) trasmette posizione e orientamento della guida di poppa al [solutore in Rust](https://github.com/IOES-Lab/TetherDyn/tree/3e434868dda0debfa5ca258e55818d994bf312c9/src). Applica la forza e il momento risultanti nel punto di attacco tramite `AddWorldWrench`.

## Leggi i segnali del verricello e dei contatti

Il topic `status` trasmette messaggi `gz.msgs.Param`. Se cambi il nome del modello, sostituisci `bluerov2` nei comandi.

| Segnale | Interpretazione |
| --- | --- |
| `mode`, `length` | Alla soglia `payout_on` (N) il tamburo inizia a filare il cavo. Al di sotto di `payout_off` rallenta fino a fermarsi. `max` indica che tutto il cavo disponibile è in acqua. La lunghezza è espressa in metri. |
| `anchor_N`, `peak_N` | Carico medio sul guidacavo e tensione massima tra i segmenti durante il passo di simulazione. Il recupero rallenta sotto carico, si interrompe alla soglia `retrieve_limit` e riprende quando il carico diminuisce. Termina a `min_length`. |
| `floor_drag_N`, `self_N`, `hull_N` | Forze dovute all’attrito sul fondo, all’autocontatto del cavo e al contatto con lo scafo. Imposta `floor_z` alla quota del fondale e usa `hull_size` per dimensionare il parallelepipedo che si muove con lo scafo. |
| `twist`, `wrap` | Torsione assiale con segno e misura locale della flessione attorno agli ostacoli, entrambe in radianti. Questi angoli non permettono di identificare un nodo. |
| `twist_ratio`, `twist_warning` | Il rapporto si calcola con `abs(twist) / max_twist`. Quando il rapporto raggiunge o supera la soglia, il segnale di preavviso assume il valore `true`. Il Playground registra entrambi i valori in `cable.csv`. |

Per un tunnel, aggiungi `<mesh_model>tunnel</mesh_model>` nel plugin e fornisci un modello statico chiamato `tunnel` con una mesh triangolare di collisione. Per una geometria di collisione cilindrica statica, usa `<cylinder_model>post</cylinder_model>`. Elenca esplicitamente ogni ostacolo. La sola geometria visiva non blocca il cavo.

Per impostazione predefinita, l’autocontatto arresta la simulazione. Il modello SDF attiva `resolve_self_contact` per consentire al cavo allentato di piegarsi, toccare sé stesso e scorrere con attrito. Una compenetrazione profonda che il solutore non riesce a correggere può comunque arrestare la simulazione. Consulta `event` per conoscere la causa. Il plugin arresta Gazebo anche al raggiungimento di `max_tension` (N), `max_twist` (valore assoluto in radianti) o `max_wrap` (radianti).

`max_twist` imposta l’angolo di torsione che arresta la simulazione. Il valore predefinito è 4π rad (due giri). In Playground è 3,14 rad (circa mezzo giro). Nel file SDF del plugin, `<twist_warning_ratio>0.8</twist_warning_ratio>` imposta la soglia di preavviso predefinita. Il valore deve essere maggiore di 0 e minore di 1. Il verricello non elimina la torsione automaticamente.
