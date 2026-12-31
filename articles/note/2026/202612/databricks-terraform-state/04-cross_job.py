# Databricks notebook source
# 別ジョブで phase=write → update → read。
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
    phase,cat,home=[dbutils.widgets.get(k) for k in ("phase","cat","home")]
    assert re.fullmatch("tfprobe_[a-f0-9]{12}",cat) and phase in ("write","update","read")
    ws=Path(home)/(cat+"_io")
    vol=Path("/Volumes")/cat/"default/probe"
    if phase=="write":
        spark.sql(f"CREATE CATALOG {cat}").collect()
        spark.sql(f"CREATE VOLUME {cat}.default.probe").collect()
        ws.mkdir()
    def info(raw):
        if not raw: return None
        s=json.loads(raw)
        a=s["resources"][0]["instances"][0]["attributes"]
        return [s["lineage"],s["serial"],a["id"],a["input"]["value"]]
    def tf(*args):
        return subprocess.run([str(binary),*args],cwd=wd,timeout=60,capture_output=True,text=True,
            env={"HOME":folder,"CHECKPOINT_DISABLE":"1","TF_IN_AUTOMATION":"1"})
    def config(target,value):
        (wd/"main.tf").write_text('terraform {\n backend "local" {\n path = '+json.dumps(str(target))+'\n }\n}\nresource "terraform_data" "probe" {\n input = "'+value+'"\n}\n')
    result={"phase":phase,"arch":arch}
    def sig(path):
        raw=path.read_bytes()
        return [len(raw),hashlib.sha256(raw).hexdigest()[:16]]
    if phase=="update":
        seed=(vol/"copy.tfstate").read_bytes()
        for i in range(2):
            for name in ["terraform.tfstate","staged.tfstate"]:
                wd=work/(str(i)+name)
                wd.mkdir()
                dest=wd/name
                dest.write_bytes(seed)
                config(dest,"first")
                before=sig(dest)
                init=tf("init","-input=false","-no-color")
                pull=tf("state","pull")
                result[wd.name]=[before,init.returncode,sig(dest) if dest.exists() else None,pull.returncode,len(pull.stdout),info(pull.stdout),init.stdout[-300:]]
    for key,path in {"ws":ws/"ws.tfstate","copy":vol/"copy.tfstate","direct":vol/"direct.tfstate"}.items():
        wd=work/key
        wd.mkdir()
        log=result[key]={}
        try:
            local=key=="copy" or (phase=="write" and key=="direct")
            dest=wd/"staged.tfstate" if local else path
            if phase=="write":
                assert not path.exists()
            else:
                log["before"]=info(path.read_bytes())
                if local: dest.write_bytes(path.read_bytes())
            config(dest,"first" if phase=="write" else "second")
            init=tf("init","-input=false","-no-color")
            init.check_returncode()
            if phase!="read":
                a=tf("apply","-input=false","-auto-approve","-no-color")
                log["apply"]=a.returncode
                if a.returncode:
                    log["error"]=a.stderr[:260].replace(str(vol),"VOLUME")
                    if (wd/"errored.tfstate").exists():
                        log["recovery"]=info((wd/"errored.tfstate").read_bytes())
                elif local:
                    data=dest.read_bytes()
                    path.write_bytes(data)
                    log["verified"]=path.read_bytes()==data
            else:
                pull=tf("state","pull")
                pull.check_returncode()
                log["pull"]=info(pull.stdout)
                plan=tf("plan","-input=false","-no-color","-detailed-exitcode")
                log["plan"]=plan.returncode
                log["summary"]=[s for s in plan.stdout.splitlines() if s.startswith(("Plan:","No changes."))]
            log["after"]=info(path.read_bytes())
        except Exception as e:
            log["exception"]=repr(e)[:240]
dbutils.notebook.exit(json.dumps(result))
