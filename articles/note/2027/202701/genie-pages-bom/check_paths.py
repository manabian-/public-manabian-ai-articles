"""深さ2の経路を、部品表とは別に管理する予定経路（JSON）と比較する。
実行例 python check_paths.py domains/<domain_id> Kaze-V65 expected-paths.json
予定経路が最新であることを事前に確認する。数量や深さ1・3の妥当性は判定しない。
"""
import json
import sys
from pathlib import Path
from pages_bom import expand

def verify(result, expected):
    if not expected or any(not isinstance(row, list) or len(row) != 3 or
                           not all(isinstance(v, str) and v for v in row) for row in expected):
        raise ValueError("予定経路は [起点, 中間, 終点] のリストで指定してください")
    wanted = {tuple(row) for row in expected}
    paths = {tuple(path) for path, qty in result['paths']}
    if len(wanted) != len(expected) or len(paths) != len(result['paths']):
        raise ValueError("経路が重複しています")
    if wanted != paths:
        raise ValueError(f"経路不一致　不足 {sorted(wanted-paths)}　追加 {sorted(paths-wanted)}")
    return dict(depth_2_totals=result['totals'], cycles=result['cycles'])

if __name__ == '__main__':
    domain, root, filename = sys.argv[1:]
    expected = json.loads(Path(filename).read_text(encoding='utf-8'))
    print(json.dumps(verify(expand(domain, root), expected), ensure_ascii=False, indent=2))
