#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# ///
"""Realign finding positions and texts with results/B*.jsonl after editing an already-ingested line.

uv run ./resync.py WORKDIR          report differences
uv run ./resync.py WORKDIR --fix    apply them (matched by batch, file_path, and title; verdicts never touched)
"""

import json
import sqlite3
import sys
from datetime import UTC, datetime
from pathlib import Path

for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")

work, fix = Path(sys.argv[1]), "--fix" in sys.argv
con = sqlite3.connect(work / "sweep.db", timeout=5)
con.execute("PRAGMA busy_timeout=5000")
left = 0
updated = 0
now = datetime.now(UTC).isoformat(timespec="seconds")

for src in sorted((work / "results").glob("B*.jsonl")):
    in_file: dict[tuple[str, str], dict[str, object]] = {}
    for lineno, raw in enumerate(src.read_text(encoding="utf-8", errors="replace").split("\n")[:-1], 1):
        if not raw.strip():
            continue
        try:
            rec = json.loads(raw)
            if not isinstance(rec, dict):
                raise TypeError("record is not a JSON object")
            if rec.get("type") != "file":
                continue
            base_path = rec["path"]
            findings = rec.get("findings", [])
            if not isinstance(base_path, str) or not isinstance(findings, list):
                raise TypeError("invalid path or findings")
        except (json.JSONDecodeError, KeyError, TypeError, AttributeError, ValueError) as exc:
            print(f"SKIP {src.name}:{lineno} invalid record: {exc}")
            left += 1
            continue
        for idx, f in enumerate(findings):
            try:
                if not isinstance(f, dict):
                    raise TypeError("finding is not a JSON object")
                file_path = f.get("file_path") or base_path
                title = f["title"]
                line_start = int(f["line_start"])
                line_end = int(f.get("line_end") or line_start)
                if not isinstance(file_path, str) or not isinstance(title, str):
                    raise TypeError("file_path/title must be strings")
                for field in ("description", "evidence", "remediation"):
                    val = f.get(field)
                    if val is not None and not isinstance(val, str):
                        raise TypeError(f"{field} must be a string or null")
                in_file[(file_path, title)] = {
                    **f,
                    "file_path": file_path,
                    "title": title,
                    "line_start": line_start,
                    "line_end": line_end,
                }
            except (KeyError, TypeError, AttributeError, ValueError, OverflowError) as exc:
                print(f"SKIP {src.name}:{lineno} finding[{idx}]: {exc}")
                left += 1

    for (file_path, title), f in in_file.items():
        want = (
            file_path,
            f["line_start"],
            f["line_end"],
            f.get("description"),
            f.get("evidence"),
            f.get("remediation"),
        )
        rows = con.execute(
            "SELECT id,file_path,line_start,line_end,description,evidence,remediation FROM findings "
            "WHERE batch=? AND file_path=? AND title=? "
            "AND NOT (verification='duplicate' AND verifier_verdict LIKE '%found again%')",
            (src.stem, file_path, title),
        ).fetchall()
        if want in [r[1:] for r in rows]:
            continue
        if len(rows) != 1:
            print("MANUAL", src.name, file_path, title)
            left += 1
            continue
        print("fixed" if fix else "differs", rows[0][0], file_path, rows[0][2:4], "->", want[1:3])
        if fix:
            try:
                con.execute(
                    "UPDATE findings SET line_start=?,line_end=?,description=?,evidence=?,remediation=?,updated_at=? "
                    "WHERE id=?",
                    (*want[1:], now, rows[0][0]),
                )
                updated += 1
            except (sqlite3.Error, OverflowError, UnicodeEncodeError) as exc:
                print(f"SKIP {rows[0][0]} update failed: {exc}")
                left += 1
        else:
            left += 1

    keys = set(in_file)
    for fid, file_path, title in con.execute("SELECT id,file_path,title FROM findings WHERE batch=?", (src.stem,)):
        if (file_path, title) not in keys:
            print("MANUAL", fid, "is no longer in", src.name)
            left += 1

if fix and updated:
    con.execute(
        "INSERT INTO events(ts,level,message) VALUES(?,?,?)",
        (now, "info", f"Resync updated {updated} finding(s)"),
    )
con.commit()
print("open differences:", left)
