"""Python 3. HTML変換の該当処理のみを抜き出した再現例。外部依存なし。"""
from html import escape
import re

def before(raw):
    text = escape(raw)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    return text


def after(raw):
    text = escape(raw)
    # Protect inline code before pairing emphasis markers across text spans.
    spans = re.split(r"(`[^`\n]+`)", text)
    markers = []
    for i in range(0, len(spans), 2):
        markers.extend((i, m.start()) for m in re.finditer(r"\*\*", spans[i]))
    for n in reversed(range(len(markers) // 2 * 2)):
        i, pos = markers[n]
        tag = "</strong>" if n % 2 else "<strong>"
        spans[i] = spans[i][:pos] + tag + spans[i][pos + 2:]
    for i in range(1, len(spans), 2):
        spans[i] = "<code>" + spans[i][1:-1] + "</code>"
    text = "".join(spans)
    return text


pairs=[('`a ** b ** c` と **強調**','<code>a ** b ** c</code> と <strong>強調</strong>'),('**`x`を使う**','<strong><code>x</code>を使う</strong>'),('`x ** 2` と `y ** 2`','<code>x ** 2</code> と <code>y ** 2</code>'),('`**kwargs`','<code>**kwargs</code>'),('**式 `x ** 2`**','<strong>式 <code>x ** 2</code></strong>')]
for convert, expected in [(before, 12), (after, 30)]:
    # 元の出力処理と同様、変換済みの要素を表示用とコピー用に使う。
    parts = [f"<{tag}>{convert(raw)}</{tag}>" for raw, _ in pairs for tag in ("p","h2","h3")]
    body = "\n".join(parts)
    page = f"<article>{body}</article><template>{body}</template>"
    total = sum(page.count(f"<{tag}>{want}</{tag}>") for _, want in pairs for tag in ("p","h2","h3"))
    print(convert.__name__, total, "/ 30", convert(pairs[2][0]))
    assert total == expected
