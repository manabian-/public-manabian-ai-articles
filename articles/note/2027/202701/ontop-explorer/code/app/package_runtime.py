"""Create transport chunks small enough for the Workspace API."""

from pathlib import Path
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile
import os

home = Path(os.environ["ONTOP_HOME"])
target = Path("runtime")
target.mkdir(exist_ok=True)
payload = BytesIO()
with ZipFile(payload, "w") as z:
    for jar in sorted((home / "lib").glob("*.jar")) + [home / "jdbc/db.jar"]:
        z.write(jar, jar.name)
data = payload.getvalue()
(target / "checksum").write_text(sha256(data).hexdigest())
size = 5_000_000
for i in range(0, len(data), size):
    (target / f"lib{i // size:03d}.bin").write_bytes(data[i : i + size])
