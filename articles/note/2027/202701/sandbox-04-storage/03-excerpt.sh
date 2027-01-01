printf 'H%s\n' "$key" > "$h"
printf 'T%s\n' "$key" > "$t"
cat "$h" "$t"
