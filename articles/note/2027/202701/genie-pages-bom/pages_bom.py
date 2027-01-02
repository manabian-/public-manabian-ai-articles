"""python pages_bom.py domains/<domain_id> Yuki-Z81
標準ライブラリのみ。DATABRICKS_HOST と DATABRICKS_TOKEN を設定。
公開Pageの一覧権限が必要。同じドメインの本文に「部品 Tane-G23 数量 3、部品 Sora-N53 数量 5。」と記載。
部品の記載なしは末端扱い。深さ2集計と深さ3までの経路内循環検出。読み取り専用。
"""
import json, os, re, sys
from functools import lru_cache
from collections import Counter
from urllib.request import Request, urlopen
from urllib.parse import urlencode, urlsplit

def get(path):
    host = os.environ['DATABRICKS_HOST'].rstrip('/')
    u = urlsplit(host)
    if u.scheme!='https' or not u.hostname or u.path or u.query or u.fragment:
        raise ValueError('HTTPS ワークスペース URL を指定')
    req = Request(host+'/api/2.0/knowledge/'+path,headers={'Authorization':'Bearer '+os.environ['DATABRICKS_TOKEN']})
    with urlopen(req,timeout=30) as res:
        return json.load(res)

def expand(domain, root):
    if not re.fullmatch('domains/[A-Za-z0-9_-]+',domain):
        raise ValueError('ドメインのリソース名を指定')
    params = dict(filter=f'domain = "{domain}" AND state = "PUBLISHED"',page_size=100)
    ids = {}
    while True:
        result = get('pages?'+urlencode(params))
        for row in result.get('pages',[]):
            if row['domain']!=domain:
                continue
            name = row['display_name']
            if name in ids:
                raise ValueError('同名Page '+name)
            ids[name] = row['name']
        if not result.get('next_page_token'):
            break
        params['page_token'] = result['next_page_token']

    @lru_cache(None)
    def children(name):
        if name not in ids:
            raise ValueError('未解決 '+name)
        page = get(ids[name])
        if (page['domain'],page['state'],page['display_name'])!=(domain,'PUBLISHED',name):
            raise ValueError('Pageが変更されました '+name)
        body = page.get('body','')
        pairs = re.findall(r'部品\s+([A-Za-z0-9_.-]+)\s+数量\s+([1-9][0-9]*)[。、]',body)
        if len(pairs)!=body.count('部品') or len(dict(pairs))!=len(pairs):
            raise ValueError('部品の形式または重複を確認 '+name)
        return pairs

    totals,paths,cycles = Counter(),[],[]
    def visit(path, qty):
        for dest,n in children(path[-1]):
            route = path+[dest]
            if dest in path:
                cycles.append(route)
                continue
            if len(path)>=3:
                continue
            amount = qty*int(n)
            if len(route)==3:
                totals[dest]+=amount
                paths.append((route,amount))
            visit(route,amount)
    visit([root],1)
    return dict(paths=paths,totals=totals,cycles=cycles)

if __name__=='__main__':
    print(json.dumps(expand(*sys.argv[1:]),ensure_ascii=False,indent=2))
