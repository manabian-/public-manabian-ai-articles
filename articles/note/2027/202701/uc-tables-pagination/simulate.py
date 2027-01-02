from unittest.mock import Mock, patch
from reproduce import http, scan

# 通信部分だけを、空ページと次の1件に置き換える。
with patch.object(http, "get") as get:
    first = Mock(status_code=200, ok=True)
    first.json.return_value = {"tables": [], "next_page_token": "dummy"}
    last = Mock(status_code=200, ok=True)
    last.json.return_value = {"tables": [{"name": "t05"}]}
    get.side_effect = [first, last]
    print(scan(2), get.call_count)
    print(get.call_args.kwargs["params"].get("page_token") == "dummy")
