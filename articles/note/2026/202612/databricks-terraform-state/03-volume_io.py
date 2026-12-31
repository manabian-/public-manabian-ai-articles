# Databricks notebook source
# 新しい専用カタログ名で実行。直接書き込みの失敗を再現する。
# 合成データの検証専用。既存のカタログや実運用の State を指定しない。
# cat は tfprobe_ にランダムな小文字16進数12桁を連結。02、03、04〜05、06〜09 の各組で別の新規名を使用。
# home は検証者専用の書込可能な /Workspace 配下のディレクトリ。必要な値をジョブの notebook パラメーターで渡す。
# カタログとファイルは残る。意図的に失敗させる処理があり、ジョブ成功だけでは成否を判定できない。
import hashlib, io, os, platform, subprocess, tempfile, zipfile
from pathlib import Path
import requests

version = "1.14.7"
arch = {"x86_64": "amd64", "aarch64": "arm64"}[platform.machine()]
digest = {
    "amd64": "e8bbcefea8015156e04e2a325cde37a0b2fb761728bda548e2fe3b8ad7c18c96",
    "arm64": "04f88ee8924db27c0e26c379721965273c80c9b6a94bc5d8d8048a69163952ba",
}[arch]
url = f"https://releases.hashicorp.com/terraform/{version}/terraform_{version}_linux_{arch}.zip"

with tempfile.TemporaryDirectory(dir="/tmp") as folder:
    work = Path(folder)
    archive = requests.get(url, timeout=60)
    archive.raise_for_status()
    if hashlib.sha256(archive.content).hexdigest() != digest:
        raise ValueError("Terraform ZIP checksum mismatch")
    binary = work / "terraform"
    binary.write_bytes(zipfile.ZipFile(io.BytesIO(archive.content)).read("terraform"))
    binary.chmod(0o700)
    import json, re
    cat, home = [dbutils.widgets.get(k) for k in ("cat","home")]
    assert re.fullmatch("tfprobe_[a-f0-9]{12}",cat)
    spark.sql(f"CREATE CATALOG IF NOT EXISTS {cat}").collect()
    spark.sql(f"CREATE VOLUME IF NOT EXISTS {cat}.default.probe").collect()
    ws = Path(home)/(cat+"_io")
    ws.mkdir(exist_ok=True)
    out = {}
    for label, root in [("workspace",ws),("volume",Path("/Volumes")/cat/"default/probe")]:
        for existing in (False,True):
            log = out[label+str(existing)] = {}
            p = root/("retry"+str(existing))
            if existing:
                p.write_bytes(b"old")
            def check(name,fn):
                try:
                    log[name]=str(fn())
                except OSError as e:
                    log[name]=repr(e)
            try:
                with os.fdopen(os.open(p,os.O_RDWR|os.O_CREAT,0o600),"r+b",buffering=0) as f:
                    def read():
                        f.seek(0)
                        return f.read(512)
                    check("before",read)
                    f.seek(0)
                    check("truncate",lambda:f.truncate(0))
                    check("write",lambda:f.write(b"new data"))
                    check("sync",lambda:os.fsync(f.fileno()))
                    check("read",read)
                    check("other",p.read_bytes)
                    import time
                    time.sleep(2)
                    check("delayed",read)
                    f.seek(0)
                    check("truncate2",lambda:f.truncate(0))
                    check("write2",lambda:f.write(b"next"))
            except OSError as e:
                log["open_or_close"]=repr(e)
            check("closed",p.read_bytes)
        wd=work/label
        wd.mkdir()
        target=root/"retry.tfstate"
        for value in ("first","second"):
            (wd/"main.tf").write_text('terraform {\n backend "local" {\n path = '+json.dumps(str(target))+'\n }\n}\nresource "terraform_data" "probe" {\n input = "'+value+'"\n}\n')
            for cmd in (["init"],["apply","-auto-approve"]):
                r=subprocess.run([str(binary),*cmd,"-no-color","-input=false"],cwd=wd,timeout=60,
                    env={"HOME":folder,"CHECKPOINT_DISABLE":"1","TF_LOG":"TRACE"},capture_output=True,text=True)
                if r.returncode: break
            out[label+value]=[r.returncode,[s.split("statemgr.Filesystem: ")[-1].replace(str(root),"ROOT") for s in r.stderr.splitlines() if "statemgr.Filesystem:" in s or "Error saving state" in s or "no such file" in s][-15:]]
            out[label+value].append(r.stderr.split("Error saving state:")[-1][:420] if r.returncode else "")
            try:
                data=json.loads(target.read_bytes())
                out[label+value].extend([data["serial"],data["resources"][0]["instances"][0]["attributes"]["input"]])
            except Exception as e:
                out[label+value].append(repr(e))
dbutils.notebook.exit(json.dumps(out))
