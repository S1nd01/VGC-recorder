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

## 0.7.3–0.8: training pipeline
Use local JSON files only. No tournament videos or team sheets are bundled. Authorized training is a project gate, not a legal determination by code. English identifiers, exact patch, two living active slots per side, two verified voluntary slot decisions are required by the conservative baseline. It excludes forced actions, unknown HP/species, replacements and partial decisions. Target choice, joint action coordination, special mechanics and legality simulation are not modeled.

- sheets.json: {"schema_version":1,"sheets":[...]}. Each sheet: tournament_id, series_id, player_id, source_id (authorized catalog source), verified=true, evidence, pokemon (six entries with species, four English moves, ability, item string; empty item explicitly none). No hidden SP inferred.
- decisions.json: {"schema_version":1,"decisions":[...]}. Each: game_id, side A/B, turn, state_timestamp_ms, decision_timestamp_ms, reviewed=true, player_view_verified=true, state_evidence, selection_evidence, pre_action_state with own_active/opponent_active arrays of two {slot,species,hp_percent}, actions of two {slot,selection_verified:true,forced:false,chosen:"move:Protect" or "switch:Species",legal_actions:[...],evidence_event_id}. Selection evidence must establish intended choices, not just execution. All data must be visible to player before choosing. Both players' sheets must be verified. No auto annotation.
- Prepare: python dataset/prepare_training.py --catalog dataset/annotations/local/catalog.json --games dataset/processed/games.jsonl --sheets dataset/annotations/local/sheets.json --decisions dataset/annotations/local/decisions.json --output dataset/processed/rows.jsonl
- Train: python ml/train.py --rows dataset/processed/rows.jsonl --validation worlds-2026 --test naic-2026 --output models/local/policy.json
  Holdouts are example assignments only; actual training requires eligible rows in three distinct tournaments. Different regulations/patches intentionally cause abstentions. Prefer same-patch held-out tournaments once available. The train command assumes rows generated by prepare_training, not arbitrary JSONL. Do not mix synthetic data with real training.
- Compare damage: node damage-engine/compare.cjs path/to/scenarios.json (array of explicit scenario objects accepted by engine.cjs). Run npm install in damage-engine first. Independent conditional damage scenarios only.
- Android: Report post-partita -> Confronto ML (modello locale) -> Importa modello JSON. Enter verified predecision state and legal action list manually. Imported model stays in memory; no upload. No bundled model; no automatic replay-state reconstruction. Model provenance is not certified by Android.

The policy is a frequency learner (empirical behavior cloning), not a neural network: patch/regulation + species + opponent pair + HP bucket, with two levels of backoff. Ranks only supplied legal actions with observed support >=5; frequencies normalized among observed legal choices, not success probability. Top-1/top-3 evaluation includes abstentions and reports coverage. No learned value network or complete simulator: ml/state_review.py describes visible HP only. The Android rules coach still functions without a model. Test fixtures are synthetic and never exported as a trained model.

## 0.8.1 — Tournament Annotator (PC)
Python 3.10+, browser locale. Nessuna libreria aggiuntiva. Dalla root:
    python dataset/annotator.py --catalog dataset/sources/tournaments.json
Il catalogo pubblico permette di consultare le fonti, ma blocca il salvataggio dei game. Per utilizzare una fonte realmente autorizzata, usare una copia locale del catalogo con permessi ed evidenze documentali verificati (non cambiare i flag senza un fondamento). Comando:
    python dataset/annotator.py --catalog dataset/annotations/local/catalog.json
Il server ascolta solo 127.0.0.1:8765; Ctrl+C lo chiude. Non espone file video: il browser riproduce il file scelto localmente, senza upload. Non scarica YouTube e non acquisisce VOD. Il video può essere una clip o un VOD autorizzato; indicare l'offset del file rispetto al VOD. I timestamp degli eventi sono relativi al game; start/end sono assoluti nel VOD.
1. Selezionare fonte, serie, game, giocatori, patch, mapping; scegliere il file e segnare inizio/fine.
2. Importare un registro Android oppure inserire/modificare eventi manualmente; usare il timestamp video. Salvare game. Gli ID evento derivano dall'ordine nel registro, non dall'ordine temporale.
3. Inserire team sheet verificati, con fonte autorizzata.
4. Annotare due selezioni volontarie verificabili, stato precedente e azioni legali. Se il VOD mostra soltanto l'esecuzione, non considerare automaticamente verificata la selezione. Il backend usa prepare_training; rifiuta decisioni incomplete.
5. Il workspace produce manifest.json, reports/*.json, sheets.json e decisions.json, tutti sotto annotations/local. Per aggiornare eventi con decisioni già salvate occorre rimuovere prima le decisioni interessate. I file vecchi dei report sono conservati per evitare perdita in caso di interruzione. Usare i comandi build_dataset e prepare_training già documentati.
Limiti: prima GUI manuale, nessun OCR diretto dei VOD, nessuna riapertura di bozze dal workspace nel browser (reimportare il report locale e reinserire metadati). Nessun dataset reale o modello prodotto da questa release. I permessi dichiarati sono controllati, non certificati. Android resta 0.8.0-alpha.

## 0.9 technical beta
- Offline OCR: install FFmpeg (ffmpeg and ffprobe) and Tesseract (eng/ita language data) on PATH. Use a single authorized local video, an entry JSON with the manifest fields and source rights documented, and optionally a JSON array of normalized crop regions [x,y,width,height]. Full frame is default; calibrate regions for each broadcast layout. Example:
    python dataset/video_ocr.py --catalog dataset/annotations/local/catalog.json --entry dataset/annotations/local/entry.json --video dataset/media/game.mp4 --offset-ms 0 --output dataset/annotations/local/ocr.json
  For a clipped game, offset is the clip's start in the original VOD. Set --regions dataset/regions.example.json or a calibrated local file. Every candidate requires human review. No automatic species recognition, pixel HP estimation or target attribution. Import OCR JSON into annotator. No network download.
- Reopen: select a saved game, reopen metadata and events, select original video again. Team sheet changes are rejected if they invalidate saved decisions.
- Audit/export: python dataset/audit_workspace.py --catalog dataset/annotations/local/catalog.json --output dataset/processed/rows.jsonl
  Reports counts, review coverage, eligible decisions, and patch/tournament distribution. Refuses empty export. Train only on validated real rows; no synthetic model included.
- Reproduce metrics: python ml/evaluate_model.py --model models/local/policy.json --rows dataset/processed/rows.jsonl
  Checks dataset hash, training partition counts and computes held-out metrics including by patch.
- Android 0.9 persists imported JSON model in private app storage, supports removal, still requires manual verified predecision inputs and legal actions. No automated full replay ML inference.
Beta gates: 1) authorized media and team lists; 2) real annotated games and OCR precision/recall against manual gold labels; 3) same-patch held-out tournaments, adequate coverage and top-k evaluation; 4) APK build/lint/tests and device regression. These gates are not satisfied simply by version number.

## 0.9.2–0.9.8 beta
All outputs are local. No new media acquired, no real trained model bundled.
- OCR calibration: annotate a complete gold report of the same segment, with gold_complete=true and all events reviewed. Run:
    python dataset/ocr_benchmark.py --candidate dataset/annotations/local/ocr.json --gold dataset/annotations/local/gold.json --tolerance-ms 1500
  Exact normalized displayed names/moves/HP, one-to-one temporal matching; turn/side separately compared. Gold labels must cover the whole segment. Results on synthetic fixtures are not estimates of real OCR accuracy.
- Visual candidates: create a calibrated profile from vision_profile.example.json (illustrative coordinates/colors only), then remove example_only after calibrating. Bar crop must contain the bar interior, left-to-right fill and known colors. For sprite matching provide a sprite object with region and templates mapping species to local raw RGB24 32x32 reference files of the same visual layout, at least two distinct species. Use only authorized local references; no automatic sprite acquisition. Command:
    python dataset/vision_candidates.py --catalog dataset/annotations/local/catalog.json --entry dataset/annotations/local/entry.json --video dataset/media/game.mp4 --profile dataset/annotations/local/vision.json --times-ms 1000 3000 --output dataset/annotations/local/visual.json
  Offset is supported via --offset-ms. Outputs estimates with review_required, not report events. Template matching rejects low-margin matches, not a neural classifier; real calibration required. No Android pixel inference.
- OCR performance: cache last identical crop per region, count Tesseract calls/cache hits/region failures. No claimed speedup until measured on real recordings.
- Train directly from validated workspace, select one regulation and exact patch, with independent train/validation/test tournaments:
    python ml/train_workspace.py --catalog dataset/annotations/local/catalog.json --regulation m-c --version PATCH --validation VALIDATION_ID --test TEST_ID --rows-output dataset/processed/rows-098.jsonl --model-output models/local/policy-098.json
  Replace placeholders with actual values. Rejects no rows/empty splits; reports uniform-legal expected top-k and patch-only baseline in addition to policy metrics. Use evaluate_model.py to verify core metrics. This does not train a value network.
- Batch Android review: export the exact reviewed Android report JSON, identify the identical game and own side in the annotated workspace, then:
    python ml/review_pack.py --catalog dataset/annotations/local/catalog.json --report dataset/annotations/local/android-report.json --game-id GAME_ID --own-side A --output dataset/processed/review-pack.json
  Only uniquely linked confirmed own MOVE events with species/turn, max 200. Switches, ambiguous events and missing predecision states are excluded. Copy pack and model to phone. Open match report -> Confronto ML -> Importa modello JSON -> Importa pacchetto di revisione -> confirm same game/side and predecision/legal actions. The app checks exact report hash, event evidence and input shape, ranks all eligible rows and can export TXT. No automatic decision extraction from raw video, no claim of optimal play; possible overlap with training is explicitly noted. Editing the report invalidates the pack.

## 1.0.0-rc1
Example visual profile rejected until calibrated; Android verifies all three learned count levels, preserves the prior model on failed replacement and refuses batch export after report changes. See docs/RELEASE.md. No real model trained or released.
