for p in "$h" "$t"; do
  if test -e "$p"; then cat "$p"; else stat "$p" 2>&1 | cut -d: -f3; fi
done
