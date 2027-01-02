#!/usr/bin/env bash
set -euo pipefail
P=$(cd "${1:?Supply the Protégé 5.6.9 installation directory}" && pwd)
cd "$(dirname "$0")"
deps=$(mktemp -d)
trap 'rm -rf "$deps"' EXIT
unzip -qo "$P/bundles/owlapi-osgidistribution.jar" 'lib/*.jar' -d "$deps"
unzip -qo "$P/plugins/org.semanticweb.hermit-1.4.3.456.jar" '*.jar' -d "$deps"
java -cp "$deps/*:$deps/lib/*:$P/bundles/*:$P/plugins/*" Check.java | grep '^CASE '
