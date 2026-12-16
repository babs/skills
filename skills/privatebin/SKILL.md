---
name: privatebin
description: Upload text or a file to PrivateBin and return share + delete URLs as JSON ("paste to privatebin", "share via privatebin", "create a privatebin paste").
allowed-tools: Bash(privatebin *), Bash(ubi *), Bash(jq *), Bash(command *), Bash(which *)
version: "1.0.2"
---

## Task

Upload text or a file to a PrivateBin instance and return a single JSON object `{share, delete}` (`share` holds the decryption key in `#...`; `delete` revokes the paste).

## Steps

1. **Dependencies**: verify `command -v privatebin jq` (install `privatebin` via `ubi -p gearnode/privatebin -i <bin-dir-on-PATH>`; stop with install hint if missing, never fall back silently).
2. **Config**: if `~/.config/privatebin/config.json` is missing, run `privatebin init --host <user-supplied-host>` (never invent a host). `name: ""` is default; `--bin <name>` targets another configured instance.
3. **Payload & options**: read via quoted heredoc `<<'EOF'` or `--filename <path>`. Apply only user-requested flags: `--burn-after-reading`, `--expire 5min|10min|1hour|1day|1week|1month|1year|never`, `--formatter plaintext|markdown|syntaxhighlighting`, `--password <pw>`, `--open-discussion`, `--bin <name>`, `--attachment` (with `--filename`).
4. **Create and reshape**:

   ```bash
   privatebin create -o json <<'EOF' | jq '{
     share: .paste_url,
     delete: ((.paste_url | sub("\\?.*"; "")) + "/?pasteid=" + .paste_id + "&deletetoken=" + .delete_token)
   }'
   <payload>
   EOF
   ```

5. **Return both URLs only** (do not echo the payload).

## Notes

- Treat both URLs as secrets at rest (key is in fragment `#...`).
- With `--burn-after-reading`, the delete URL works until first view.
- Wrong upload: re-run and revoke the old paste with `curl -sL <old-delete-url>`.
- `--attachment` uploads an opaque blob (`privatebin show` returns metadata, not original path).
