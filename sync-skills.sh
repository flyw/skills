#!/usr/bin/env bash
# Synchronize skill plugins from this library to Codex or Antigravity:
#   1) Codex plugins via local marketplace (.agents/plugins/marketplace.json)
#   2) ~/.gemini/config/plugins/<group> (Antigravity grouped plugin copy + hook check)

set -euo pipefail

LIBRARY_DIR="$(cd "$(dirname "$0")" && pwd -P)"

printf 'Where should the skills be installed?\n'
printf '  1) Codex plugins (local marketplace via codex plugin)\n'
printf '  2) %s/.gemini/config/plugins\n' "$HOME"
while true; do
  read -r -p 'Choose [1/2]: ' choice
  case "$choice" in
    1)
      MODE="codex-plugin"
      break
      ;;
    2)
      MODE="plugin"
      DEST_DIR="$HOME/.gemini/config/plugins"
      break
      ;;
    *)
      printf 'Please choose 1 or 2.\n' >&2
      ;;
  esac
done

if [[ "$MODE" == "codex-plugin" ]]; then
  if ! command -v codex >/dev/null 2>&1; then
    printf 'error: codex CLI not found on PATH\n' >&2
    exit 1
  fi

  MARKETPLACE_FILE="$LIBRARY_DIR/.agents/plugins/marketplace.json"
  if [[ ! -f "$MARKETPLACE_FILE" ]]; then
    printf 'error: missing marketplace manifest: %s\n' "$MARKETPLACE_FILE" >&2
    exit 1
  fi

  MARKETPLACE_NAME="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["name"])' "$MARKETPLACE_FILE")"

  if ! codex plugin marketplace list 2>/dev/null | grep -Fq "$LIBRARY_DIR"; then
    codex plugin marketplace add "$LIBRARY_DIR"
  fi

  while IFS=$'\t' read -r plugin_name plugin_rel_path; do
    [[ -n "$plugin_name" ]] || continue
    plugin_dir="$LIBRARY_DIR/${plugin_rel_path#./}"
    if [[ ! -f "$plugin_dir/.codex-plugin/plugin.json" || ! -d "$plugin_dir/skills" ]]; then
      printf 'skipped missing codex plugin: %s (%s)\n' "$plugin_name" "$plugin_dir"
      continue
    fi

    codex plugin remove "${plugin_name}@${MARKETPLACE_NAME}" >/dev/null 2>&1 || true
    codex plugin add "${plugin_name}@${MARKETPLACE_NAME}"
    printf 'installed codex plugin: %s@%s\n' "$plugin_name" "$MARKETPLACE_NAME"
  done < <(python3 -c "
import json, sys
data = json.load(open(sys.argv[1]))
for p in data.get('plugins', []):
    print(p['name'] + '\t' + p['source']['path'])
" "$MARKETPLACE_FILE")

  if [[ -f "$LIBRARY_DIR/pstack/hooks/codex-hooks.json" ]]; then
    printf 'note: if this is your first time installing pstack in Codex, run /hooks inside Codex once to trust "Loading pstack routing".\n'
  fi
  exit 0
fi

mkdir -p "$DEST_DIR"

for group_dir in "$LIBRARY_DIR"/*; do
  [[ -d "$group_dir/skills" && ! -L "$group_dir/skills" ]] || continue

  group_name="${group_dir##*/}"
  target_path="$DEST_DIR/$group_name"

  if [[ -e "$target_path" || -L "$target_path" ]]; then
    rm -rf "$target_path"
    printf 'removed existing plugin: %s\n' "$(basename "$target_path")"
  fi

  cp -R "$group_dir" "$target_path"
  printf 'copied plugin: %s\n' "$(basename "$target_path")"
done

if [[ -f "$DEST_DIR/pstack/hooks.json" && -x "$DEST_DIR/pstack/hooks/session-start.sh" ]]; then
  if (cd "$DEST_DIR/pstack" && ./hooks/session-start.sh agy >/dev/null); then
    printf 'verified Antigravity pstack SessionStart hook (active in new sessions)\n'
  else
    printf 'warning: Antigravity pstack SessionStart hook check failed\n' >&2
  fi
fi
