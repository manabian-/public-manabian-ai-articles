"""Start Genie using a short-lived token from a named Databricks CLI profile."""

import configparser
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit

profile = os.environ["DATABRICKS_CONFIG_PROFILE"]
cfg = configparser.ConfigParser(interpolation=None, default_section="__unused__")
cfg.read(
    Path(os.environ.get("DATABRICKS_CONFIG_FILE", "~/.databrickscfg")).expanduser()
)
host = cfg[profile]["host"].rstrip("/")
url = urlsplit(host)
if (
    not (url.hostname or "").endswith(
        (".cloud.databricks.com", ".azuredatabricks.net", ".gcp.databricks.com")
    )
    or url.port
    or url.scheme != "https"
    or not url.hostname
    or url.username
    or url.path
    or url.query
    or url.fragment
):
    sys.exit("Invalid OAuth profile host")
source = {
    k: v
    for k, v in os.environ.items()
    if not k.startswith("DATABRICKS_") or k == "DATABRICKS_CONFIG_FILE"
}
result = subprocess.run(
    [sys.argv[1], "auth", "token", "-p", profile, "-o", "json"],
    env=source,
    stdin=subprocess.DEVNULL,
    capture_output=True,
    timeout=30,
)
if result.returncode:
    sys.exit("OAuth login required")
token = json.loads(result.stdout)["access_token"]
if not token:
    sys.exit("Missing OAuth token")
with tempfile.TemporaryDirectory() as home:
    env = {
        k: v
        for k, v in source.items()
        if k
        in (
            "PATH",
            "LANG",
            "TERM",
            "SSL_CERT_FILE",
            "SSL_CERT_DIR",
            "REQUESTS_CA_BUNDLE",
        )
        or k.upper() in ("HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "ALL_PROXY")
    }
    env.update(
        HOME=home,
        DATABRICKS_HOST=host,
        DATABRICKS_TOKEN=token,
        DATABRICKS_CONFIG_FILE=home + "/.databrickscfg",
    )
    sys.exit(subprocess.run(sys.argv[2:], env=env).returncode)
