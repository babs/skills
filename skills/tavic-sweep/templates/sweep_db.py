#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["openpyxl>=3.1"]
# ///
"""State store for a static TAVIC sweep.

uv run ./sweep_db.py init [--max-lines N] [--tier1-cap N] [--cap N] [--allow-unmatched]
uv run ./sweep_db.py plan [--tier N]              list the batches of a tier
uv run ./sweep_db.py dispatch B001 [--model M] [--retry]
uv run ./sweep_db.py ingest [--follow]            load reviewer records from results/*.jsonl
uv run ./sweep_db.py finding ID key=value ...     update a finding (severity, cvss_vector, verification...)
uv run ./sweep_db.py log LEVEL MESSAGE            append an event
uv run ./sweep_db.py claims [ID ...]              read-only list of pending findings (or full claim JSON for IDs)
uv run ./sweep_db.py status | export | selftest
"""

import argparse
import io
import json
import math
import os
import re
import sqlite3
import subprocess
import sys
import time
from datetime import UTC, datetime
from fnmatch import fnmatch
from pathlib import Path
from typing import Any

BASE = Path(__file__).resolve().parent
DB = Path(os.environ.get("SWEEP_DB", BASE / "sweep.db"))
RESULTS = Path(os.environ.get("SWEEP_RESULTS", BASE / "results"))
XLSX = BASE / "sweep-report.xlsx"

# Adapt these constants to the target repository before running `init`.
PROJECT_NAME = "{{PROJECT_NAME}}"
REPO = BASE / "repo"
COMMIT = "{{COMMIT_SHA}}"
TAG = "{{PROJECT_TAG}}"
PREFIX = "SWP"

SEVERITIES = ("Critical", "High", "Medium", "Low", "Info")
VERDICTS = ("Confirmed", "Refuted", "To recheck")
VERIFICATIONS = ("unverified", "pending_verification", "confirmed", "refuted", "to_recheck", "duplicate")
FINDING_FIELDS = (
    "file_path", "line_start", "line_end", "title", "cwe", "severity", "cvss_vector", "reach", "verification",
    "scanner_model", "verifier_model", "verifier_verdict", "description", "evidence", "remediation", "confidence",
)  # fmt: skip

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs(
  id INTEGER PRIMARY KEY, repo_commit TEXT NOT NULL, tag TEXT NOT NULL, started_at TEXT NOT NULL,
  updated_at TEXT NOT NULL, total_files INTEGER NOT NULL, files_done INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL, current_file TEXT, current_tier INTEGER);
CREATE TABLE IF NOT EXISTS files(
  path TEXT PRIMARY KEY, zone TEXT NOT NULL, ext TEXT NOT NULL, lines INTEGER NOT NULL, blob_sha TEXT NOT NULL,
  tier INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'pending'
    CHECK(status IN ('pending','assigned','in_progress','done','error')),
  model_used TEXT, findings_count INTEGER NOT NULL DEFAULT 0, summary TEXT, started_at TEXT, finished_at TEXT,
  batch TEXT, seq INTEGER);
CREATE TABLE IF NOT EXISTS findings(
  id TEXT PRIMARY KEY, file_path TEXT NOT NULL, line_start INTEGER, line_end INTEGER,
  title TEXT NOT NULL, cwe TEXT, severity TEXT NOT NULL CHECK(severity IN ('Critical','High','Medium','Low','Info')),
  cvss_score REAL, cvss_vector TEXT, reach TEXT,
  verification TEXT NOT NULL DEFAULT 'unverified'
    CHECK(verification IN ('unverified','pending_verification','confirmed','refuted','to_recheck','duplicate')),
  scanner_model TEXT, verifier_model TEXT, verifier_verdict TEXT, description TEXT, evidence TEXT, remediation TEXT,
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL, confidence REAL, batch TEXT);
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, level TEXT NOT NULL, message TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ingest(source TEXT PRIMARY KEY, lines_read INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS files_status ON files(status, tier);
CREATE INDEX IF NOT EXISTS findings_file ON findings(file_path);
"""

# Adapt tier patterns to the target repository layout.
TIER1_PATTERNS = (
    "Dockerfile*",
    ".github/workflows/*.yml",
    ".github/workflows/*.yaml",
    "src/auth/*",
    "src/security/*",
    "src/api/*",
)
TIER2_PATTERNS = ("src/core/*", "src/server/*", "src/db/*")
TIER3_PATTERNS = ("src/*",)
TIER4_PATTERNS = ("web/src/*", "scripts/*")

TEST_RE = re.compile(
    r"(^|/)(tests?|__tests__|e2e)/|_test\.(go|py)$|_tests\.rs$|(^|/)tests\.rs$"
    r"|(^|/)test_[^/]+\.py$|\.test\.[tj]sx?$|\.spec\.[tj]sx?$|\.d\.ts$"
)
SKIP_RE = re.compile(
    r"^(docs/|\.claude/)|/strings/|(^|/)README\.md$|(^|/)LICENSE(\.txt)?$|(^|/)NOTICE(\.txt)?$"
    r"|\.(svg|png|jpe?g|ico|css|woff2?|webmanifest|lock)$"
)

RECORD_ERRORS = (
    ValueError,
    KeyError,
    TypeError,
    AttributeError,
    OverflowError,
    sqlite3.IntegrityError,
    sqlite3.ProgrammingError,
    sqlite3.InterfaceError,
    sqlite3.DataError,
)


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def connect(readonly: bool = False) -> sqlite3.Connection:
    base_uri = DB.resolve().as_uri()
    uri = f"{base_uri}?mode=ro" if readonly else base_uri
    con = sqlite3.connect(uri, uri=True, timeout=5)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA busy_timeout=5000")
    if not readonly:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA foreign_keys=ON")
    return con


def event(con: sqlite3.Connection, level: str, message: str) -> None:
    con.execute("INSERT INTO events(ts,level,message) VALUES(?,?,?)", (now(), level, message[:2000]))


def tier_of(path: str) -> int:
    for tier, patterns in (
        (1, TIER1_PATTERNS),
        (2, TIER2_PATTERNS),
        (3, TIER3_PATTERNS),
        (4, TIER4_PATTERNS),
    ):
        if any(fnmatch(path, p) for p in patterns):
            return tier
    return 0


def selected(path: str) -> bool:
    if TEST_RE.search(path) or SKIP_RE.search(path):
        return False
    return tier_of(path) > 0


def zone_of(path: str) -> str:
    parts = path.split("/")
    return "/".join(parts[:-1][:2]) or "(root)"


def cvss31(vector: str) -> float:
    """Base score from the vector, so a reviewer's arithmetic is never trusted."""
    m = dict(p.split(":") for p in vector.removeprefix("CVSS:3.1/").split("/"))
    changed = m["S"] == "C"
    pr = {"N": 0.85, "L": 0.68 if changed else 0.62, "H": 0.5 if changed else 0.27}[m["PR"]]
    av = {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.2}[m["AV"]]
    explo = 8.22 * av * {"L": 0.77, "H": 0.44}[m["AC"]] * pr * {"N": 0.85, "R": 0.62}[m["UI"]]
    cia = {"H": 0.56, "L": 0.22, "N": 0.0}
    iss = 1 - (1 - cia[m["C"]]) * (1 - cia[m["I"]]) * (1 - cia[m["A"]])
    impact = 7.52 * (iss - 0.029) - 3.25 * (iss - 0.02) ** 15 if changed else 6.42 * iss
    if impact <= 0:
        return 0.0
    raw = min((1.08 if changed else 1) * (impact + explo), 10)
    n = round(raw * 100000)
    return n / 100000 if n % 10000 == 0 else (math.floor(n / 10000) + 1) / 10


def rating(score: float) -> str:
    return next((s for s, low in zip(SEVERITIES, (9, 7, 4, 0.1), strict=False) if score >= low), "Info")


def refresh_run(con: sqlite3.Connection) -> None:
    cur = con.execute(
        "SELECT path,tier FROM files WHERE status='in_progress' ORDER BY started_at DESC, tier LIMIT 1"
    ).fetchone()
    done, total = con.execute("SELECT sum(status='done'), count(*) FROM files").fetchone()
    con.execute(
        "UPDATE runs SET updated_at=?, files_done=?, total_files=?, current_file=?, current_tier=?, status=?",
        (now(), done, total, cur and cur["path"], cur and cur["tier"], "done" if done == total else "running"),
    )


def start_next(con: sqlite3.Connection, batch: str) -> None:
    con.execute(
        "UPDATE files SET status='in_progress', started_at=? WHERE path=(SELECT path FROM files WHERE batch=? "
        "AND status='assigned' ORDER BY seq LIMIT 1) AND NOT EXISTS "
        "(SELECT 1 FROM files WHERE batch=? AND status='in_progress')",
        (now(), batch, batch),
    )


def repo_file_lines(path: str) -> int | None:
    """Return line count for a real regular file inside REPO, never following symlinks outside REPO."""
    p = Path(path)
    if p.is_absolute() or ".." in p.parts:
        return None
    repo_root = REPO.resolve()
    full = REPO / p
    if full.is_symlink() or not full.is_file():
        return None
    try:
        full.resolve().relative_to(repo_root)
    except ValueError:
        return None
    return len(full.read_bytes().splitlines())


def cmd_init(
    con: sqlite3.Connection,
    max_lines: int,
    tier1_cap: int = 12,
    cap: int = 20,
    allow_unmatched: bool = False,
) -> None:
    con.executescript(SCHEMA)
    head = subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"], capture_output=True, text=True, check=True)
    if head.stdout.strip() != COMMIT:
        sys.exit(f"repo is at {head.stdout.strip()}, expected {COMMIT}")
    dirty = subprocess.run(["git", "-C", REPO, "status", "--porcelain"], capture_output=True, text=True, check=True)
    if dirty.stdout.strip():
        sys.exit("repo has uncommitted or untracked changes; audit only a clean checkout")
    if con.execute("SELECT count(*) FROM files").fetchone()[0]:
        sys.exit("already initialised")
    listing = subprocess.run(["git", "-C", REPO, "ls-files", "-s", "-z"], capture_output=True, check=True)
    rows: list[tuple[int, str, str, str, int, str]] = []
    unmatched: list[str] = []
    for entry in listing.stdout.split(b"\0"):
        if not entry:
            continue
        meta_b, path_b = entry.split(b"\t", 1)
        mode, sha, _stage = meta_b.decode("ascii").split()
        if mode not in ("100644", "100755"):
            continue
        try:
            path = path_b.decode("utf-8")
        except UnicodeDecodeError:
            sys.exit(f"non-UTF-8 tracked path cannot be indexed cleanly: {path_b!r}")
        if TEST_RE.search(path) or SKIP_RE.search(path):
            continue
        tier = tier_of(path)
        if tier == 0:
            unmatched.append(path)
            continue
        lines = len((REPO / path).read_bytes().splitlines())
        ext = Path(path).suffix.lstrip(".") or Path(path).name.lower()
        rows.append((tier, zone_of(path), path, ext, lines, sha))
    if unmatched and not allow_unmatched:
        sample = "\n  ".join(unmatched[:25])
        more = f"\n  ... and {len(unmatched) - 25} more" if len(unmatched) > 25 else ""
        sys.exit(
            f"{len(unmatched)} non-skipped tracked file(s) matched no tier (update TIER*_PATTERNS/SKIP_RE or pass "
            f"--allow-unmatched):\n  {sample}{more}"
        )
    if not rows:
        sys.exit("no files matched any tier (update TIER*_PATTERNS / SKIP_RE)")
    rows.sort()
    batch, size, prev, count_in_batch = 0, 0, None, 0
    for seq, (tier, zone, path, ext, lines, sha) in enumerate(rows):
        limit = max_lines if tier == 1 else int(max_lines * 1.5)
        file_cap = tier1_cap if tier == 1 else cap
        if tier != prev or (size > 0 and (size + lines > limit or count_in_batch >= file_cap)):
            batch, size, count_in_batch = batch + 1, 0, 0
        size, prev, count_in_batch = size + lines, tier, count_in_batch + 1
        con.execute(
            "INSERT INTO files(path,zone,ext,lines,blob_sha,tier,batch,seq) VALUES(?,?,?,?,?,?,?,?)",
            (path, zone, ext, lines, sha, tier, f"B{batch:03d}", seq),
        )
    con.execute(
        "INSERT INTO runs(id,repo_commit,tag,started_at,updated_at,total_files,status) VALUES(1,?,?,?,?,?,'running')",
        (COMMIT, TAG, now(), now(), len(rows)),
    )
    if unmatched:
        event(con, "warn", f"Skipped {len(unmatched)} unmatched tracked file(s) via --allow-unmatched")
    event(con, "info", f"Sweep initialised: {len(rows)} files, {batch} batches, commit {COMMIT[:7]} ({TAG})")
    print(len(rows), "files,", batch, "batches")


def cmd_plan(con: sqlite3.Connection, tier: int | None) -> None:
    for r in con.execute(
        "SELECT batch, min(tier) t, count(*) n, sum(lines) l, sum(status='done') d, min(path) a, max(path) z "
        "FROM files WHERE ? IS NULL OR tier=? GROUP BY batch ORDER BY min(seq)",
        (tier, tier),
    ):
        print(f"{r['batch']} T{r['t']} {r['n']:>3} files {r['l']:>5} lines done={r['d']:<3} {r['a']} .. {r['z']}")


def cmd_dispatch(con: sqlite3.Connection, batch: str, model: str, retry: bool = False) -> None:
    statuses = "('pending','error','assigned','in_progress')" if retry else "('pending','error')"
    n = con.execute(
        f"UPDATE files SET status='assigned', model_used=? WHERE batch=? AND status IN {statuses}",
        (model, batch),
    ).rowcount
    if not n:
        sys.exit(f"nothing to dispatch in {batch} (use --retry to resume an interrupted batch)")
    start_next(con, batch)
    event(con, "info", f"{batch}: {n} files handed to {model}" + (" (retry)" if retry else ""))
    for r in con.execute("SELECT path, lines FROM files WHERE batch=? AND status!='done' ORDER BY seq", (batch,)):
        print(f"{r['lines']:>6} {r['path']}")


def put_finding(con: sqlite3.Connection, f: dict[str, Any], batch: str, model: str | None) -> str:
    if f["severity"] not in SEVERITIES:
        raise ValueError(f"bad severity {f['severity']!r}")
    if f.get("cvss_vector"):
        f = {**f, "severity": rating(cvss31(f["cvss_vector"]))}
    row = con.execute("SELECT lines FROM files WHERE path=?", (f["file_path"],)).fetchone()
    if row is not None:
        max_line = max(row["lines"], 1)
    else:
        ext_lines = repo_file_lines(f["file_path"])
        if ext_lines is None:
            raise ValueError(f"unknown file {f['file_path']!r}")
        max_line = max(ext_lines, 1)
    start = int(f["line_start"])
    end = int(f.get("line_end") or start)
    if not 1 <= start <= end <= max_line:
        raise ValueError(f"lines {start}-{end} outside {f['file_path']} ({max_line} lines)")
    dup = con.execute(
        "SELECT id FROM findings WHERE file_path=? AND line_start=? AND title=?", (f["file_path"], start, f["title"])
    ).fetchone()
    if dup:
        return str(dup["id"])
    n = con.execute(
        f"SELECT coalesce(max(cast(substr(id,{len(PREFIX) + 2}) AS INTEGER)),0)+1 FROM findings"
    ).fetchone()[0]
    fid, vector = f"{PREFIX}-{n:03d}", f.get("cvss_vector") or None
    doubt = f["severity"] in ("Critical", "High", "Medium") or f.get("doubt", True)
    con.execute(
        "INSERT INTO findings(id,file_path,line_start,line_end,title,cwe,severity,cvss_score,cvss_vector,reach,"
        "verification,scanner_model,description,evidence,remediation,created_at,updated_at,confidence,batch) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            fid, f["file_path"], start, end, f["title"], f.get("cwe"), f["severity"], vector and cvss31(vector),
            vector, f.get("reach"), "pending_verification" if doubt else "unverified", model, f.get("description"),
            f.get("evidence"), f.get("remediation"), now(), now(), f.get("confidence"), batch,
        ),
    )  # fmt: skip
    if row is not None:
        con.execute(
            "UPDATE files SET findings_count=(SELECT count(*) FROM findings WHERE file_path=files.path) WHERE path=?",
            (f["file_path"],),
        )
    event(con, "finding", f"{fid} [{f['severity']}] {f['title']} ({f['file_path']}:{start})")
    return fid


def update_finding(con: sqlite3.Connection, fid: str, values: dict[str, Any]) -> None:
    bad = set(values) - set(FINDING_FIELDS)
    if bad:
        raise ValueError(f"unknown fields {sorted(bad)}")
    if values.get("verification", "unverified") not in VERIFICATIONS:
        raise ValueError(f"bad verification {values['verification']!r}")
    if values.get("severity", "Info") not in SEVERITIES:
        raise ValueError(f"bad severity {values['severity']!r}")
    if "cvss_vector" in values:
        if values["cvss_vector"]:
            score = cvss31(values["cvss_vector"])
            computed = rating(score)
            if "severity" in values and SEVERITIES.index(values["severity"]) < SEVERITIES.index(computed):
                raise ValueError(f"severity {values['severity']} exceeds CVSS {score} ({computed})")
            values = {"severity": computed, **values, "cvss_score": score}
        else:
            values = {**values, "cvss_vector": None, "cvss_score": None}
    elif "severity" in values:
        cur = con.execute("SELECT cvss_score FROM findings WHERE id=?", (fid,)).fetchone()
        if cur and cur["cvss_score"] is not None:
            computed = rating(cur["cvss_score"])
            if SEVERITIES.index(values["severity"]) < SEVERITIES.index(computed):
                raise ValueError(
                    f"severity {values['severity']} exceeds stored CVSS {cur['cvss_score']} ({computed}); "
                    "pass cvss_vector= to clear or update it"
                )
    sets = ", ".join(f"{k}=?" for k in values)
    if not con.execute(
        f"UPDATE findings SET {sets}, updated_at=? WHERE id=?",
        (*values.values(), now(), fid),
    ).rowcount:
        raise ValueError(f"unknown finding {fid}")


def refuting_batches(verdict_text: str | None) -> set[str]:
    if not verdict_text:
        return set()
    return set(re.findall(r"(?:^| \| )\[(V[^/\]]+)/(?:[^\[\]]|\[[^\]]*\])+\] Refuted:", verdict_text))


def apply_record(con: sqlite3.Connection, rec: dict[str, Any], batch: str) -> None:
    kind = rec["type"]
    if kind == "file":
        if not batch.startswith("B"):
            raise ValueError(f"file record only allowed in B*.jsonl, not {batch}")
        row = con.execute("SELECT lines, batch, model_used FROM files WHERE path=?", (rec["path"],)).fetchone()
        if row is None or row["batch"] != batch.removesuffix("b"):
            raise ValueError(f"{rec['path']} is not in {batch}")
        read = int(rec.get("lines_read", 0))
        if row["lines"] > 0 and read <= 0:
            raise ValueError(f"{rec['path']}: lines_read must be > 0 for non-empty file ({row['lines']} lines)")
        failed_findings = 0
        for idx, f in enumerate(rec.get("findings", [])):
            con.execute("SAVEPOINT f_item")
            try:
                put_finding(con, {"file_path": rec["path"], **f}, batch, row["model_used"])
                con.execute("RELEASE SAVEPOINT f_item")
            except RECORD_ERRORS as exc:
                con.execute("ROLLBACK TO SAVEPOINT f_item")
                con.execute("RELEASE SAVEPOINT f_item")
                failed_findings += 1
                event(con, "error", f"{batch}:{rec['path']} finding[{idx}] rejected: {type(exc).__name__}: {exc}")
        if failed_findings:
            con.execute(
                "UPDATE files SET status='error', summary=?, started_at=coalesce(started_at,?) WHERE path=?",
                (rec["summary"], now(), rec["path"]),
            )
        else:
            con.execute(
                "UPDATE files SET status='done', summary=?, started_at=coalesce(started_at,?), finished_at=? "
                "WHERE path=?",
                (rec["summary"], now(), now(), rec["path"]),
            )
        if read < row["lines"]:
            event(con, "warn", f"{rec['path']}: reviewer read {read} of {row['lines']} lines")
        start_next(con, batch)
    elif kind == "verdict":
        if not batch.startswith("V"):
            raise ValueError(f"verdict record only allowed in V*.jsonl, not {batch}")
        if rec["verdict"] not in VERDICTS:
            raise ValueError(f"bad verdict {rec['verdict']!r}")
        before = con.execute(
            "SELECT severity, cvss_score, verification, verifier_model, verifier_verdict FROM findings WHERE id=?",
            (rec["id"],),
        ).fetchone()
        if before is None:
            raise ValueError(f"unknown finding {rec['id']}")
        new_ver = rec["verdict"].lower().replace(" ", "_")
        entry = f"[{batch}/{rec['model']}] {rec['verdict']}: {rec['rationale']}"
        prior_ver = before["verification"]
        if before["verifier_verdict"]:
            combined_verdict = f"{before['verifier_verdict']} | {entry}"
            models = [m.strip() for m in (before["verifier_model"] or "").split(",") if m.strip()]
            if rec["model"] not in models:
                models.append(rec["model"])
            combined_model = ", ".join(models)
            if prior_ver in ("confirmed", "refuted") and new_ver in ("confirmed", "refuted") and prior_ver != new_ver:
                new_ver = "to_recheck"
        else:
            combined_verdict = entry
            combined_model = rec["model"]
        values: dict[str, Any] = {
            "verifier_verdict": combined_verdict,
            "verification": new_ver,
            "verifier_model": combined_model,
        }
        if rec["verdict"] != "Refuted":
            values |= {k: rec[k] for k in ("severity", "cvss_vector", "reach") if rec.get(k)}
            if (
                rec.get("severity")
                and not rec.get("cvss_vector")
                and rec["severity"] in SEVERITIES
                and SEVERITIES.index(rec["severity"]) > SEVERITIES.index(before["severity"])
            ):
                values["cvss_vector"] = None
        update_finding(con, rec["id"], values)
        final_sev = con.execute("SELECT severity FROM findings WHERE id=?", (rec["id"],)).fetchone()[0]
        moved = f", severity {before['severity']} -> {final_sev}" if final_sev != before["severity"] else ""
        disagree = " (disagreement -> to_recheck)" if new_ver == "to_recheck" and rec["verdict"] != "To recheck" else ""
        event(con, "verdict", f"{rec['id']}: {rec['verdict']} by {rec['model']}{moved}{disagree}")
    else:
        raise ValueError(f"unknown record type {kind!r}")


def cmd_ingest(con: sqlite3.Connection) -> int:
    """Load complete new lines only. A bad record is logged and skipped, never retried silently."""
    count = 0
    for src in sorted(RESULTS.glob("*.jsonl")):
        seen = con.execute("SELECT lines_read FROM ingest WHERE source=?", (src.name,)).fetchone()
        offset = seen[0] if seen else 0
        lines = src.read_text(encoding="utf-8", errors="replace").split("\n")[:-1]
        for i, line in enumerate(lines[offset:], offset + 1):
            con.execute("BEGIN IMMEDIATE")
            try:
                if line.strip():
                    apply_record(con, json.loads(line), src.stem)
                    count += 1
            except RECORD_ERRORS as exc:
                con.rollback()
                con.execute("BEGIN IMMEDIATE")
                event(con, "error", f"{src.name}:{i} rejected: {type(exc).__name__}: {exc}")
            con.execute(
                "INSERT INTO ingest VALUES(?,?) ON CONFLICT DO UPDATE SET lines_read=excluded.lines_read",
                (src.name, i),
            )
            con.commit()
    if count:
        refresh_run(con)
        con.commit()
    return count


METHOD = [
    ("Scope", f"{PROJECT_NAME} {TAG}, commit {COMMIT}. Describe included and excluded paths here."),
    (
        "Mode",
        (
            "Static, read-only source review. The repository is not modified, built, started, or probed, and no "
            "exploit code is written."
        ),
    ),
    (
        "Threat model",
        "threat-model.md, schema from anthropics/defending-code-reference-harness (.claude/skills/threat-model).",
    ),
    (
        "Scan",
        (
            "vuln-scan skill brief adapted to target stack, extended to data corruption and resilience. Line-by-line "
            "review by an Opus 5.6+ class model (e.g. claude-opus-5-6, high effort) in isolated batches."
        ),
    ),
    (
        "Verification",
        (
            "TAVIC (Threat-led Adversarial Verification In Code): every Critical, High, Medium, or doubtful "
            "candidate goes to a fresh, adversarial verifier of Fable 5.2+ class (preferred) or Opus 5.6+ class "
            "(fallback) that starts from source code and tries to refute the claim (triage skill phases 3a and 4a), "
            "with zero shared history with scanners. Any Refuted Critical or High gets a second independent verifier."
        ),
    ),
    (
        "CVSS",
        (
            "CVSS 3.1 base. Computed from the vector by sweep_db.py; a verifier may lower severity with "
            "justification, never inflate above the vector score."
        ),
    ),
    (
        "Statuses",
        (
            "unverified: scanner is certain and severity is Low or Info. pending_verification: waiting for independent "
            "verification. confirmed / refuted / to_recheck: verifier verdict. duplicate: same root cause as another "
            "finding."
        ),
    ),
    (
        "Limits",
        (
            "A static verdict is not a runtime reproduction. Accepted behaviour listed in docs/ and SECURITY.md is "
            "out of scope unless a new bypass exists."
        ),
    ),
]


def build_xlsx() -> bytes:
    from openpyxl import Workbook
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
    from openpyxl.styles import Alignment, Font

    con = connect(readonly=True)
    wb = Workbook()
    bold, wrap = Font(bold=True), Alignment(wrap_text=True, vertical="top")

    def sheet(title: str, head: list[str], rows: list[tuple[Any, ...]], widths: list[int]) -> None:
        ws = wb.create_sheet(title)
        for r, row in enumerate([tuple(head), *rows], 1):
            for c, value in enumerate(row, 1):
                cell = ws.cell(r, c)
                if isinstance(value, str):
                    cell.value, cell.data_type = ILLEGAL_CHARACTERS_RE.sub("", value)[:32000], "s"
                else:
                    cell.value = value
                cell.alignment = wrap
                if r == 1:
                    cell.font = bold
        for i, w in enumerate(widths):
            ws.column_dimensions[chr(65 + i)].width = w
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions

    wb.remove(wb.worksheets[0])
    run = con.execute("SELECT * FROM runs").fetchone()
    rows: list[tuple[Any, ...]] = [(k, run[k]) for k in run.keys()] if run else []  # noqa: SIM118
    rows += [
        (f"Tier {t} files done", f"{d} / {n}")
        for t, d, n in con.execute("SELECT tier, sum(status='done'), count(*) FROM files GROUP BY tier")
    ]
    for sev in SEVERITIES:
        rows += [
            (f"{sev} / {v}", n)
            for v, n in con.execute("SELECT verification, count(*) FROM findings WHERE severity=? GROUP BY 1", (sev,))
        ]
    rows.append(("Exported at", now()))
    sheet("Summary", ["Key", "Value"], rows, [34, 60])
    for title, sql, widths in (
        (
            "Files",
            (
                "SELECT path,zone,tier,ext,lines,blob_sha,status,model_used,findings_count,summary,started_at,"
                "finished_at,batch FROM files ORDER BY seq"
            ),
            [56, 28, 6, 6, 8, 14, 12, 18, 10, 80, 22, 22, 8],
        ),
        (
            "Findings",
            (
                "SELECT id,severity,cvss_score,cvss_vector,reach,verification,title,file_path,line_start,"
                "line_end,cwe,description,evidence,remediation,verifier_verdict,scanner_model,verifier_model,confidence,"
                "created_at,updated_at FROM findings ORDER BY instr('CriticalHighMediumLowInfo',severity), "
                "cvss_score DESC, id"
            ),
            [10, 10, 8, 40, 18, 20, 52, 44, 8, 8, 10, 80, 60, 60, 80, 18, 18, 10, 22, 22],
        ),
    ):
        cur = con.execute(sql)
        sheet(title, [d[0] for d in cur.description], [tuple(r) for r in cur], widths)
    sheet("Method", ["Topic", "Detail"], list(METHOD), [20, 140])
    con.close()
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def backlog(con: sqlite3.Connection) -> int:
    seen = dict(con.execute("SELECT source, lines_read FROM ingest").fetchall())
    return sum(p.read_bytes().count(b"\n") - seen.get(p.name, 0) for p in RESULTS.glob("*.jsonl"))


def cmd_claims(con: sqlite3.Connection, ids: list[str]) -> None:
    if not ids:
        for r in con.execute(
            "SELECT id, severity, file_path, line_start, title FROM findings "
            "WHERE verification='pending_verification' ORDER BY id"
        ):
            print(f"{r['id']} [{r['severity']}] {r['file_path']}:{r['line_start']} {r['title']}")
        return
    placeholders = ",".join("?" for _ in ids)
    cols = (
        "id,file_path,line_start,line_end,title,cwe,severity,cvss_score,cvss_vector,reach,"
        "description,evidence,remediation,confidence"
    )
    for r in con.execute(f"SELECT {cols} FROM findings WHERE id IN ({placeholders}) ORDER BY id", ids):
        print(json.dumps(dict(r)))


def cmd_status(con: sqlite3.Connection) -> None:
    print("records waiting:", backlog(con))
    for r in con.execute("SELECT tier, sum(status='done'), count(*) FROM files GROUP BY tier"):
        print(f"tier {r[0]}: {r[1]}/{r[2]}")
    for r in con.execute("SELECT severity, verification, count(*) FROM findings GROUP BY 1,2"):
        print(*r)
    for r in con.execute(
        "SELECT batch, sum(status='done'), count(*) FROM files WHERE batch IN "
        "(SELECT batch FROM files WHERE status IN ('assigned','in_progress')) GROUP BY batch"
    ):
        print(f"open {r[0]}: {r[1]}/{r[2]}")
    for r in con.execute(
        "SELECT id, severity, title, verifier_verdict FROM findings "
        "WHERE verification='refuted' AND severity IN ('Critical','High') ORDER BY id"
    ):
        if len(refuting_batches(r["verifier_verdict"])) < 2:
            print(f"needs 2nd verifier: {r['id']} [{r['severity']}] {r['title']}")
    for r in con.execute("SELECT ts, message FROM events WHERE level IN ('error','warn') ORDER BY id DESC LIMIT 10"):
        print("!", *r)


def selftest() -> None:
    assert cvss31("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H") == 9.8
    assert cvss31("CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N") == 6.1
    assert [rating(x) for x in (9.8, 7.0, 6.9, 0.1, 0.0)] == ["Critical", "High", "Medium", "Low", "Info"]
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    con.execute(
        "INSERT INTO files(path,zone,ext,lines,blob_sha,tier,batch,seq,status) "
        "VALUES('a.py','(root)','py',20,'x',1,'B001',0,'in_progress')"
    )
    fid = f"{PREFIX}-001"
    f = {"line_start": 2, "title": "t", "severity": "High", "cvss_vector": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"}
    apply_record(con, {"type": "file", "path": "a.py", "lines_read": 20, "summary": "s", "findings": [f]}, "B001")
    assert [tuple(r) for r in con.execute("SELECT id,verification,cvss_score FROM findings")] == [
        (fid, "pending_verification", 9.8)
    ]
    # Scanner batch cannot emit a verdict.
    try:
        apply_record(con, {"type": "verdict", "id": fid, "verdict": "Confirmed", "rationale": "r", "model": "m"}, "B001")
        raise AssertionError("scanner verdict should fail")
    except ValueError:
        pass
    # Verifier cannot inflate severity above CVSS vector.
    try:
        apply_record(
            con,
            {
                "type": "verdict",
                "id": fid,
                "verdict": "Confirmed",
                "severity": "Critical",
                "cvss_vector": "CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:L/I:N/A:N",
                "rationale": "r",
                "model": "claude-fable-5-2",
            },
            "V001",
        )
        raise AssertionError("inflated severity should fail")
    except ValueError:
        pass
    # Refuted ignores severity override; single Refuted (even with " | " in rationale or repeated same batch) still needs 2nd verifier.
    apply_record(
        con,
        {
            "type": "verdict",
            "id": fid,
            "verdict": "Refuted",
            "severity": "Medium",
            "rationale": "guarded by open(O_CREAT | O_EXCL)",
            "model": "m1",
        },
        "V001",
    )
    row = con.execute("SELECT verification,severity,cvss_score,verifier_verdict FROM findings").fetchone()
    assert row[0] == "refuted" and row[1] == "Critical" and row[2] == 9.8, tuple(row)
    assert len(refuting_batches(row[3])) == 1
    apply_record(
        con,
        {"type": "verdict", "id": fid, "verdict": "Refuted", "rationale": "dup vote", "model": "m1"},
        "V001",
    )
    assert len(refuting_batches(con.execute("SELECT verifier_verdict FROM findings").fetchone()[0])) == 1
    # 2nd verifier disagreement moves to to_recheck and preserves both models/rationales.
    apply_record(
        con,
        {"type": "verdict", "id": fid, "verdict": "Confirmed", "rationale": "r2", "model": "m2"},
        "V002",
    )
    row2 = con.execute("SELECT verification,verifier_model,verifier_verdict FROM findings").fetchone()
    assert row2[0] == "to_recheck" and row2[1] == "m1, m2" and " | " in row2[2], tuple(row2)
    # Downgrading severity without a new vector clears stale CVSS; inflating without a new vector fails.
    fid2 = f"{PREFIX}-002"
    f2 = {"line_start": 4, "title": "t2", "severity": "Medium", "cvss_vector": "CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:L/I:N/A:N"}
    apply_record(con, {"type": "file", "path": "a.py", "lines_read": 20, "summary": "s", "findings": [f2]}, "B001")
    try:
        apply_record(
            con,
            {"type": "verdict", "id": fid2, "verdict": "Confirmed", "severity": "Critical", "rationale": "up", "model": "m1"},
            "V001",
        )
        raise AssertionError("verdict inflation without vector should fail")
    except ValueError:
        pass
    apply_record(
        con,
        {"type": "verdict", "id": fid2, "verdict": "Confirmed", "severity": "Low", "rationale": "down", "model": "m1"},
        "V001",
    )
    assert tuple(con.execute("SELECT verification,severity,cvss_score FROM findings WHERE id=?", (fid2,)).fetchone()) == (
        "confirmed",
        "Low",
        None,
    )
    # Two distinct verifier batches using bracketed model IDs (e.g. [1m]) both count as Refuted.
    assert refuting_batches(
        "[V001/claude-opus-5-6[1m]] Refuted: a | [V002/claude-fable-5-2[1m]] Refuted: b"
    ) == {"V001", "V002"}
    print("selftest ok")


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    init_p = s.add_parser("init")
    init_p.add_argument("--max-lines", type=int, default=3000)
    init_p.add_argument("--tier1-cap", type=int, default=12)
    init_p.add_argument("--cap", type=int, default=20)
    init_p.add_argument("--allow-unmatched", action="store_true")
    s.add_parser("plan").add_argument("--tier", type=int)
    d = s.add_parser("dispatch")
    d.add_argument("batch")
    d.add_argument("--model", default="claude-opus-5-6", help="Scanner model ID (Opus 5.6+ class)")
    d.add_argument("--retry", action="store_true", help="Re-dispatch interrupted assigned/in_progress files")
    s.add_parser("ingest").add_argument("--follow", action="store_true")
    f = s.add_parser("finding")
    f.add_argument("id")
    f.add_argument("values", nargs="+")
    lg = s.add_parser("log")
    lg.add_argument("level")
    lg.add_argument("message")
    cl = s.add_parser("claims")
    cl.add_argument("ids", nargs="*")
    for name in ("status", "export", "selftest"):
        s.add_parser(name)
    a = p.parse_args()
    if a.cmd == "selftest":
        return selftest()
    if a.cmd == "claims":
        con = connect(readonly=True)
        try:
            return cmd_claims(con, a.ids)
        finally:
            con.close()
    RESULTS.mkdir(exist_ok=True)
    con = connect()
    if a.cmd == "ingest":
        while True:
            try:
                n = cmd_ingest(con)
            except sqlite3.OperationalError as exc:
                con.rollback()
                print(json.dumps({"event": "ingest_retry", "detail": str(exc)}), flush=True)
                if not a.follow:
                    raise
                n = 0
            if n:
                print(json.dumps({"event": "records_ingested", "count": n}), flush=True)
            if not a.follow:
                return None
            time.sleep(2)
    if a.cmd == "status":
        return cmd_status(con)
    if a.cmd == "plan":
        return cmd_plan(con, a.tier)
    if a.cmd == "export":
        XLSX.write_bytes(build_xlsx())
        event(con, "info", f"Exported {XLSX.name}")
    elif a.cmd == "init":
        cmd_init(con, a.max_lines, a.tier1_cap, a.cap, a.allow_unmatched)
    elif a.cmd == "dispatch":
        cmd_dispatch(con, a.batch, a.model, a.retry)
    elif a.cmd == "log":
        event(con, a.level, a.message)
    elif a.cmd == "finding":
        update_finding(con, a.id, dict(v.split("=", 1) for v in a.values))
        event(con, "info", f"{a.id} updated: {', '.join(v.split('=', 1)[0] for v in a.values)}")
    refresh_run(con)
    con.commit()
    return None


if __name__ == "__main__":
    main()
