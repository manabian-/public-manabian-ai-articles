set -eu
: "${SESSION_STORE:?Set SESSION_STORE}"
for mode in loc1 loc2 dur1 dur2; do python 01-session.py "$mode"; done
