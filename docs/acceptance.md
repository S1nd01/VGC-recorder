# Test di accettazione (da eseguire su Android reale)

- Rifiuto consenso: nessun file e nessuna registrazione.
- Consenso: servizio visibile, passaggio a Champions, video acquisito senza audio.
- Stop dalla notifica: MP4 finalizzato e riproducibile, una voce nell'archivio.
- Stop dal sistema: chiusura del servizio e finalizzazione del file se possibile.
- Sessione troppo breve / errore codec: nessun MP4 non valido in archivio.
- Due sessioni consecutive: consenso richiesto nuovamente e file distinti.
- Eliminazione: richiesta di conferma e rimozione dall'archivio.
- Verificare orientamento landscape di Champions, notifiche negate, rotazione e schermate protette.

## v0.2
- Negare / concedere il permesso overlay; nessun avvio senza autorizzazione.
- Mostrare, trascinare e chiudere widget prima e durante la registrazione; chiudere non arresta la cattura.
- Avviare da widget, tile, app; annullare il consenso senza avviare il registratore.
- Stop da widget, tile e notifica; verificare stato e timer coerenti, file riproducibile.
- Verificare su Android 10, 13, 14 e 15+ dove disponibili; permessi notifiche e restrizioni OEM.
- Verificare con Champions in landscape, selezione singola app e cattura schermo intero; nessun aggiramento di protezioni.

## v0.3
- Eseguire i test JVM del parser; sono esempi sintetici, non trascrizioni Champions validate.
- Analizzare MP4 reale breve in italiano e inglese; confrontare con annotazione manuale.
- Misurare precisione/recall per MOVE, SWITCH_IN, SWITCH_OUT, FAINT e TURN; verificare ordine, duplicati e turni ignoti.
- Verificare annullamento, riapertura app, assenza video, MP4 corrotto, report vuoto, esportazione JSON.
- Controllare durata di elaborazione, memoria, interruzione Android e cancellazione video/report.

## v0.4–0.6
- Verificare seek video, modifica/aggiunta/eliminazione eventi e salvataggio; rianalisi sostituisce le correzioni.
- Eseguire npm test e build del bundle Champions; confrontare scenari espliciti con il damage calculator online (forme, SP, spread, condizioni, KO).
- Verificare report vuoto, eventi non confermati, KO per lato ignoto, switch separati, turni ignoti.
- Verificare scenari mancanti, incompatibili, corrotti, duplicati o con evento modificato; non dedurre causalità.
- Esportare report TXT e confrontare con dati correnti; cancellare match e verificare rimozione dei dati locali.
- Eseguire test JVM ReportEngineTest e test su smartphone. Nessun esito automatico, nessun coaching live.

## v0.6.1
- Verificare tema chiaro/scuro Android, testo e contrasto, rotazione e dimensioni carattere.
- Controllare status bar/cutout, navigazione gestuale e tastiera del Damage Calculator.
- Verificare tutte le azioni già disponibili, progress bar, eventi senza mossa, filtri e replay.
- Installare sopra v0.6 con stessa firma e verificare conservazione dei match.

## 0.7
- Eseguire RecognitionRulesTest, CoachEngineTest e regressioni esistenti. Verificare Dragon Energyl, mosse diverse, HP 155/307, HUD ambiguo, lato ignoto.
- Controllare turni assegnati solo agli eventi ignoti non confermati nell'intervallo, specie manuali e invalidazione scenari modificati.
- Verificare modulo danni, JSON avanzato e range contro Smogon; coach non produce indicazioni su eventi non confermati, ignoti o senza lato. Non attribuisce successo delle mosse.
- Verificare aggiornamento senza perdita registrazioni e nuova analisi su video esportato. Calibrare coordinate HUD e misurare precisione/recall.

## v0.9.1 — widget direct capture
- Abilitare widget, aprire Champions landscape, premere REC: solo consenso Android, nessun archivio VGC; confermare e verificare ritorno automatico al gioco e video dell'intero display. Testare anche portrait senza rotazione forzata dal widget.
- Annullare consenso: nessun MP4, nessuna registrazione. Ripetere due sessioni, nessun riuso token. Doppio tap rapido non deve creare due registrazioni.
- Verificare stop da widget, tile, app, notifica e sistema; stop durante avvio annulla il task. Nascondere il widget non arresta la registrazione. Testare la cattura singola app da app principale su Android 14+.
- Verificare primi fotogrammi, orientamento, codec, notifica visibile, eventuale selettore OEM e schermate protette. Nessuna cattura automatica al solo avvio del widget.

## 0.9.8 beta
- Confirm all 0.9.1 widget/recording flows unchanged and old APK data preserved.
- Benchmark reviewed real gold labels, compare crop cache metrics on same clip, verify visual estimates against manual readings across layouts.
- Verify no empty workspace can train; use independent same-patch tournaments and compare baseline metrics.
- Import genuine model and matching review pack, confirm own side, compare top-3 to Python, export TXT. Reject altered report, wrong match, duplicate/ambiguous event, missing model, invalid legal action, large files, recording active. Test model removal and old manual review.

## 1.0.0-rc1
- Export MP4 using archive menu, compare playback and byte size; cancel destination selection safely; rotate while picker is open.
- Cancel reanalysis with a reviewed register and verify original JSON unchanged; confirm replacement only after export.
- Invalid model import must preserve the previous model both immediately and after reopening; consistent hierarchy counts required. Edit register after batch review and verify stale export refused.
- Re-run all recorder acceptance tests with the exact candidate APK and record evidence in docs/release_acceptance.example.json copy. Stable release not yet approved.

## 1.0.0-rc2
- Registro e replay: filtro mosse, KO, switch, HP e indicatori TURN; combinare con turno specifico, ignoto, lato e verifica. Azzerare; verificare conteggi e stato vuoto. Ripetere su registro senza alcun turno riconosciuto. Modificare un evento filtrato e verificare che sia modificato l'evento originale, non la posizione nella lista filtrata. Verificare che JSON completo non cambi applicando filtri; navigazione e seek per turno, rotazione e ripristino filtri.

## 2.0 alpha8
- Import actual phone ZIP via USB and trusted LAN; duplicate import, interrupted upload, bad token/hash; no automatic delete. Back up DB independently, issue exact receipt after review. Changed report/damage or wrong video must reject. Remove only MP4; open retained report, export JSON/TXT, no replay/reanalysis. Retain video until decision annotations and vision needs satisfied.
- Test real personal annotation and holdout sessions; reject missing/unknown turns and repeated video revisions. Verify empirical model package, reject corrupted payload, preserve previous model. Neural model is PC-only. Device and performance acceptance pending.

## Alpha8 quality pilot
- Use uncorrected Android ZIPs. Inspect and annotate independent complete gold windows, compare OCR on same source hash. Preserve holdout match; report per-type counts, precision/recall/F1 and correct turn/side over all known gold, including misses. Do not equate diagnostic coverage or synthetic tests with actual precision. Keep videos until review and future calibration needs resolved.

## Alpha8.2
- Confirm default analysis saves no trace; opt in, verify IDs, timestamps, size limit, export and separate deletion. Reanalysis without opt-in removes previous trace after success. Failed reanalysis must not export mismatched trace. Normal ZIP unchanged. Review private OCR text before sharing.

- Phase calibration: use trace/report from same analysis, independently review selection/execution/other windows, choose markers on calibration match and freeze profile before testing another match. Report abstentions, confusion and per-phase metrics; verify turn boundaries separately. No inferred turn should enter training.

- Turn review: verify original video, use nonoverlapping chronological reviewed windows; confirm unknown unreviewed events only, preserve other labels and original report. Reject wrong source hash, conflicts and regressive turns. Derived JSON stays local until a separate reviewed import workflow exists.

## 2.0.0-beta technical gate
- Verify Android upgrade without data loss and paired diagnostics ZIP (same run, only two JSONs, no video; mismatched IDs reject). Verify all original recorder features on device.
- Run battle pipeline on reviewed and raw real reports. Check no future identity evidence, ambiguous aliases, missing transitions, HP net changes rather than damage, exact text candidates, speed ties/priority/Trick Room and abstention. Do not copy diagnostics to training rows. Review real annotation and independent held-out sessions, measure OCR/phase/turn precision separately. No stable acceptance until actual video and device checks, backup and recovery verified.

## 2.0.0-rc1
- Complete docs/release_2_acceptance.example.json for actual device and PC revision. Test manifest diagnostic pair, legacy beta pair, wrong run/hash, unexpected ZIP entries; archive audit, exact logical backup comparison, open a separate recovered copy; receipt and report-only behavior. Use disposable test copies for deletion/corruption. Keep pilot videos and independent backups. Do not equate synthetic tests or declared acceptance with accuracy, physical backup independence or production signing.

## 3.0.0-alpha1
- Verify update over RC1 with data preserved. Import genuine neural package, compare manual scores with Python, restart, reject corrupt package and wrong scope/duplicate choices, preserve empirical model and prior neural model. Do not use during capture. Check turn cycle proposals against independently reviewed video; no guessed numbering. Practice cases require verified context and legal choices; no actual online battle or outcome. Synthetic fixtures are not real model metrics.

## Alpha1.1 Analyst JSON
- Reanalyze a preserved video, confirm event_uid uniqueness, correct an event and assign an interval; UID stays unchanged, original snapshot retained, event review not promoted by interval. Legacy report stays exportable. Export Analyst JSON with unknown metadata, then verified metadata; test default trace exclusion, explicit inclusion, mismatched trace rejection and damage export. Validate on PC and compare extracted bytes to original. No video in export, no deletion receipt or training eligibility. Device collaudo pending.

- Verify competitive context editor with blank and filled fields, refuse missing evidence/invalid exact speed; deletion tombstone retained and excluded from active event count; duplicate UID rejected. Reanalysis replaces report/history; export beforehand.

- Analyst archive: import old and new JSON, repeat exact import, compare revision IDs, reject hash mismatch and duplicate UID, validate annotation against exact report, preserve source, audit and reopen backup. Verify Studio snapshot with/without annotation and optional trace, unknown slots, target references and field candidates against real examples. No automatic turn or training promotion; no video stored by host.

- Analyst training bridge: verify exact selected revisions, distinct declared games and series-level session grouping, authorization, complete roster/brought flags, actual legal choices and targets. Refuse missing evidence, forced/incomplete choices, wrong patch, duplicate revisions and missing split. Test packages on actual annotated held-out sessions; synthetic pipeline tests do not certify competitive accuracy.

- Portable Analyst transfer: export/import into a separate local DB, compare exact bytes and hashes, audit both, refuse corrupt annotation or conflicting stored source. Verify real reviewed JSON before deleting the original recording; no automatic deletion permission.
