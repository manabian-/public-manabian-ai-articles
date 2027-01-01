set -eu
agentbricks memory pipeline create --memory-store "${MEMORY_STORE:?}" --session-store "${SESSION_STORE:?}" --display-name "${DISPLAY_NAME:?}" --trigger manual -o json
