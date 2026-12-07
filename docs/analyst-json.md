# Analyst Studio JSON contract (technical preview)
No media, sprite assets or network. Source report schema 1/2 stays compatible. Analyst export schema 1 preserves exact documents. The PC stores an immutable import identified by export SHA-256; annotations are a distinct revision tied to report SHA-256 and selected import.

## Annotation contract
Generate using analyst_archive.py template. Do not copy illustrative values as real labels.
- teams.own / teams.opponent: up to six known members, each species (English identifier), optional nickname/form/item/ability/nature, moves (0–4 known), brought (true/false/null), optional stats (hp/atk/def/spa/spd/spe positive exact integers or null). Empty list means not annotated; do not infer missing opponents.
- states: state_id, timestamp_ms, turn (null or positive), phase (predecision/execution/postturn/other), sides.own/opponent each with active (two slots), conditions (object or null). Slots contain slot 1/2, occupancy occupied/empty/unknown, species/HP/current/max/status/boosts optional or null. Unknown/empty slots assert no attributes. Field object has weather, terrain, trick_room, gravity (null if unknown). Side conditions may include tailwind, screens, hazards (true/false/null). No exact durations or hazard stack counts yet.
- decisions: state_id, turn, timestamp_ms, actions (two slots). Each slot includes chosen and legal_actions (objects with kind move/switch/pass, name, target). Targets: own:1, own:2, opponent:1, opponent:2, self, all_opponents, all_adjacent, field, none, or null if unknown. Include forced and legal_actions_complete explicit booleans, evidence, optional evidence_event_uid pointing to reviewed execution. The validator checks structure and known team consistency, not game legality or targets from execution. One decision per turn in this preview; forced replacements and mid-turn choices may need a future schema.
- Each team member, state and decision includes source:user_declared, reviewed:true and evidence text. No automatic promotion. training_authorized defaults false, session_id and authorization_evidence required when true. This is not a training validator.
- Preserve unknowns. Do not infer hidden data or copy final state into predecision.

## Derived Studio snapshot
Read-only JSON for future GUI. Original timeline (including event_uid when available), deletion history, optional annotation revision, damage scenarios, quality/identity/field/HP diagnostics, optional field/turn/activation candidates. The original source documents are retained separately in the SQLite archive. Candidates never replace source or annotations.
A profile's exact OCR lines are user-calibrated. No real Champions field/phase profile has yet been validated. Explicit turn labels require two consecutive unambiguous samples and increasing labels; a missing label remains unknown. No inferred numbered turn assignment.

## Training selection
Separate `vgc_analyst_training_selection` manifest selects immutable export/annotation hashes and explicitly reviewed turns, scope, distinct declared game keys and sessions. `analyst_training.py` revalidates exact sources and projects complete voluntary choices onto the existing single-slot imitation model; structured targets are retained in rows but not model features. No fabricated video SHA or automatic labels. Three declared session groups are a minimum split condition, not proof of independent games or sufficient data. Outputs remain local and separate from the archive.

## Transfer contract
`vgc_analyst_transfer` schema 1 wraps the original JSON export and one exact annotation revision as UTF-8 documents with byte count and SHA-256. Import validates both before atomic insertion; preserves source hashes. This is the portable annotated dataset unit, not a preapproved training example. No media or image assets.
