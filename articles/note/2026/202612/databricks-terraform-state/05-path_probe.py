# Databricks notebook source
# 04 の read 完了後に同じ cat を指定。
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
    cat=dbutils.widgets.get("cat")
    assert re.fullmatch("tfprobe_[a-f0-9]{12}",cat)
    root=Path("/Volumes")/cat/"default/probe"
    seed=(root/"copy.tfstate").read_bytes()
    out={}
    for name in ("absolute","relative","staged","default"):
        wd=work/name
        wd.mkdir()
        p=wd/("staged.tfstate" if name=="staged" else "terraform.tfstate")
        p.write_bytes(seed)
        h='resource "terraform_data" "probe" {\n input = "second"\n}\n'
        if name!="default":
            h='terraform {\n backend "local" {\n path = '+json.dumps(p.name if name=="relative" else str(p))+'\n }\n}\n'+h
        (wd/"main.tf").write_text(h)
        def run(*args):
            return subprocess.run([str(binary),*args],cwd=wd,env={"HOME":folder,"CHECKPOINT_DISABLE":"1","TF_LOG":"TRACE"},capture_output=True,text=True,timeout=60)
        r=run("init","-input=false","-no-color")
        size=p.stat().st_size if p.exists() else None
        pull=run("state","pull")
        plan=run("plan","-input=false","-no-color","-detailed-exitcode")
        out[name]=[len(seed),r.returncode,size,pull.returncode,len(pull.stdout),plan.returncode,[s.split("Meta.Backend:")[-1] for s in r.stderr.splitlines() if "erasing old" in s or "removing old state" in s]]
        if name=="staged":
            (wd/"main.tf").write_text(h.replace("second","third"))
            a=run("apply","-auto-approve","-input=false")
            a.check_returncode()
            try:
                (root/"absent"/"test.tfstate").write_bytes(p.read_bytes())
            except OSError as e:
                rescue=root/"rescue.tfstate"
                rescue.write_bytes(p.read_bytes())
                out["copy_error"]=[e.errno,(wd/"errored.tfstate").exists(),rescue.read_bytes()==p.read_bytes(),(root/"copy.tfstate").read_bytes()==seed,json.loads(rescue.read_bytes())["resources"][0]["instances"][0]["attributes"]["input"]]
dbutils.notebook.exit(json.dumps(out))
