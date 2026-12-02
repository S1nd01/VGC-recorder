"""Offline metadata validation, not a rights clearance or URL availability check."""
import json
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent

def validate(data):
    errors = []
    if data.get("schema_version") != 1:
        errors.append("unsupported schema")
    seen_events, seen_sources = set(), set()
    for event in data.get("tournaments", []):
        eid = event.get("id")
        if not eid or eid in seen_events:
            errors.append("missing or duplicate tournament ID")
        seen_events.add(eid)
        if event.get("game") != "Pokemon Champions":
            errors.append(f"{eid}: non-Champions game")
        if event.get("regulation") not in {"M-A", "M-B", "M-C", "M-D"}:
            errors.append(f"{eid}: unsupported regulation")
        try:
            if date.fromisoformat(event["start"]) > date.fromisoformat(event["end"]):
                errors.append(f"{eid}: invalid date interval")
        except (ValueError, KeyError, TypeError):
            errors.append(f"{eid}: invalid date")
        if not event.get("sources"):
            errors.append(f"{eid}: no sources")
        for src in event.get("sources", []):
            sid = src.get("id")
            if not sid or sid in seen_sources:
                errors.append("missing or duplicate source ID")
            seen_sources.add(sid)
            url = urlparse(src.get("url", ""))
            if url.scheme != "https" or not url.netloc:
                errors.append(f"{sid}: invalid URL")
            for key in ("training_permission", "media_download_permission"):
                status = src.get(key)
                if status not in {"unverified", "denied", "authorized"}:
                    errors.append(f"{sid}: missing {key}")
                if status == "authorized" and not src.get(key + "_evidence"):
                    errors.append(f"{sid}: authorization evidence missing")
    if not seen_events:
        errors.append("empty catalog")
    return errors

if __name__ == "__main__":
    data = json.loads((ROOT / "sources/tournaments.json").read_text(encoding="utf-8"))
    errors = validate(data)
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"Catalog OK: {len(data['tournaments'])} tournaments, {sum(len(e['sources']) for e in data['tournaments'])} sources; permissions not verified by this tool.")
