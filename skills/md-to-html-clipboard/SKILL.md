---
name: md-to-html-clipboard
description: Render Markdown to rich HTML on the system clipboard for non-Markdown apps like Teams, Slack, Outlook, Confluence, or Gmail ("copy as HTML", "paste in Teams/Slack/Outlook").
allowed-tools: Bash(md2clip *), Bash(bash *md2clip*), Bash(cat *), Bash(pandoc *), Bash(xclip *), Bash(wl-copy *), Bash(osascript *), Bash(uname *), Bash(command *), Bash(which *)
version: "1.2.3"
---

## Task

Place an HTML rendering of the user's Markdown (inline or file) onto the system clipboard verbatim. The user's Markdown is the source of truth: do not rewrite, summarize, or "fix" it; only render.

## Steps

1. **Run the bundled `md2clip` wrapper** (auto-detects `xclip`/`wl-copy`/`osascript`, errors if `pandoc` or clipboard tool is missing; use quoted heredoc `<<'EOF'` for inline input; add `--teams` for Microsoft Teams so paragraphs use single `<br>` while preserving `<ul>/<li>`):

   ```bash
   cat <<'EOF' | bash <skill-dir>/md2clip [--teams]
   ...markdown...
   EOF
   # or: bash <skill-dir>/md2clip [--teams] file.md
   ```

2. **Confirm** in one line: *"Clipboard loaded, paste in `<app>`."* Do not echo the HTML back.

## Fallback (if wrapper unavailable)

Always keep `--no-highlight --wrap=none` (without them Teams collapses code blocks onto one line and breaks paragraphs at 72 cols; validated by CI):

| Platform | Command |
|---|---|
| Linux X11 | `pandoc -f gfm -t html --no-highlight --wrap=none \| xclip -selection clipboard -t text/html -i` |
| Linux Wayland | `pandoc -f gfm -t html --no-highlight --wrap=none \| wl-copy --type text/html` |
| macOS | `pandoc -f gfm -t html --no-highlight --wrap=none > /tmp/m.html && osascript -e 'on run argv' -e 'set the clipboard to (read (POSIX file (item 1 of argv)) as «class HTML»)' -e 'end run' /tmp/m.html` |

Never use hex-through-`xargs` on macOS (fails above ~127 bytes and leaks content in `argv`).

## Notes

- Use `gfm` (plain `markdown` only for pandoc-only syntax).
- Slack strips HTML tables: warn the user if the input has `|---` tables destined for Slack.
- Wrong content on clipboard: just re-run with the fixed source.
