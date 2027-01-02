"""Bundle the broker libraries from the official Apache Kafka binary archive."""
from pathlib import Path
import hashlib, tarfile, urllib.request, zipfile, io, sys
name="kafka_2.13-4.2.2"
sha="acb9961f7ec72f5ff1544afdfbcca39030f2c9ca0d80e8466cf961bd83ae2030bafc28d2577f3f1a099b39c06e6252b8886c1eaf6477f2a2aca8be8b68c0b25e"
raw=Path(sys.argv[1]).read_bytes() if len(sys.argv)>1 else urllib.request.urlopen("https://downloads.apache.org/kafka/4.2.2/"+name+".tgz",timeout=120).read()
if hashlib.sha512(raw).hexdigest()!=sha: raise ValueError("Unexpected Kafka archive")
out=io.BytesIO()
with tarfile.open(fileobj=io.BytesIO(raw)) as tar, zipfile.ZipFile(out,'w') as target:
    for f in tar:
        if f.isfile() and f.name.startswith(name+'/libs/') and f.name.endswith('.jar') and 'rocksdbjni' not in f.name:
            target.writestr(Path(f.name).name,tar.extractfile(f).read())
        if f.isfile() and f.name.startswith((name+'/LICENSE',name+'/NOTICE',name+'/licenses/')):
            target.writestr(f.name,tar.extractfile(f).read())
data=out.getvalue()
for i in range(0,len(data),7000000):
    Path('broker-%03d.part'%(i//7000000)).write_bytes(data[i:i+7000000])
Path('broker.sha256').write_text(hashlib.sha256(data).hexdigest())
