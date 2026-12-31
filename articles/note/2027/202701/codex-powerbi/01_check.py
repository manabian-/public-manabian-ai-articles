"""Azure CLI で認証後に実行。requests が必要。ワークスペースは件数のみ表示。"""

import subprocess as sp, json, requests, re


def az(*args):
    p = sp.run(["az", "account", *args, "-o", "json"], capture_output=True, text=True)
    if p.returncode:
        print(
            "Azure CLI error",
            re.findall(
                r"AADSTS\d+|SSLError|ProxyError|ConnectionError|[45]\d\d Client Error",
                p.stderr,
            )
            or "command failed",
        )
        return
    return json.loads(p.stdout)


tenant = az("show", "--query", "{tenantId:tenantId,tenantName:tenantDisplayName}")
if not tenant:
    raise SystemExit(1)
print("テナント取得成功")


def fetch(name, url, resource, key):
    print(name)
    credential = az(
        "get-access-token", "--resource", resource, "--query", "accessToken"
    )
    if not credential:
        return False
    params = {} if name == "Fabric" else {"$top": 1000, "$skip": 0}
    rows = []
    while True:
        try:
            r = requests.get(
                url,
                params=params,
                headers={"Authorization": "Bearer " + credential},
                timeout=30,
                allow_redirects=False,
            )
        except requests.RequestException as e:
            print(type(e).__name__)
            return False
        print("HTTP", r.status_code)
        if r.status_code != 200:
            try:
                data = r.json()
                code = data.get("errorCode") or data.get("error", {}).get("code")
                if isinstance(code, str) and re.fullmatch("[a-zA-Z0-9_.-]{1,90}", code):
                    print(code)
            except Exception:
                pass
            return False
        data = r.json()
        page = data["value"]
        rows.extend([[w[key], w["id"], w.get("type")] for w in page])
        if name == "Fabric":
            if not data.get("continuationToken"):
                break
            params = {"continuationToken": data["continuationToken"]}
        elif len(page) < 1000:
            break
        else:
            params["$skip"] += len(page)
    print(len(rows), "件")
    return True


a = fetch(
    "Fabric",
    "https://api.fabric.microsoft.com/v1/workspaces",
    "https://api.fabric.microsoft.com",
    "displayName",
)
b = fetch(
    "Power BI",
    "https://api.powerbi.com/v1.0/myorg/groups",
    "https://analysis.windows.net/powerbi/api",
    "name",
)
raise SystemExit(int(not (a and b)))
