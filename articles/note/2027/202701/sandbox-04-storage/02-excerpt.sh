: "${key:?呼び出し元で生成した UUID の hex 値を渡してください}"
h="/home/sandbox-agent/h$key"
t="/tmp/t$key"
cat /opt/image-version.txt
for p in "$h" "$t"; do
  if test -e "$p"; then cat "$p"; else echo absent; fi
done
