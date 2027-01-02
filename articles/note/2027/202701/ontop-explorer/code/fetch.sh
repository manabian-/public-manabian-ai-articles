#!/usr/bin/env bash
set -euo pipefail
: "${ONTOP_HOME:?Set ONTOP_HOME to a new directory}"
mkdir "$ONTOP_HOME"
cd "$ONTOP_HOME"
curl -fsSL https://github.com/ontop/ontop/releases/download/ontop-5.5.0/ontop-cli-5.5.0.zip -o ontop.zip
echo '430dff312e68e8ad41d26e6113160ca2365c28c4fe911926193000a33299458f  ontop.zip' | sha256sum -c -
unzip -q ontop.zip
mkdir -p jdbc
curl -fsSL https://repo.maven.apache.org/maven2/com/databricks/databricks-jdbc/3.5.0/databricks-jdbc-3.5.0.jar -o jdbc/db.jar
sha256sum -c <<'DIGEST'
b64a1e33d7089c83bae3201ef53fb5315f48e809c63743fa3d2d0a750c7ef6ea  jdbc/db.jar
DIGEST
