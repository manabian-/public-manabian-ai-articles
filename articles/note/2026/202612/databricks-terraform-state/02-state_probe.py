# Databricks notebook source
# 初回の作成と復元。phase=write → read。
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
    phase, cat, home = [dbutils.widgets.get(k) for k in ("phase","cat","home")]
    assert re.fullmatch("tfprobe_[a-f0-9]{12}",cat) and phase in ("write","read")
    roots = {"workspace": Path(home)/cat.replace("tfprobe_", "state_")}
    results = {}
    try:
        if phase == "write":
            spark.sql(f"CREATE CATALOG IF NOT EXISTS {cat}").collect()
            spark.sql(f"CREATE VOLUME IF NOT EXISTS {cat}.default.probe").collect()
        roots["volume"] = Path("/Volumes")/cat/"default/probe"
    except Exception as e:
        results["catalog"] = str(e)[:500]

    def run(*args):
        r = subprocess.run([str(binary),*args],cwd=wd,timeout=60,
            env={"HOME":folder,"CHECKPOINT_DISABLE":"1","TF_IN_AUTOMATION":"1"},
            capture_output=True,text=True)
        if r.returncode:
            raise RuntimeError(args[0]+" "+str(r.returncode)+" "+(r.stderr or r.stdout)[:550])
        return r.stdout

    for label,root in roots.items():
        for mode in ("copy","direct"):
            key = label+"_"+mode
            wd = work/key
            wd.mkdir()
            try:
                if phase=="write" and label=="workspace" and mode=="copy":
                    root.mkdir(exist_ok=True)
                target = root/(mode+"2.tfstate")
                local = wd/"staged.tfstate" if mode=="copy" else target
                if phase=="write" and target.exists(): raise FileExistsError(target)
                if phase=="read" and mode=="copy":
                    local.write_bytes(target.read_bytes())
                (wd/"main.tf").write_text('terraform {\n backend "local" {\n path = '+json.dumps(str(local))+'\n }\n}\nresource "terraform_data" "probe" {\n input = "'+cat+key+'"\n}\n')
                run("init","-input=false","-no-color")
                if phase=="write":
                    run("apply","-auto-approve","-input=false","-no-color")
                    if mode=="copy":
                        target.write_bytes(local.read_bytes())
                data=json.loads(run("state","pull"))
                attrs=data["resources"][0]["instances"][0]["attributes"]
                assert attrs["input"]["value"]==cat+key
                results[key]=[data["lineage"],data["serial"],attrs["id"]]
                run("plan","-input=false","-no-color","-detailed-exitcode")
                results[key].append("no changes")
            except Exception as e:
                results[key]=repr(e)[:600]
dbutils.notebook.exit(json.dumps(results))
