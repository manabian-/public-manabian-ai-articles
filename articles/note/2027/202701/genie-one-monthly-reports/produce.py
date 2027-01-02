"""CSV and optional Genie One final answer -> original files, PDF copies, and ZIP."""
from pathlib import Path
import csv,json,hashlib,re,subprocess,sys,tempfile,zipfile,shutil
from render import render
from guard import check_source,verify_pdf
import fitz
from playwright.sync_api import sync_playwright
def require(ok,msg):
 if not ok:raise ValueError(msg)
def unique(pairs):
 require(len(dict(pairs))==len(pairs),'duplicate key')
 return dict(pairs)
def normalize(path,reference,answer=None,mode="plain"):
 with open(path,encoding='utf-8-sig',newline='') as fp:
  r=csv.DictReader(fp); require(r.fieldnames==['対象月','番号','部門','売上（円）'],'columns');rows=list(r)
 require(rows and len(set(i['対象月'] for i in rows))==1,'single month required')
 month=rows[0]['対象月'];require(re.fullmatch(r'[0-9]{4}-(0[1-9]|1[0-2])',month),'month')
 for i in rows: require(None not in i and i['部門'] and i['売上（円）']!=None,'missing field')
 ref=dict(month=month,items=[dict(id=int(i['番号']),department=i['部門'],yen=int(i['売上（円）']) if i['売上（円）']!='' else None) for i in rows])
 check_source(ref,reference)
 require(mode in ("plain","skill"),"mode")
 if answer is None:
  require(mode=="plain","Skill response required")
  return ref
 s=Path(answer).read_text().strip()
 if s.startswith('```json') and s.endswith('```'):s=s[7:-3].strip()
 v=json.loads(s,object_pairs_hook=unique)
 require(type(v) is dict,'object')
 if mode=='skill':require(v.pop('version',None)=='J19','version')
 require(json.dumps(v,sort_keys=True)==json.dumps(ref,sort_keys=True),'Genie result differs from CSV')
 return v
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def main(csvpath,reference,output,answer=None,mode="plain"):
 data=normalize(csvpath,reference,answer,mode);o=Path(output)
 require(not o.exists(),'choose a new output directory')
 with tempfile.TemporaryDirectory() as tmp:
  root=Path(tmp);dst=root/'out'
  files=[render(data,dst,e) for e in ['html','docx','xlsx','pptx']]
  hashes={f.name:sha(f) for f in files}
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
   page=browser.new_page();page.set_content(files[0].read_text());page.pdf(path=str(files[0].with_suffix('.pdf')),print_background=True,prefer_css_page_size=True);browser.close()
  subprocess.run(['soffice','-env:UserInstallation='+(root/'profile').as_uri(),'--headless','--convert-to','pdf','--outdir',str(dst),*map(str,files[1:])],timeout=240,check=True)
  for f in files:
   require(hashes[f.name]==sha(f),'source changed')
   p=f.with_suffix('.pdf');hashes[p.name]=sha(p)
   verify_pdf(p,data)
  (dst/'data.json').write_text(json.dumps(data,ensure_ascii=False))
  (dst/'manifest.json').write_text(json.dumps(dict(source={f.name:hashes[f.name] for f in files},pdf={f.stem:hashes[f.stem+'.pdf'] for f in files}),indent=2))
  with zipfile.ZipFile(dst/'reports.zip','x',zipfile.ZIP_DEFLATED) as z:
   for k in hashes:z.write(dst/k,k)
  (dst/'sha256.json').write_text(json.dumps(hashes,indent=2))
  shutil.copytree(dst,o)
if __name__=='__main__':main(*sys.argv[1:])
