#!/bin/sh
# 質問、前回までの質疑、今回の資料を標準入力で渡す。実行には設定済みの Claude Code が必要。
claude -p --model opus --tools '' --strict-mcp-config --setting-sources '' --output-format json
