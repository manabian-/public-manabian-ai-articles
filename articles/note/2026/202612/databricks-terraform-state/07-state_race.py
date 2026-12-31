# Databricks notebook source
# 06 の start 完了後、phase=a と b を別ジョブとして並行実行する。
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
    assert phase in ("a","b")
    def mark(key): (vol/key).write_text("ok")
    def awaitmark(key):
        for _ in range(150):
            if (vol/key).exists(): return
            time.sleep(1)
        raise TimeoutError(key)
    for mode in ["ws","copy","direct"]:
        log=out[mode]={}
        wd=work/mode
        wd.mkdir()
        target=(ws if mode=="ws" else vol)/("copy.tfstate" if mode=="copy" else "race.tfstate")
        path=wd/"staged.tfstate" if mode=="copy" else target
        if mode=="copy": path.write_bytes(target.read_bytes())
        gate=''
        if phase=="a":
            gate='resource "terraform_data" "gate" {\n provisioner "local-exec" {\n command = "touch ready; for i in $(seq 1 210); do test -e release && exit 0; sleep 1; done; exit 1"\n }\n}\n'
        config(path,phase,gate)
        mark(mode+phase+"init")
        awaitmark(mode+("b" if phase=="a" else "a")+"init")
        if phase=="a":
            p=tf("apply","-auto-approve","-input=false",wait=False)
            for _ in range(120):
                if (wd/"ready").exists() or p.poll() is not None: break
                time.sleep(.5)
            log["ready"]=(wd/"ready").exists()
            if log["ready"]: log["control"]=tf("plan","-input=false","-lock-timeout=0s")
            log["start"]=time.time()
            mark(mode+"start")
            awaitmark(mode+"done")
            log["alive"]=p.poll() is None
            log["release"]=time.time()
            (wd/"release").touch()
            stdout,stderr=p.communicate(timeout=75)
            log["apply"]=[p.returncode,stderr.replace(str(ws),"WS").replace(str(vol),"VOL")[:250]]
        else:
            awaitmark(mode+"start")
            log["start"]=time.time()
            log["apply"]=apply()
        if mode=="copy" and log["apply"][0]==0:
            target.write_bytes(path.read_bytes())
        try: log["seen"]=info(target.read_bytes())
        except OSError as e: log["errno"]=e.errno
        if phase=="b":
            log["done"]=time.time()
            mark(mode+"done")
dbutils.notebook.exit(json.dumps(out))
