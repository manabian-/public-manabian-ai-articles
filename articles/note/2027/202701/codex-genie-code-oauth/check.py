"""Test direct token use without passing the source profile to Genie (macOS/Linux)."""

import argparse
import configparser
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from urllib.parse import urlsplit

parser = argparse.ArgumentParser()
parser.add_argument("--profile", required=True)
args = parser.parse_args()
genie = shutil.which("genie")
db = shutil.which("databricks")
if not genie or not db:
    raise SystemExit("Genie Code CLI と Databricks CLI を PATH に追加してください。")


def run(cmd, env, cwd, stdin=None):
    try:
        return subprocess.run(
            cmd,
            input=stdin,
            capture_output=True,
            text=True,
            timeout=90,
            env=env,
            cwd=cwd,
        )
    except subprocess.TimeoutExpired:
        raise SystemExit("タイムアウト。判定できません。") from None


cfg = configparser.ConfigParser(interpolation=None, default_section="__unused__")
try:
    cfg.read(
        Path(os.environ.get("DATABRICKS_CONFIG_FILE", "~/.databrickscfg")).expanduser()
    )
    host = cfg[args.profile]["host"]
except (configparser.Error, KeyError):
    raise SystemExit("OAuth プロファイルを確認してください。") from None
source = {
    k: v
    for k, v in os.environ.items()
    if not k.startswith("DATABRICKS_") or k == "DATABRICKS_CONFIG_FILE"
}
result = run([db, "auth", "token", "-p", args.profile, "-o", "json"], source, None)
if result.returncode:
    raise SystemExit(
        "OAuth トークンを取得できません。databricks auth login を確認してください。"
    )
try:
    token = json.loads(result.stdout).get("access_token")
except (ValueError, AttributeError):
    raise SystemExit("Databricks CLI の出力形式を確認してください。") from None
url = urlsplit(host)
if (
    not token
    or url.scheme != "https"
    or not (url.hostname or "").endswith(
        (".cloud.databricks.com", ".azuredatabricks.net", ".gcp.databricks.com")
    )
    or url.username
    or url.port
    or url.path not in ("", "/")
    or url.query
    or url.fragment
):
    raise SystemExit("対象ワークスペース URL またはトークンを確認してください。")


def check(label, value):
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / ".genie").mkdir(mode=0o700)
        env = {
            k: v
            for k, v in os.environ.items()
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
            HOME=tmp,
            GENIE_HOME=tmp + "/.genie",
            DATABRICKS_HOST=host,
            DATABRICKS_CONFIG_FILE=tmp + "/.databrickscfg",
            XDG_CONFIG_HOME=tmp + "/config",
        )
        if value:
            env["DATABRICKS_TOKEN"] = value
            me = run([db, "current-user", "me", "-o", "json"], env, tmp)
            print(
                label,
                "current-user:",
                "OK" if me.returncode == 0 else "FAILED",
                flush=True,
            )
        answer = Path(tmp) / "answer"
        result = run(
            [
                genie,
                "exec",
                "--ignore-user-config",
                "--ephemeral",
                "--sandbox",
                "read-only",
                "--skip-git-repo-check",
                "-o",
                str(answer),
                "-",
            ],
            env,
            tmp,
            "Do not use tools. Reply with exactly GENIE_OK.",
        )
        if (
            result.returncode == 0
            and answer.exists()
            and answer.read_text().strip() == "GENIE_OK"
        ):
            print(label, "GENIE_OK")
            return True
        msg = (result.stderr + result.stdout).lower()
        print(
            label,
            "exit",
            result.returncode,
            next(
                (
                    x
                    for x in [
                        "not_oauth_token",
                        "onboarding is not complete",
                        "expired",
                        "unauthorized",
                        "forbidden",
                        "permission denied",
                        "401",
                        "403",
                        "profile",
                        "oauth",
                    ]
                    if x in msg
                ),
                "inconclusive",
            ),
        )
        return False


if check("no-token", None):
    raise SystemExit("認証なしでも成功したため判定不能です。")
ok = check("OAuth", token)
raise SystemExit(0 if ok else 1)
