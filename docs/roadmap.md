# Roadmap
- 0.1: base Android, acquisizione autorizzata, archivio locale e validazione dispositivo.
- 0.2: overlay opzionale, quick settings tile, stato condiviso e notifiche.
- 0.3: prima pipeline OCR e timeline con candidati turni, switch, KO, mosse e HP testuali; calibrazione su video reali, HP grafici ancora da fare.
- 0.4: replay video, navigazione per turno e revisione manuale; stato campo parziale.
- 0.5: integrazione sorgente Smogon Champions e scenari manuali; verifica motore ancora necessaria.
- 0.6: report post-match a regole, statistiche confermate, scenari condizionali, export TXT. Nessun coaching durante partite.
- Gate prima di 0.7: build APK, test Android reale, calibrazione OCR e confronto danni con calcolatore online.

- 0.6.2: regole OCR mirate e assegnazione turni assistita; rilevamento automatico confini turno ancora da calibrare.
- 0.6.3: HP numerici OCR e pairing spaziale sperimentale; barre pixel e riconoscimento specie automatico ancora aperti.
- 0.6.4: modulo scenario danni e specie manuali, non inferenza set.
- 0.7: coach a regole post-partita con evidenza, da validare; ML non ancora implementato.

- 0.7.3: team sheets manual verification/import.
- 0.7.4: strict decision validator and predecision rows.
- 0.7.5: empirical behavior cloning and tournament split.
- 0.7.6: descriptive HP state only; learned value pending.
- 0.7.7: independent conditional damage comparison; full simulation pending.
- 0.7.8: Android manual JSON model import.
- 0.8.0-alpha: integrated pipeline scaffold; no trained real model; gates: authorized annotated tournaments, held-out metrics, Android build and device validation.

- 0.8.1: annotatore locale, sincronizzazione video, import JSON, team sheet e validazione delle decisioni. Pilota LAIC subordinato a permessi e annotazione reale.

- 0.8.2: local FFmpeg/Tesseract OCR candidate extraction.
- 0.8.3: configurable text-region crops, no sprite classifier or bar pixel measurements yet.
- 0.8.4: reopen workspace and audit/export; real data still pending.
- 0.8.5–6: training remains available, exact dataset hash and held-out reproducibility checks; real training pending.
- 0.8.7: persistent Android model; manual predecision state still required.
- 0.9.0-beta: technical beta, not release acceptance; no real learned model yet.

- 0.9.1: widget direct display capture with mandatory fresh system consent; device verification pending.

- 0.9.2: OCR gold benchmark and crop cache; real calibration pending.
- 0.9.3: experimental PC color bar and template match, no trained visual classifier.
- 0.9.4–0.9.6: workspace revalidation, same-patch split, baseline evaluation; no real rows/training yet.
- 0.9.7: batch review of explicit verified predecision rows, bound to Android report; no live coaching.
- 0.9.8-beta: regression and bounded processing; performance/device tests pending. Recorder unchanged from user-confirmed 0.9.1.

- 0.9.9 / 1.0.0-rc1: release hardening, backup/export, consistency checks, reproducible artifact and acceptance checklist.
- 1.0.0 stable recorder: blocked until exact APK device tests and signing/approval. Competitive ML remains experimental until real data and evaluation.

- 1.0.0-rc2: filtri combinati in registro e replay su feedback del collaudo RC1; turn recognition remains open.

## 2.x Data Manager
- 2.0.0-alpha1: portable match bundle, verified SQLite archive, manual facts, observations export, backup.
- Next: verified PC receipt, delete only video while retaining report, storage dashboard, paired local transfer, validated personal predecision annotations and training. Keep recorder unchanged. No stable 1.0 tag yet.

- alpha2–3: verified local retention and one-shot browser LAN upload (plaintext trusted LAN only).
- alpha4–5: grouped candidate events and strict personal predecision annotations; no automatic turn identification.
- alpha6–7: same-patch session holdout, empirical and experimental PC-only MLP; no real training.
- alpha8: checksum-wrapped empirical model import; neural deployment and real-data evaluation pending.

- alpha8 quality pilot: read-only source-bound OCR diagnostics, independent gold windows and detailed error benchmark. Real recordings needed before parser calibration or beta acceptance.

- alpha8.1: targeted OCR regression rules for item selection 0/4 counter, exact Electro Bal alias and double send-out candidates on Android/PC. No real precision measurement; turns and ambiguous nicknames remain open. No user report or video committed.

- alpha8.2: opt-in bounded raw OCR text trace, separate export/deletion and run-bound frequent-line audit; no automatic turn inference.

- alpha8.3: extend narrow /4 selection-counter filter to observed EAssault Vest alias and ASCII numeric-only labels. Keep other low HP ratios and raw opt-in trace; no turn guessing.

- alpha8.3 quality: trace-bound manual phase windows, exact marker discovery and stable phase candidates with optional held-out frame metrics; PC-only, no numbered turn inference or real calibration yet.

- alpha8.3 quality: hash-bound manual turn review, optional unnumbered phase hints, separate derived report; legacy JSON supported, no automatic turn numbering or training promotion.

- alpha8.4–8.8: PC-only exact identity suggestions, partial reviewed active state, net HP changes, calibrated activation text candidates and conditional effective-speed comparisons.
- alpha8.9: integrated source-bound battle diagnostics and read-only personal dataset readiness.
- 2.0.0-beta (technical): Android version bump, visible report revision and paired JSON diagnostic export. Real phase/turn calibration, full device acceptance, legal decision validation and actual held-out training remain gates before RC/stable.

- 2.0.0-rc1: technical release candidate with diagnostic ZIP checksums, bounded PC pair validation, read-only archive/index audit and logical backup comparison, exact-APK declared acceptance. Device/recovery/real accuracy gates open; not stable.

## 3.x experimental competitive AI
- 2.1 development: unnumbered selection/execution cycle proposals from calibrated traces; no verified turn inference.
- 2.2 development: deterministic personal MLP training reproduction and checksum package; real model still requires reviewed decisions.
- 2.3 development: Android offline neural scoring with exact regulation/patch and manually supplied legal choices, separate from empirical model; no neural batch review yet.
- 3.0.0-alpha1: offline single-slot practice agent; no full doubles simulator, account login, Showdown integration, joint targets or reinforcement learning. RC1 remains unaccepted on device; no stable 2.0 or 3.0 tag.

## Analyst Studio direction (JSON-only host)
- 3.0.0-alpha1.1: strengthen Android reports with stable per-analysis event UIDs, original event snapshot on manual correction, explicit provenance and optional user-declared regulation/patch/result. Single JSON Analyst export preserves exact report/damage and opt-in trace bytes with SHA-256; bounded PC validator and legacy support. No video upload or JSON-only SQLite import yet. Keep old ZIP workflow intact; no automatic deletion.
- Next: JSON-only revision archive, local Docker host and event timeline (no video player), annotations, analysis and ML laboratory. AI analyst takes priority over autonomous player. Species images are presentation assets, not training identity labels.

- JSON hardening follow-up: optional evidence-backed user-declared competitive context and manual deletion tombstones, no automatic inference of held items, abilities or exact speed.

- JSON contract milestone: separate immutable JSON-only archive, structured team sheets/field snapshots/joint decision annotations with targets and evidence, read-only Studio snapshot, optional calibrated OCR condition and turn candidates. Existing ML validator still separate. Next: Docker API and browser timeline/review editor. Real calibration, training bridge and device acceptance remain open.

- JSON-only training bridge: exact selected export/annotation revisions, explicit game/session identity and complete predecision choices; reproducible empirical/MLP packages on same-patch holdouts. No real training executed, no value model or automatic competitive judgment.

- JSON contract closure: portable original export + structured annotation JSON, atomic idempotent import. Next planned work: local Docker API and editor-like browser timeline, not autonomous player. Android remains alpha1.1; no new APK changes.
