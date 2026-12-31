# Databricks notebook source
# Terraform CLI の確認。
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
    (work / "main.tf").write_text("""
resource "terraform_data" "probe" {
  input = "databricks"
}
""")
    def run(*args, expected=0):
        result = subprocess.run([str(binary), *args], cwd=work, timeout=90,
            env={"HOME": folder, "CHECKPOINT_DISABLE": "1", "TF_IN_AUTOMATION": "1"},
            capture_output=True, text=True)
        print(args[0], result.returncode, result.stdout, result.stderr)
        if result.returncode != expected:
            raise RuntimeError(result.stdout + result.stderr)
    run("version")
    run("init", "-backend=false", "-input=false", "-no-color")
    run("validate", "-no-color")
    run("plan", "-input=false", "-no-color", "-detailed-exitcode", expected=2)
