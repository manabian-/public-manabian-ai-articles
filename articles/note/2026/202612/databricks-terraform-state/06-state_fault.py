# Databricks notebook source
# まず phase=start を実行。07 の完了後に phase=fault → recover → verify を別ジョブで実行。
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
    if phase=="start":
        spark.sql(f"CREATE CATALOG {cat}").collect()
        spark.sql(f"CREATE VOLUME {cat}.default.probe").collect()
        ws.mkdir()
        wd=work
        local=wd/"staged.tfstate"
        for v in ["old","new"]:
            config(local,v)
            assert apply()[0]==0
            data=local.read_bytes()
            out[v]=info(data)
            for root in [ws,vol]:
                (root/(v+".tfstate")).write_bytes(data)
                assert (root/(v+".tfstate")).read_bytes()==data
                if v=="old":
                    for name in ["race","kill","close","copy"]:
                        (root/(name+".tfstate")).write_bytes(data)
    if phase=="fault":
        import sys
        writer="""
import sys,os,signal
from pathlib import Path
p,source,kind=sys.argv[1:]
data=Path(source).read_bytes()
with open(p,'wb',buffering=0) as f:
    n=f.write(data[:len(data)//2])
    os.fsync(f.fileno())
    print(n,flush=True)
    if kind=='kill': os.kill(os.getpid(),signal.SIGKILL)
"""
        for label,root in [("ws",ws),("vol",vol)]:
            for kind in ["kill","close"]:
                p=root/(kind+".tfstate")
                old=(root/"old.tfstate").read_bytes()
                new=(root/"new.tfstate").read_bytes()
                assert p.read_bytes()==old and info(old)[2]=="old" and info(new)[2]=="new"
                r=subprocess.run([sys.executable,"-c",writer,str(p),str(root/"new.tfstate"),kind],capture_output=True,text=True,timeout=45)
                log=out[label+kind]={"sent":r.stdout.strip(),"rc":r.returncode,"err":r.stderr[-120:]}
                try:
                    b=p.read_bytes()
                    log["seen"]=[info(b),b==old,b==new[:len(new)//2]]
                except OSError as e: log["errno"]=e.errno
    if phase in ("recover","verify"):
        for label,root in [("ws",ws),("vol",vol)]:
            for kind in ["kill","close"]:
                p=root/(kind+".tfstate")
                old=(root/"old.tfstate").read_bytes()
                new=(root/"new.tfstate").read_bytes()
                log=out[label+kind]={}
                try:
                    b=p.read_bytes()
                    log["seen"]=[info(b),b==old,b==new[:len(new)//2],b==new]
                    if phase=="recover":
                        (root/(kind+".damaged")).write_bytes(b)
                except OSError as e: log["errno"]=e.errno
                for tag,raw in ([("rollback",old),("restore",new)] if phase=="recover" else [("check",b)]):
                    wd=work/(label+kind+tag)
                    wd.mkdir()
                    if phase=="recover":
                        p.write_bytes(raw)
                        assert p.read_bytes()==raw
                    local=wd/"staged.tfstate" if label=="vol" else p
                    if local!=p: local.write_bytes(p.read_bytes())
                    config(local,"new")
                    log[tag]=[info(local.read_bytes()),tf("plan","-input=false","-detailed-exitcode")[0]]
        for key,path in [("race_ws",ws/"race.tfstate"),("race_copy",vol/"copy.tfstate"),("race_direct",vol/"race.tfstate")]:
            try: out[key]=info(path.read_bytes())
            except OSError as e: out[key]=e.errno
dbutils.notebook.exit(json.dumps(out))
