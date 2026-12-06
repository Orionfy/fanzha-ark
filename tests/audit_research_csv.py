"""Audit aggregate CSV integrity without printing participant identifiers."""
import csv
import json
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from uuid import UUID

FIELDS = {"participant_id", "run_id", "module", "event_type", "date_utc", "dataset", "correct", "total", "score"}
MODULES = {"theater", "battle", "soup", "knowledge", "assessment"}


def random_uuid(value):
    try:
        return UUID(value).version == 4
    except (ValueError, TypeError, AttributeError):
        return False


def audit(path):
    counts, runs = Counter(), defaultdict(Counter)
    participants = set()
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if set(reader.fieldnames or []) != FIELDS:
            raise ValueError("unexpected CSV fields")
        for r in reader:
            counts["rows"] += 1
            try:
                assert set(r) == FIELDS and all(v is not None for v in r.values())
                assert random_uuid(r["participant_id"]) and random_uuid(r["run_id"])
                assert r["module"] in MODULES
                assert r["dataset"] in ("development", "formal")
                assert r["event_type"] in ("started", "completed", "aborted")
                date.fromisoformat(r["date_utc"])
                if r["event_type"] != "completed":
                    assert not any(r[k] for k in ("correct","total","score"))
                if r["module"] == "knowledge" and r["event_type"] == "completed":
                    assert 0 <= int(r["correct"]) <= int(r["total"]) and int(r["total"]) > 0
                else:
                    assert not r["correct"] and not r["total"]
                if r["score"]:
                    assert 0 <= float(r["score"]) <= 100
                if r["module"] == "assessment" and r["event_type"] == "completed":
                    assert r["score"]
            except (AssertionError, ValueError, TypeError):
                counts["invalid_rows"] += 1
                continue
            k = (r["dataset"],r["participant_id"],r["module"],r["run_id"])
            runs[k][r["event_type"]] += 1
            participants.add((r["dataset"],r["participant_id"]))
            counts[r["dataset"]+"_rows"] += 1
    counts["participant_keys"] = len(participants)
    counts["runs"] = len(runs)
    for events in runs.values():
        counts["duplicate_events"] += sum(max(0,n-1) for n in events.values())
        terminal = events["completed"] + events["aborted"]
        if not events["started"]:
            counts["missing_start"] += 1
        if terminal == 0:
            counts["missing_terminal"] += 1
        if terminal > 1:
            counts["multiple_terminals"] += 1
    for k in ("invalid_rows","duplicate_events","missing_start","missing_terminal","multiple_terminals","development_rows","formal_rows"):
        counts[k] += 0
    return dict(counts)


if __name__ == "__main__":
    result = audit(sys.argv[1])
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    # A missing terminal can be a legitimate interrupted or ongoing session.
    sys.exit(int(any(result[k] for k in ("invalid_rows","duplicate_events","missing_start","multiple_terminals"))))
