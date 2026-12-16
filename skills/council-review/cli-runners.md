# Council CLI Runners (non-T3 / fallback)

Pass briefs via files (never quoted argv, which expands `$`/backticks and hits the 128 KiB arg limit). Tell read-only CLI seats to label non-executable checks `[unverified]`.

## Model discovery

- Codex: `codex debug models | jq -r '.models[].slug'`
- Gemini (inside bwrap jail with `A` and `J` below):
  ```bash
  bwrap "${J[@]}" --overlay-src "$A" --tmp-overlay "$A" agy models \
    | awk -F'\t' '$1 ~ /^gemini-[0-9.]+-neon-high$/ {print $1}' | sort -V | tail -1
  ```

## Round N dispatch (background, PID recorded)

**Claude**: `Agent` (`general-purpose`, `model: "opus"`, no `isolation`); keep agent id.

**Codex**:
```bash
codex exec -m <sol-id> -c model_reasoning_effort=high -s read-only -C "<tree>" --json \
  -o "<scratch>/sol-r<N>.md" - < "<scratch>/brief-codex-r<N>.md" > "<scratch>/sol-r<N>.jsonl"
```

**Gemini (`agy` in `bwrap` jail)**:
```bash
A=~/.gemini/antigravity-cli
J=(--ro-bind / / --dev /dev --proc /proc
   --setenv TMPDIR /dev/shm --unshare-pid --die-with-parent --chdir "<tree>")
U="<scratch>/agy-r<N>-upper" W="<scratch>/agy-r<N>-work"
O=(--overlay-src "$A" --overlay "$U" "$W" "$A")
chmod -R u+rwx "$U" "$W" 2>/dev/null || :; rm -rf "${U:?}" "${W:?}" && mkdir -p "$U" "$W" \
  && bwrap "${J[@]}" "${O[@]}" agy --model <neon-id> --dangerously-skip-permissions \
    --print-timeout 30m --output-format json \
    -p "Read <scratch>/brief-gemini-r<N>.md and follow it exactly." > "<scratch>/gemini-r<N>.json" \
  && jq -er '.response | strings | select(length > 0)' "<scratch>/gemini-r<N>.json" \
    > "<scratch>/gemini-r<N>.md"
```

Constraints:
- Never replace `bwrap` with `agy --sandbox` (allows shell writes) or `--mode plan` (aborts on first shell command).
- `--overlay-src` must immediately precede `--overlay`/`--tmp-overlay` or `bwrap` exits 1.
- Keep `strings | select(length > 0)` in `jq` (`// empty` passes `""`).
- Keep per-round `$U`/`$W` persistent through round N.5 (`--tmp-overlay` loses conversation state); clean once round N+1 dispatches (`chmod -R u+rwx` first for mode-000 whiteouts). Keep stdout redirect outside the jail. Host sockets remain reachable, so the brief stays the guard beyond filesystem writes.

## Round N.5 rebuttal (resume in same session, background, PID recorded)

**Codex** (`resume` drops `-C`/`-s`; `cd` + `-c sandbox_mode` replace them; `exec` binds PID to codex):
```bash
SID=$(jq -er 'select(.type=="thread.started").thread_id | strings | select(length > 0)' \
    "<scratch>/sol-r<N>.jsonl") \
  && cd "<tree>" && exec codex exec resume -m <sol-id> -c sandbox_mode='"read-only"' \
    -c model_reasoning_effort=high -o "<scratch>/sol-r<N>.5.md" "$SID" - \
    < "<scratch>/rebuttal-codex-r<N>.md"
```

**Gemini** (same `J`, `U`, `W`, `O`, no `rm`/`mkdir`; empty `$CID` guard prevents starting a new thread):
```bash
CID=$(jq -er '.conversation_id | strings | select(length > 0)' "<scratch>/gemini-r<N>.json") \
  && bwrap "${J[@]}" "${O[@]}" agy --model <neon-id> --dangerously-skip-permissions \
    --print-timeout 30m --output-format json --conversation "$CID" \
    -p "Read <scratch>/rebuttal-gemini-r<N>.md and follow it exactly." \
    > "<scratch>/gemini-r<N>.5.json" \
  && jq -er '.response | strings | select(length > 0)' "<scratch>/gemini-r<N>.5.json" \
    > "<scratch>/gemini-r<N>.5.md"
```
