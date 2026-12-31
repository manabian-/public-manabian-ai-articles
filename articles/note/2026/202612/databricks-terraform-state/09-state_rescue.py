# Databricks notebook source
# 08 の後、phase=rescue のみを実行。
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
    import time,signal
    phase,cat,home=[dbutils.widgets.get(k) for k in ("phase","cat","home")]
    assert re.fullmatch("tfprobe_[a-f0-9]{12}",cat)
    ws=Path(home)/(cat+"_data")
    vol=Path("/Volumes")/cat/"default/probe"
    out={"phase":phase,"arch":arch}
    def tf(*args,wait=True):
        p=subprocess.Popen([str(binary),*args,"-no-color"],cwd=wd,env={"HOME":folder,"CHECKPOINT_DISABLE":"1","PATH":"/usr/bin:/bin"},stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        if not wait: return p
        stdout,stderr=p.communicate(timeout=90)
        return [p.returncode,stderr.replace(str(ws),"WS").replace(str(vol),"VOL")[:200]]
    def config(path,value,gate=""):
        h='terraform {\n backend "local" {\n path = '+json.dumps(str(path))+'\n }\n}\nresource "terraform_data" "probe" {\n input = "'+value+'"\n}\n'+gate
        (wd/"main.tf").write_text(h)
        if not (wd/".terraform").exists():
            rc,err=tf("init","-input=false")
            if rc: raise RuntimeError(err)
    def info(data):
        try:
            s=json.loads(data)
            a=next(x for x in s["resources"] if x["name"]=="probe")["instances"][0]["attributes"]
            return [len(data),s["serial"],a["input"]["value"],s["lineage"][:8],a["id"][:8]]
        except Exception: return [len(data),"invalid"]
    def apply(): return tf("apply","-auto-approve","-input=false","-lock-timeout=0s")
    import sys
    assert phase in ("rescue","confirm")
    wd=work
    path=ws/"rescue.tfstate"
    seed=(ws/"old.tfstate").read_bytes()
    def meta(p):
        if not p.exists(): return None
        data=p.read_bytes()
        v=info(data)
        if len(v)>2: v[2]=len(v[2])
        return v
    if phase=="rescue":
        assert not path.exists()
        path.write_bytes(seed)
        config(path,"x"*8000)
        program="""import resource,sys,os
resource.setrlimit(resource.RLIMIT_FSIZE,(4096,4096))
os.execv(sys.argv[1],sys.argv[1:])"""
        r=subprocess.run([sys.executable,"-c",program,str(binary),"apply","-auto-approve","-input=false","-no-color"],cwd=wd,env={"HOME":folder,"CHECKPOINT_DISABLE":"1"},capture_output=True,text=True,timeout=80)
        out.update(rc=r.returncode,stderr_code="file too large" in r.stderr.lower(),main=meta(path),backup=meta(ws/"rescue.tfstate.backup"),recovery=meta(wd/"errored.tfstate"))
        raw,stop=json.JSONDecoder().raw_decode(r.stderr.lstrip())
        payload=r.stderr.lstrip()[:stop].encode()
        a=raw["resources"][0]["instances"][0]["attributes"]
        assert raw["lineage"]==json.loads(seed)["lineage"] and a["id"]==json.loads(seed)["resources"][0]["instances"][0]["attributes"]["id"] and a["input"]["value"]=="x"*8000
        recovered=work/"independent"
        recovered.mkdir()
        wd=recovered
        saved=wd/"staged.tfstate"
        saved.write_bytes(payload)
        config(saved,"x"*8000)
        out.update(recovered=meta(saved),plan=tf("plan","-input=false","-detailed-exitcode"))
dbutils.notebook.exit(json.dumps(out))
