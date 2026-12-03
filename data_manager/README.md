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
