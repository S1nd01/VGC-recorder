# Champions tournament dataset — 0.7.2

Catalogo di riferimenti verificati il 2 dicembre 2026. Non contiene video, partite annotate o dati pronti per addestramento. Partire dalla finale Masters LAIC, poi ampliare alle Swiss e al Top Cut per limitare il bias di selezione. Le trasmissioni Day 1/2 possono contenere categorie diverse: selezionare solo Masters. Non duplicare la stessa partita quando compare in più trasmissioni.

## Uso e diritti
Le URL pubbliche sono riferimenti, non autorizzazioni per acquisizione o training. Prima di importare media o annotazioni per addestramento verificare condizioni della piattaforma e diritti applicabili; registrare il fondamento dell'autorizzazione, fonte e data. Nessun download automatizzato implementato. Conservare materiale autorizzato fuori da Git. Nessun dato di minori nel pilota.

## Prossimo step
Segmentare manualmente gli incontri autorizzati con start/end in millisecondi, ID torneo/serie/game e regolamento. Annotare stato disponibile prima della scelta, azione osservata, lato, bersaglio, evidenza e campi ignoti. Non inserire esiti futuri nelle feature. Gli Open Team Lists non implicano conoscenza di SP o HP nascosti. Verificare anche la versione delle meccaniche: regolamento uguale non garantisce patch uguale.

Separare train/validation/test per torneo e serie, e valutare su regolamenti non visti separatamente. Le tre fonti iniziali non costituiscono un benchmark sufficiente. Nessun modello addestrato.

## Verifica
Dalla root: python dataset/validate_catalog.py
Test: python -m unittest discover -s dataset/tests
Solo libreria standard Python 3.10+.

## Tournament Dataset Builder (0.7.2)
Importazione offline di registri JSON Android schema 1/2, oppure registri annotati localmente nello stesso formato. Non scarica o segmenta fisicamente i video, non esegue OCR sui VOD, non genera etichette di training automaticamente.

1. Verificare autorizzazione al training e, se serve acquisizione media, autorizzazione separata al download. Conservare una copia locale del catalogo in annotations/local con evidenza documentale, senza modificare lo stato delle fonti pubbliche in Git.
2. Creare manifest.json in annotations/local a partire da annotations/manifest.example.json. Ogni game richiede tournament_id, source_id (VOD), division=masters, series_id stabile, game_number (1-based), players {"A":"id-stabile","B":"id-stabile"}, start_ms ed end_ms (intervallo VOD, fine esclusa), report (percorso relativo nella stessa cartella), game_version se nota. Numeri e ID non vanno inventati: annotarli dalla partita effettiva. Riutilizzare lo stesso ID serie per tutte le partite della serie, anche da fonti diverse.
3. Il report deve usare timestamp relativi alla singola partita e duration_ms esattamente uguale a end_ms-start_ms. Se own/opponent è stato verificato per il video, aggiungere report_side_mapping {"own":"A","opponent":"B"} e side_mapping_evidence; altrimenti actor_side resta null.
4. Dalla root: python dataset/build_dataset.py --catalog dataset/annotations/local/catalog.json --manifest dataset/annotations/local/manifest.json --output dataset/processed/games.jsonl
5. Il builder conserva candidati OCR, flag revisione, evidenza, specie e HP; verifica i riferimenti, intervalli, ID e integrità del file tramite SHA-256. Non sovrascrive un output esistente. Tutti i record hanno decisions vuoto: una mossa osservata non è necessariamente una scelta del giocatore (es. mossa forzata), e le informazioni dello stream possono includere dati non disponibili al giocatore.
6. schemas/decision.example.json illustra una futura annotazione pre-azione per entrambi gli slot. È sintetica, non valida per il training. Prossimi step: team sheet, validatore decisionale, split per torneo/serie, riconoscimento su video autorizzati.

Controlli sui permessi verificano solo i campi dichiarati, non l'autenticità del documento legale. Il catalogo iniziale resta bloccato per training. I controlli sui duplicati valgono dentro un singolo manifest; unire i manifest prima di produrre il dataset. Nessun esempio reale acquisito.
