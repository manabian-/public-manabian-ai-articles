"""Validators for the fixed Japanese monthly report templates."""
import json, re, fitz
from pathlib import Path

def check(ok, message):
    if not ok:
        raise ValueError(message)

def check_source(data, reference):
    truth = json.loads(Path(reference).read_text(encoding='utf-8'))
    check(json.dumps(data, sort_keys=True)==json.dumps(truth, sort_keys=True),
          'CSV differs from approved source')

def verify_pdf(path, data):
    expected = [[str(i['id']),i['department'],'未入力' if i['yen'] is None else f"{i['yen']:,}"]
                for i in data['items']]
    missing = sum(i['yen'] is None for i in data['items'])
    total = sum(i['yen'] or 0 for i in data['items'])
    label = '暫定合計' if missing else '合計'
    rows = []
    with fitz.open(path) as doc:
        check(len(doc)>0,'empty PDF')
        text = ''.join(''.join(page.get_text() for page in doc).split())
        check(data['month'] in text and '月次売上報告' in text and '検証用の架空データ' in text, 'missing labels')
        check(('暫定合計' in text)==bool(missing),'provisional status')
        check(f'{label}{total:,}円全{len(expected)}行未入力{missing}件' in text or
              f'{label}（円）{total:,}全行数{len(expected)}未入力件数{missing}月次売上報告' in text, 'summary')
        for pg in doc:
            words = pg.get_text('words')
            headers = [w for w in words if w[4]=='番号']
            if not headers:
                continue
            check(len(headers)==1,'repeated header')
            start = headers[0][1]
            bands = []
            for w in sorted(words,key=lambda t:t[1]):
                if w[1]<=start+3:
                    continue
                if not bands or w[1]-bands[-1][0][1]>=3:
                    bands.append([])
                bands[-1].append(w)
            for band in bands:
                line = [w[4] for w in sorted(band)]
                if pg.rect.width>pg.rect.height and band[0][0]>pg.rect.width*.87 and band[0][1]>pg.rect.height*.88 and line==[str(pg.number+1)]:
                    continue
                if line[0]=='注記':
                    break
                check(len(line)>=3 and line[0].isdigit(),'unrecognized detail row')
                rows.append([line[0],''.join(line[1:-1]),line[-1]])
    check(rows==expected,'detail mismatch')
    return len(rows)
