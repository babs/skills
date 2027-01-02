#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["openpyxl>=3.1"]
# ///
"""Group confirmed and to-recheck findings by root cause and write summary.md. Run: uv run ./synthesis.py"""

import sys
from pathlib import Path

import sweep_db

# (title, common fix, space-separated finding numbers) for confirmed findings, ordered by priority.
# Example:
# THEMES: list[tuple[str, str, str]] = [
#     ("Missing authz check on admin endpoints", "Enforce role check middleware on /admin/*.", "1 4"),
# ]
THEMES: list[tuple[str, str, str]] = []


def fmt_cvss(score: float | None) -> str:
    return f"{score:.1f}" if score is not None else "-"


def main() -> None:
    con = sweep_db.connect(readonly=True)
    prefix_len = len(sweep_db.PREFIX) + 1
    rows = {int(r["id"][prefix_len:]): r for r in con.execute("SELECT * FROM findings WHERE verification='confirmed'")}
    themed = [int(n) for _, _, ids in THEMES for n in ids.split()]
    problems = [f"no theme: {n} {rows[n]['title']}" for n in sorted(set(rows) - set(themed))]
    problems += [f"not confirmed: {n}" for n in sorted(set(themed) - set(rows))]
    problems += [f"two themes: {n}" for n in sorted({n for n in themed if themed.count(n) > 1})]
    if problems:
        sys.exit("\n".join(problems))

    status = dict(con.execute("SELECT verification, count(*) FROM findings GROUP BY 1").fetchall())
    done, total = con.execute("SELECT sum(status='done'), count(*) FROM files").fetchone()
    scanners = [
        r[0] for r in con.execute("SELECT DISTINCT model_used FROM files WHERE status='done' AND model_used IS NOT NULL ORDER BY 1")
    ]
    verifiers = sorted(
        {
            m.strip()
            for (v,) in con.execute("SELECT DISTINCT verifier_model FROM findings WHERE verifier_model IS NOT NULL")
            for m in v.split(",")
            if m.strip()
        }
    )
    scanner_str = ", ".join(f"`{m}`" for m in scanners) or "unknown"
    verifier_str = ", ".join(f"`{m}`" for m in verifiers) or "none yet"
    verified_count = sum(status.get(k, 0) for k in ("confirmed", "refuted", "to_recheck"))
    severity = {s: sum(r["severity"] == s for r in rows.values()) for s in sweep_db.SEVERITIES}
    out = [
        f"# {sweep_db.PROJECT_NAME} {sweep_db.TAG} TAVIC sweep: summary",
        "",
        (
            f"Commit `{sweep_db.COMMIT[:7]}`. {done} of {total} files reviewed by {scanner_str}, "
            f"{verified_count} candidates independently verified by {verifier_str}. Static, read-only "
            "review: nothing was modified or executed in the repository."
        ),
        "",
        "| Status | Findings |",
        "|---|---|",
        *(f"| {k} | {v} |" for k, v in sorted(status.items(), key=lambda kv: -kv[1])),
        "",
        "Confirmed: " + (", ".join(f"{v} {k}" for k, v in severity.items() if v) or "none") + ".",
        "",
    ]
    for i, (title, fix, ids) in enumerate(THEMES, 1):
        items = sorted((rows[int(n)] for n in ids.split()), key=lambda r: (-(r["cvss_score"] or 0), r["id"]))
        out += [
            f"## {i}. {title}",
            "",
            f"Suggested fix: {fix}",
            "",
            "| Id | Severity | CVSS | Reach | Finding | Place |",
            "|---|---|---|---|---|---|",
        ]
        for r in items:
            text = r["title"].replace("|", "\\|")
            out.append(
                f"| {r['id']} | {r['severity']} | {fmt_cvss(r['cvss_score'])} | {r['reach'] or '-'} | {text} | "
                f"`{r['file_path']}:{r['line_start']}` |"
            )
        out.append("")

    recheck = con.execute(
        "SELECT id,severity,cvss_score,reach,title,file_path,line_start,verifier_verdict FROM findings "
        "WHERE verification='to_recheck' ORDER BY id"
    ).fetchall()
    out += [
        "## To recheck at runtime",
        "",
        "| Id | Severity | CVSS | Reach | Finding | Place |",
        "|---|---|---|---|---|---|",
    ]
    for r in recheck:
        text = r["title"].replace("|", "\\|")
        out.append(
            f"| {r['id']} | {r['severity']} | {fmt_cvss(r['cvss_score'])} | {r['reach'] or '-'} | {text} | "
            f"`{r['file_path']}:{r['line_start']}` |"
        )
    out.append("")

    refuted = con.execute(
        "SELECT id,severity,verification,title,file_path,line_start FROM findings "
        "WHERE verification IN ('refuted','duplicate') ORDER BY id"
    ).fetchall()
    out += [
        "## Refuted and duplicate candidates",
        "",
        "| Id | Status | Claimed severity | Finding | Place |",
        "|---|---|---|---|---|",
    ]
    for r in refuted:
        text = r["title"].replace("|", "\\|")
        out.append(
            f"| {r['id']} | {r['verification']} | {r['severity']} | {text} | `{r['file_path']}:{r['line_start']}` |"
        )

    Path(__file__).with_name("summary.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"summary.md: {len(rows)} confirmed in {len(THEMES)} themes, {len(recheck)} to_recheck, {len(refuted)} closed")


if __name__ == "__main__":
    main()
