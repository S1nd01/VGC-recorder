# Champions tournament dataset — 0.7.1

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
