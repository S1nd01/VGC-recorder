# VGC Data Manager 2.0.0-alpha1
Local PC archive (Python standard library / SQLite). First stage, not a production release.
1. Android: analyze a saved video, correct events where possible, open Analizza / registro -> Esporta pacchetto PC (ZIP). Transfer ZIP manually via USB or a trusted local file transfer.
2. In VS Code from the repository root:
   python data_manager/archive.py import "C:\path\match.zip"
   python data_manager/archive.py stats
3. The importer streams and verifies every SHA-256 and length, checks report schema and match ID, stores raw report and damage JSON plus indexed events in data_manager/local/vgc.sqlite3. It does NOT store or extract the video. A ZIP can be reimported without duplicates; changed annotations create a new revision (same video hash). Counts are revisions, not independent games.
4. To add explicit facts, copy facts.example.json into data_manager/local, edit with verified values/evidence (never treat examples as real), then:
   python data_manager/archive.py facts BUNDLE_ID data_manager/local/facts.json
5. Export observations or back up:
   python data_manager/archive.py export data_manager/local/observations.jsonl
   python data_manager/archive.py backup data_manager/local/backup.sqlite3
Outputs must be new files. No data are committed to Git. Backup destination may contain sensitive match information.
6. Retention: ZIP contains full video, so delete neither the original nor the ZIP until actual review and a verified independent backup. This alpha does not issue deletion receipts or remove videos automatically. Existing Android delete still removes associated report/scenarios; do NOT use it merely to free video space before verification. Video-only deletion and report-only archive UI, trusted local transfer and retention policy are next steps.
7. ML: personal observations are NOT training rows. No label from a MOVE event alone; turn/side/HP/available actions and decision evidence remain required. Tournament pipeline remains separate. No inferred exact speed, item or ability; facts record evidence and provenance, and damage scenarios are conditional calculations, not observed outcomes. No FFmpeg extraction or training on PC is triggered by import.

## 2.0.0-alpha8 workflow
- Storage: after exporting/importing the exact bundle and reviewing the actual source, create an independent DB backup (copy to another physical disk recommended). Then issue an unsigned receipt:
    python data_manager/archive.py backup data_manager/local/backup-01.sqlite3
    python data_manager/retention.py BUNDLE_ID --backup data_manager/local/backup-01.sqlite3 --output data_manager/local/receipt.json --reviewed
  Only use --reviewed if review truly complete and video no longer needed. Copy receipt to phone; archive -> Rimuovi solo video (ricevuta PC). Confirm; exact local hashes must match. Retained JSON/scenarios remain accessible; replay and reanalysis unavailable. The receipt is not authenticated and cannot prove a backup still exists. Keep backups off-device. Delete temporary ZIP copies manually only when verified. Retain selected vision calibration videos on PC. No automatic deletion on PC or phone.
- LAN: run ipconfig to find PC private IPv4, then:
    python data_manager/lan_receive.py --bind PC_PRIVATE_IP --trusted-lan
  On phone browser open the displayed HTTP URL, select previously exported ZIP, enter token, submit. One successful import then server exits; no router port forwarding. HTTP is plaintext; use only a trusted private network or USB instead. No Android network permissions or automatic sync.
- Review candidates (not states): 
    python data_manager/personal_dataset.py candidates BUNDLE_ID data_manager/local/candidates.json
  Known turns grouped, unknown events separate. Preserve actual selection and pre-action evidence before deleting the video. Copy annotations.example.json to local and replace all placeholder fields with actual data; remove example_only only after completion. For each match select exact bundle, stable recording session (keep series together), own verified six-member roster with four moves, explicit item/ability and optional speed/speed_evidence. Decisions: turn, state_timestamp_ms, decision_timestamp_ms, reviewed/player_view_verified true, state_evidence/selection_evidence, own_active/opponent_active arrays each with {slot,species,hp_percent}, actions array each with {slot,selection_verified:true,forced:false,legal_actions,chosen,evidence_event_id}. Legal actions use move:name or switch:species. Validate:
    python data_manager/personal_dataset.py validate data_manager/local/annotations.json data_manager/local/personal-rows.jsonl
  Unknown turns, missing evidence, duplicate video revisions and unverified choices rejected. Item/ability/speed retained as annotations, not yet features of baseline or MLP. No automated legality simulation.
- Train on at least 3 independently grouped sessions of same regulation and exact patch (not individual random rows):
    python data_manager/train_personal.py --annotations data_manager/local/annotations.json --regulation m-c --patch PATCH --validation SESSION_B --test SESSION_C --output data_manager/local/run-01
  Replace placeholders; at least one other session for training. Session grouping uses personal-prefixed IDs in existing tournament split API; personal data are not tournament records. Outputs rows.jsonl, policy.json (empirical), neural.json (64 hashed features, 16 tanh units, masked action softmax, SGD cross entropy, Python only). No guarantee of expert performance; no actual training data bundled. MLP evaluated only within selected patch, no Android neural inference. 
- Distribute empirical model:
    python data_manager/model_package.py --model data_manager/local/run-01/policy.json --rows data_manager/local/run-01/rows.jsonl --output data_manager/local/model-package.json
  Copy JSON to phone; ML Coach -> Importa modello o pacchetto JSON. Verifies SHA-256 and hierarchy; keeps prior model on failure. Hash is not signature, metrics are reproduced on declared data, not independent proof of accuracy. Use trusted own PC. Neural JSON cannot be imported yet.

### Optional PC OCR and phase calibration (alpha8)
Install FFmpeg/ffprobe and Tesseract separately, with the appropriate language packs. Copy phase_profile.example.json into local, replace placeholders with exact lines observed in actual Champions selection and execution screens, calibrate regions and remove example_only. Run before deletion:
    python data_manager/personal_ocr.py "C:\path\match.zip" --profile data_manager/local/phase.json --output data_manager/local/pc-ocr.json --authorized
The original ZIP is verified; a temporary video is extracted under local, checked again and removed on normal completion. Only OCR candidates are output; stable exact phase markers produce separate phase_candidates, with turn:null. The database and original report are unchanged. Real FFmpeg/Tesseract/phase accuracy must be tested. Preserve annotations, source evidence and independent backups before issuing retention receipt; database backup alone does not include external annotation files. Do not delete videos needed for further review.

### Quality pilot (2.0 alpha8, PC-only)
Do not delete pilot videos. Transfer an uncorrected Android ZIP; the baseline is the raw automatic report, not a manually improved one. Choose a representative 60–120 second interval including selection, actions, switch/KO if present. Keep another match untouched for later independent verification.
    python data_manager/quality_audit.py inspect "C:\path\match.zip" --output data_manager/local/diagnostic-01.json
    python data_manager/quality_audit.py gold-template "C:\path\match.zip" --start-ms 0 --end-ms 60000 --output data_manager/local/gold-01.json
Use an end time within actual duration. Default scope MOVE FAINT SWITCH_IN SWITCH_OUT; add --types TURN MOVE FAINT SWITCH_IN SWITCH_OUT HP_OBSERVATION if exhaustively reviewing those types. Fill events from the video independently, not by accepting OCR results. Each event needs timestamp_ms (relative to full match), type, pokemon (displayed name, or null), move (or null), turn (positive or null), side (own/opponent or null), review_required:false, evidence; HP events need hp_percent and optionally paired hp_current/hp_max. Include every selected event in the window, including those absent in OCR; do not guess hidden information. Set gold_complete:true only after complete review. Keep source hash, match ID, scope and duration unchanged.
    python data_manager/quality_audit.py compare "C:\path\match.zip" --gold data_manager/local/gold-01.json --output data_manager/local/benchmark-01.json
Optional --candidate data_manager/local/pc-ocr.json compares PC OCR generated from the same exact bundle. Boundary events are counted only inside the chosen half-open window; prefer boundaries away from transitions. Reports precision, recall, F1, unmatched events and turn/side discrepancies; matching is exact normalized displayed name/move/HP with default 1500 ms tolerance. At least one reviewed gold event required. Diagnostic repeat flags are candidates only; no automatic deletion or training. All generated files stay local. Keep raw source and separately version gold, calibration and holdout results.

### Alpha8.1 targeted OCR corrections
Reject the observed Assault Vest/Assaut Vest 0/4–4/4 item selection counter as HP, normalize exact Electro Bal alias to Electro Ball before deduplication, separate two labels in English double send-out messages and mark explicit Go!/Vai! as candidate own side. Preserve raw evidence for retained events; do not infer species, opponent side for arbitrary trainer messages or turns. These narrow rules are based on observed OCR text, not independently annotated video. Keep original reports before reanalysis; reanalysis replaces the active report. Validate on independent recordings, especially nicknames containing 'and'. No full-match accuracy is claimed.

### Compare old and new Android OCR reports
Keep the original JSON, update Android, then reanalyze the same recording and export a second JSON before manual edits.
    python data_manager/compare_reports.py --before "C:\path\before.json" --after "C:\path\after.json" --output data_manager/local/comparison-01.json
Both files are read-only. The output contains counts, known/unknown turns, selection counter candidates, exact move alias candidates, combined send-outs and one-to-one temporal event differences. Same ID/duration is checked, but only video verification can establish source identity. This is a regression diagnostic, not accuracy; use independent gold labels for F1.

### Alpha8.2 — optional Android OCR diagnostics
Before analyzing/reanalyzing, enable "Salva diagnostica OCR". Saves time-indexed OCR text (including lines rejected by the parser), bounded to 2 MB with clipping/omission counters. Default off, no upload. Export separately with "Esporta diagnostica OCR"; normal ZIP does not include it. Verify privacy before sharing: OCR can contain notifications, names and unrelated text. Analysis ID binds trace to its run; reanalysis without opt-in removes previous diagnostic after success. Export previous reports/traces before reanalysis. Full match deletion removes diagnostics; video-only deletion retains them.
    python data_manager/trace_audit.py "C:\path\match.ocr.json" --report "C:\path\match.json" --output data_manager/local/trace-audit-01.json
Frequent lines/timestamps support phase calibration, not automatic turn inference or training. Real device testing pending.

### Alpha8.3 counter regression
Reject /4 HP candidates with the additional exact EAssault Vest alias or exclusively ASCII digit labels (e.g. 9). The rule is deliberately limited to denominator 4, including numeric nicknames in that case; other HP ratios remain candidates. Compare reports uses the same predicate. Raw opt-in OCR trace remains available for review. Do not infer a turn from the gap between messages. This is a targeted heuristic, not a measured improvement in OCR accuracy.

### Phase calibration from Android diagnostics (PC-only)
Requires a report and opt-in .ocr.json trace from the same analysis run. Review original video, keep private text local, do not delete pilot videos. First generate an empty label template:
    python data_manager/phase_calibration.py template "C:\path\match.ocr.json" --report "C:\path\match.json" --output data_manager/local/phase-labels.json
Add windows to the template, each with start_ms, end_ms (exclusive), phase ("selection", "execution" or "other"), reviewed:true and evidence describing independently reviewed video. Leave ambiguous transitions unlabelled. Include at least two eligible samples per phase. Do not label initial team selection or mandatory replacements as ordinary move selection. Discover sample-exclusive text:
    python data_manager/phase_calibration.py discover "C:\path\match.ocr.json" --report "C:\path\match.json" --labels data_manager/local/phase-labels.json --output data_manager/local/phase-markers.json
Choose stable interface labels manually from suggestions; never blindly copy names, move text or private data. Copy phase_profile.example.json into local, replace exact phase_markers and remove example_only after calibration; regions apply only to PC video OCR. Scan (ideally a separate match) with fixed profile:
    python data_manager/phase_calibration.py scan "C:\path\holdout.ocr.json" --report "C:\path\holdout.json" --profile data_manager/local/phase.json --output data_manager/local/phase-candidates.json
Optional --labels with independently reviewed windows for this same holdout trace evaluates frame-level precision/recall/F1. At least two consecutive unambiguous frames required by default; missing/clipped/ambiguous frames break a run. Outputs are candidates, never turns, no changes to original report or archive. Metrics on calibration source are not independent. Omitted trace frames cannot be evaluated; report truncation. No actual marker profile or real phase accuracy yet.

### Turn review from report (optional phase candidates)
Works even with legacy JSON without diagnostic trace. Generate a local review template:
    python data_manager/turn_review.py template "C:\path\match.json" --output data_manager/local/turn-review.json
Optional --phases data_manager/local/phase-candidates.json adds unnumbered selection hints from exact report SHA-256 and analysis ID. Review original video, then fill windows with start_ms, end_ms (exclusive), turn (positive integer), reviewed:true and evidence. Windows must be chronological, nonoverlapping, strictly increasing in turn number. Do not copy unverified hints into windows, leave uncertain gaps. Apply:
    python data_manager/turn_review.py apply "C:\path\match.json" --review data_manager/local/turn-review.json --output data_manager/local/reviewed-turns.json
Only previously unknown turns of unreviewed events in reviewed windows are assigned. Existing known turns cannot be overwritten; conflicts and regressions are refused. Reviewed events with unknown turns are left unchanged. Raw source and review hashes plus evidence retained. All output local, separate derivative; no phone/SQLite import, no automatic training eligibility. Event review, species/side and predecision validation still required. Preserve original video and JSON.

### 2.0.0-beta technical integration (alpha8.4–8.9)
PC engines: battle_identity (exact reviewed aliases and prior reviewed event identities; no fuzzy matching); battle_state (partial known active membership from reviewed entries/exits, invalidate uncertain transitions); battle_observations (HP net deltas within one known stint, no attribution to a move; exact item/ability text candidates from opt-in trace and calibrated vocabulary); speed_analysis (conditional non-strict effective speed ordering for reviewed same-turn moves with explicit equal effective priority, unchanged context, no order override and Trick Room state). All are offline diagnostics.
    python data_manager/battle_pipeline.py analyze "C:\path\match.json" --output data_manager/local/battle-analysis.json
    python data_manager/battle_pipeline.py template "C:\path\match.json" --output data_manager/local/battle-review.json
Optional --review references the exact report SHA. Fill aliases with {label,species,side,reviewed:true,evidence}; speed_pairs with {earlier_event_id,later_event_id,reviewed:true,evidence,effective_priority:[0,0],trick_room:false,order_override_absent:true,speed_context_unchanged:true}, only if those conditions have actually been verified. Example priorities/flags are NOT defaults for real matches. Optional --phases points to exact-report phase candidates; optional --trace and --lexicon together require matching run and manually calibrated activation vocabulary (see activation_lexicon.example.json). No candidate is promoted to a training label. Review actual events via Android replay, export revised full ZIP, import into SQLite with archive.py; retain source and review separately.
    python data_manager/dataset_readiness.py --output data_manager/local/readiness.json
Optional --annotations data_manager/local/annotations.json calls existing strict validator, shows validated rows and same-patch session counts. Minimum three independent sessions is only a split prerequisite. No actual model training or accuracy claim.
Android beta displays report parser revision and diagnostic presence. New "Esporta registro + diagnostica (ZIP)" exports exactly report.json and trace.ocr.json of the same analysis run, no video; extract locally before passing to the PC CLI. Not the full match bundle. Review private OCR before sharing. Beta is a technical milestone, not device or accuracy acceptance; no automatic turns, hidden set inference, exact speed stats or full simulator. No stable release tag.


### RC1 integrity tools
    python data_manager/diagnostic_bundle.py "C:\path\match.diagnostics.zip" --output data_manager/local/diagnostic-01
Verifies fixed ZIP names and bounds, run ID and timing; RC1 manifest includes SHA-256 and sizes. Legacy beta two-file pairs accepted with manifest_verified:false. No arbitrary extraction paths or source writes. Use the extracted report.json and trace.ocr.json for phase calibration; not a video bundle.
    python data_manager/archive_integrity.py --output data_manager/local/integrity-01.json
    python data_manager/archive_integrity.py --backup data_manager/local/backup-01.sqlite3 --output data_manager/local/backup-check-01.json
Read-only snapshot checks SQLite, foreign keys, report/manifest/damage hashes and normalized indexes. Backup comparison requires exact logical table contents, including facts. Does not verify video bytes, independent physical storage or truth of labels. Recreate an up-to-date backup if source changed, test recovery on a separate copy. No automatic restore or deletion.


### 3.0.0-alpha1 experimental AI
    python data_manager/turn_candidates.py "C:\path\match.diagnostics.zip" --profile data_manager/local/phase.json --output data_manager/local/turn-cycles.json
Requires calibrated profile. Cycles are candidate selections/executions, not numbered turns.
Train only from validated personal annotations using train_personal.py (same-patch, distinct sessions); current trainer records deterministic settings. Then:
    python data_manager/neural_package.py --model data_manager/local/run-01/neural.json --rows data_manager/local/run-01/rows.jsonl --output data_manager/local/neural-package.json
Replays training and validates hash, architecture, split and parameters (bounded 8 MB input, 50k rows). Earlier model files without settings need retraining. Recomputed metrics are imitation metrics, not win probability; checksum is unsigned. Android ML Coach: import neural package separately, provide verified pre-action context and two to ten legal single-slot choices, confirm, then "Confronta con rete neurale". No live use; empirical import/batch review unchanged.
    python data_manager/practice_agent.py --package data_manager/local/neural-package.json --cases data_manager/local/practice-cases.json --output data_manager/local/practice-results.json
Copy practice_cases.example.json and replace illustrative data with reviewed cases and evidence. Agent chooses among supplied legal single-slot actions; no actual simulator, targets, joint choices, network or Showdown login. No real model supplied. All user data and model outputs remain local.


### Analyst JSON-only export (alpha1.1)
Android "Esporta JSON Analyst (senza video)" exports a versioned vgc_analyst_export envelope with original UTF-8 JSON texts, byte counts and SHA-256 checksums. Includes report and existing damage scenarios (conditional, may refer to a previous event revision); optional OCR trace default off, only same analysis ID/duration/step. Metadata regulation/game_version/result is explicitly user-declared, null when unknown; re-enter as needed. No video, no automatic training labels, no authenticity signature. Existing JSON and ZIP exports remain.
    python data_manager/analyst_export.py "C:\path\match.analyst.json" --output data_manager/local/analyst-01
Validates and extracts exact JSON bytes locally; old standalone reports also accepted with missing fields reported, never invented. Newly OCR-generated event_uid is unique within analysis and preserved on edit/reordering; original_event keeps first pre-edit snapshot. Legacy edits get new UID if absent; reanalysis generates new UIDs, old pipeline event_id remains report-local index. This validator is not an SQLite importer, retention receipt, or permission to delete the source video. Keep video until relevant information is verified and independently backed up. Next phase builds a JSON-only archive, with no server video storage.

Manual event editor also accepts optional competitive_context: observed item/ability, exact verified effective speed (not deduced from action order), observed field state, mandatory evidence. Source is user_declared, not a simulator or ML label. Manually deleted events are retained in deleted_events as tombstones and excluded from active timeline/training. Validator checks context and duplicate UIDs across active/deleted events. Reanalysis still replaces report/history; export prior revision first. No complete revision history before this update; legacy unknowns remain unknown.


### JSON-only Analyst archive and Studio read model
The separate analyst.sqlite3 archive never needs an MP4. It does not replace or migrate the old video-hash archive. Import legacy reports or Analyst exports, preserve raw bytes and deduplicate exact export hashes; distinct revisions remain separate. Match ID grouping is declared, not independent proof of game identity.
    python data_manager/analyst_archive.py import "C:\path\match.analyst.json"
    python data_manager/analyst_archive.py stats
    python data_manager/analyst_archive.py template EXPORT_SHA --output data_manager/local/annotations-01.json
Fill the template with reviewed data only; see docs/analyst-json.md. Store immutable annotation revisions:
    python data_manager/analyst_archive.py annotate EXPORT_SHA data_manager/local/annotations-01.json
    python data_manager/studio_snapshot.py EXPORT_SHA --annotation ANNOTATION_SHA --output data_manager/local/studio-01.json
Omit --annotation when unavailable. The derived Studio JSON includes timeline, damage scenarios, structured manual teams/states/decisions and separate diagnostics. Optional --phase-profile, --field-profile and --activation-lexicon require included OCR trace; field rules need calibration (field_profile.example.json). Explicit two-frame Turn/Turno markers and selection/execution cycles are review candidates only. No forced turn numbering or field persistence. No model is trained from these files.
    python data_manager/analyst_archive.py audit
    python data_manager/analyst_archive.py backup data_manager/local/analyst-backup-01.sqlite3
Keep an independent copy of the validated backup. No automatic source video deletion, no receipt for the legacy retention mechanism, no Docker host yet. Existing personal_dataset training still uses the old archive; Analyst annotations are not promoted to ML rows.


### JSON-only Analyst training bridge
    python data_manager/analyst_training.py template --output data_manager/local/training-selection.json
Fill regulation/game_version, matches (each export_sha256, annotation_sha256, game_key, identity_evidence, scope_verified:true, scope_evidence, turns), validation_sessions and test_sessions. Use actual distinct games/session groups; no video hash. Selected annotations must authorize training, include complete own six-member roster and four brought members, verified predecision active HP/species, two voluntary complete decisions with reviewed execution UID and known targets. Unknown targets, forced/pass choices and conflicting revisions are refused. Only explicitly selected turns are exported. Source labels and exact structured choices preserved; model projects target variants to single-slot move/switch names, not joint policy.
    python data_manager/analyst_training.py prepare --selection data_manager/local/training-selection.json --output data_manager/local/analyst-ready-01
    python data_manager/analyst_training.py train --selection data_manager/local/training-selection.json --output data_manager/local/analyst-run-01
Requires three nonempty independent same-patch declared session groups. Generates rows, empirical and neural models, checked packages, readiness and exact selection. Train uses same deterministic MLP, recalculates package verification. No video, source mutation, automatic eligibility or value/win-probability model. Real labels, independence and rights still require human verification. Old personal archive path unchanged.


### Portable reviewed JSON
    python data_manager/analyst_transfer.py export EXPORT_SHA ANNOTATION_SHA --output data_manager/local/reviewed-match.json
    python data_manager/analyst_transfer.py --db data_manager/local/second-analyst.sqlite3 import data_manager/local/reviewed-match.json
Single JSON preserves original export and structured annotation bytes, checksums and exact revision bindings. Atomic import of both, idempotent on identical package, no video or automatic training approval. The older Android export remains the source; structured teams, states and decisions are added on PC. No need to rebuild APK for PC-only changes.
