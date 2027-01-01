#!/usr/bin/env bash
set -euo pipefail
umask 077
: "${DATABRICKS_CONFIG_PROFILE:?OAuth プロファイル名を指定してください}"
task=$(cat)
[[ -n ${task//[[:space:]]/} ]] || exit 2
tmp=$(mktemp -d)
trap 'rm -f "$tmp/answer"; rmdir "$tmp"' EXIT
unset DATABRICKS_TOKEN DATABRICKS_API_TOKEN
db=$(command -v databricks)
cli=$(command -v genie)
if ! printf '%s\n%s\n' 'Codex からの調査依頼です。日本語で回答し、根拠と未確認事項を明記してください。ファイル変更、外部への書き込み、ジョブ実行、秘密情報の参照、他エージェントへの再委任は禁止です。' "$task" |
  python3 "$(dirname "$0")/oauth.py" "$db" "$cli" exec --ephemeral --skip-git-repo-check --sandbox read-only -o "$tmp/answer" - >/dev/null 2>&1; then
  echo "CLI の設定と OAuth ログインを確認してください。" >&2
  exit 1
fi
[[ -s "$tmp/answer" ]] || { echo 'Genie の回答が空です。' >&2; exit 1; }
cat "$tmp/answer"
