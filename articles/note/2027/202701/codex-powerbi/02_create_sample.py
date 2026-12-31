"""検証コードを配布用に再構成した例。配布版は実環境で未実行。
Python 3、requests、Azure CLI を用意し、作業用ディレクトリで
az login --use-device-code --allow-no-subscriptions を実行する。
環境変数 TENANT_ID と WORKSPACE_ID に検証用の値を設定する。
通常はモデルを新規作成・更新し、レポートを作成する。
--resume-model ID は作成済みのサンプルモデルを読み取り、レポートだけ作成する。
操作 ID と項目 ID は手元で保管し、出力をそのまま公開しない。失敗時も項目は残る。
"""

import argparse
import math
import re
import subprocess as sp, requests, json, base64, time
import os, uuid

if __name__ != "__main__":
    raise SystemExit()
parser = argparse.ArgumentParser()
parser.add_argument("--resume-model", type=uuid.UUID, help="作成済みサンプルのモデル ID")
resume = parser.parse_args().resume_model

ws = str(uuid.UUID(os.environ["WORKSPACE_ID"]))
tenant = str(uuid.UUID(os.environ["TENANT_ID"]))
if (
    sp.check_output(
        ["az", "account", "show", "--query", "tenantId", "-o", "tsv"], text=True
    ).strip()
    != tenant
):
    raise SystemExit("テナントを確認してください")
fab = "https://api.fabric.microsoft.com/v1/"
pbi = "https://api.powerbi.com/v1.0/myorg/groups/" + ws + "/"
base = fab + "workspaces/" + ws + "/"


def error_code(data):
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except ValueError:
            return "不明"
    if isinstance(data, dict):
        error = data.get("error") or data
        if isinstance(error, dict):
            code = error.get("errorCode") or error.get("code")
            if isinstance(code, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,90}", code):
                return code
    return "不明"


def req(path="", body=None, *, stage="項目の確認"):
    url = path if path.startswith("https:") else base + path
    if not url.startswith((fab, pbi)):
        raise ValueError("送信先を確認してください")
    resource = (
        "https://api.fabric.microsoft.com"
        if url.startswith(fab)
        else "https://analysis.windows.net/powerbi/api"
    )
    auth = sp.check_output(
        [
            "az",
            "account",
            "get-access-token",
            "--resource",
            resource,
            "--query",
            "accessToken",
            "-o",
            "tsv",
        ],
        text=True,
    ).strip()
    try:
        r = requests.request(
            "GET" if body is None else "POST",
            url,
            headers={"Authorization": "Bearer " + auth},
            json=body,
            timeout=60,
            allow_redirects=False,
        )
    except requests.RequestException:
        raise SystemExit(f"{stage} 通信エラー。再送前に処理状態を確認してください") from None
    print(stage, "HTTP", r.status_code, flush=True)
    if not 200 <= r.status_code < 300:
        try:
            code = error_code(r.json())
        except ValueError:
            code = "不明"
        raise SystemExit(f"{stage} エラーコード {code}")
    return r


def create(path, name, files):
    parts = [
        dict(
            path=k,
            payload=base64.b64encode(
                json.dumps(v, ensure_ascii=False).encode()
            ).decode(),
            payloadType="InlineBase64",
        )
        for k, v in files.items()
    ]
    stage = "モデル作成" if path == "semanticModels" else "レポート作成"
    r = req(path, dict(displayName=name, definition=dict(parts=parts)), stage=stage)
    if r.status_code == 202:
        operation_id = r.headers["x-ms-operation-id"]
        print("操作 ID", operation_id, flush=True)
        op = fab + "operations/" + operation_id

        for i in range(40):
            delay = r.headers.get("Retry-After", "")
            time.sleep(int(delay) if delay.isdecimal() else 3)
            r = req(op, stage=stage + "の状態照会")
            d = r.json()
            if d["status"] == "Succeeded":
                break
            if d["status"] == "Failed":
                raise SystemExit(f"{stage} Failed エラーコード {error_code(d)}")
        else:
            raise SystemExit(
                "処理中の可能性があります。再作成前に状態を確認してください"
            )
        r = req(op + "/result", stage=stage + "の結果取得")
    item = r.json()
    print("作成完了", path, item["id"], flush=True)

    return item["id"]


name = "売上ダッシュボード（架空データ）"
modelname = "売上サンプル 2025（架空データ）"
action = f"モデル {resume} にレポートのみ作成" if resume else "モデルとレポートを新規作成"
print("対象", ws, action)
if input("続行する場合は CREATE と入力してください ") != "CREATE":
    raise SystemExit()
items = req("items").json()
if items.get("continuationToken") or any(
    i["displayName"] == name or (not resume and i["displayName"] == modelname)
    for i in items["value"]
):
    raise SystemExit("同名の項目または未確認のページがあります")
cols = ["月", "商品", "地域", "売上", "目標", "粗利"]
rows = []
for i, b in enumerate([96, 102, 123, 109, 119, 127, 136, 124, 146, 151, 164, 186]):
    for j, p in enumerate(["コーヒー", "紅茶", "焼き菓子"]):
        for k, region in enumerate(["関東", "関西", "中部", "九州"]):
            sales = (
                b * (5 - j) * (6 - k) + ((i * 7 + j * 11 + k * 13) % 19) * 17
            ) * 100
            rows.append(
                [
                    f"{i + 1:02}月",
                    p,
                    region,
                    sales,
                    (105 + 5 * i) * (5 - j) * (6 - k) * 100,
                    round(sales * (31 + j * 5 - k) / 100),
                ]
            )
print([sum(x[n] for x in rows) for n in (3, 4, 5)])
m = (
    "#table(type table ["
    + ", ".join(c + " = " + ("text" if n < 3 else "number") for n, c in enumerate(cols))
    + "], "
    + json.dumps(rows, ensure_ascii=False).replace("[", "{").replace("]", "}")
    + ")"
)
table = dict(
    name="Sales",
    columns=[
        dict(
            name=c,
            sourceColumn=c,
            dataType="string" if n < 3 else "int64",
            summarizeBy="none" if n < 3 else "sum",
        )
        for n, c in enumerate(cols)
    ],
    measures=[
        dict(name=c, expression=e, formatString=f)
        for c, e, f in [
            ("売上額", "SUM(Sales[売上])", "#,0"),
            ("売上目標", "SUM(Sales[目標])", "#,0"),
            ("粗利額", "SUM(Sales[粗利])", "#,0"),
            ("達成率", "DIVIDE([売上額],[売上目標])", "0.0%"),
        ]
    ],
    partitions=[dict(name="Sales", mode="import", source=dict(type="m", expression=m))],
)
bim = dict(
    name="SalesSample",
    compatibilityLevel=1600,
    model=dict(
        culture="ja-JP", defaultPowerBIDataSourceVersion="powerBI_V3", tables=[table]
    ),
)
if resume:
    mid = str(resume)
    model = req("semanticModels/" + mid).json()
    if model["id"] != mid or model["displayName"] != modelname:
        raise SystemExit("サンプルモデルを確認できません")
else:
    mid = create(
        "semanticModels",
        modelname,
        {"definition.pbism": {"version": "1.0", "settings": {}}, "model.bim": bim},
    )
    refreshes = pbi + "datasets/" + mid + "/refreshes"
    refresh = req(refreshes, {"notifyOption": "NoNotification"}, stage="データ更新")
    request_id = refresh.headers.get("x-ms-request-id")
    if not request_id:
        raise SystemExit("更新要求 ID がありません。更新履歴を確認してください")
    print("更新要求 ID", request_id, flush=True)
    for _ in range(60):
        time.sleep(5)
        history = req(refreshes + "?$top=10", stage="更新履歴の確認").json()["value"]
        history = [h for h in history if h.get("requestId") == request_id]
        if history and history[0]["status"] == "Completed":
            break
        if history and history[0]["status"] == "Failed":
            code = error_code(history[0].get("serviceExceptionJson"))
            raise SystemExit(f"更新失敗 エラーコード {code}")
    else:
        raise SystemExit("更新完了を確認できません")

url = pbi + "datasets/" + mid
data = req(
    url + "/executeQueries",
    {
        "queries": [
            {
                "query": 'EVALUATE ROW("Rows",COUNTROWS(Sales),"Sales",[売上額],"Target",[売上目標],"Margin",[粗利額],"Ratio",[達成率])'
            }
        ]
    },
    stage="DAX クエリ",
).json()
if data.get("error") or not data.get("results"):
    raise SystemExit(f"DAX クエリ失敗 エラーコード {error_code(data)}")
result = data["results"][0]
if result.get("error") or not result.get("tables"):
    raise SystemExit(f"DAX クエリ失敗 エラーコード {error_code(result)}")
table_result = result["tables"][0]
if table_result.get("error"):
    raise SystemExit(f"DAX クエリ失敗 エラーコード {error_code(table_result)}")
actual = table_result.get("rows", [])
expected = {"[Rows]": 144, "[Sales]": 36387500, "[Target]": 34344000, "[Margin]": 12366388}
if (
    len(actual) != 1
    or any(actual[0].get(k) != v for k, v in expected.items())
    or not math.isclose(actual[0].get("[Ratio]", 0), 36387500 / 34344000)
):
    raise SystemExit("集計値がサンプルと一致しないためレポート作成を中止します")

print("集計値を確認", {k: actual[0][k] for k in expected}, actual[0]["[Ratio]"])
root = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"


def schema(t, v="1.0.0"):
    return {"$schema": root + t + "/" + v + "/schema.json"}


pg = uuid.uuid4().hex[:20]
folder = "definition/pages/" + pg + "/"
files = {
    "definition.pbir": {
        "$schema": (
            "https://developer.microsoft.com/json-schemas/fabric/item/report/"
            "definitionProperties/1.0.0/schema.json"
        ),
        "version": "4.0",
        "datasetReference": {
            "byConnection": {
                "connectionString": "semanticmodelid=" + mid,
                "pbiServiceModelId": None,
                "pbiModelVirtualServerName": "sobe_wowvirtualserver",
                "pbiModelDatabaseName": mid,
                "name": "EntityDataSource",
                "connectionType": "pbiServiceXmlaStyleLive",
            }
        },
    },
    "definition/version.json": {**schema("versionMetadata"), "version": "2.0.0"},
    "definition/report.json": {
        **schema("report", "2.0.0"),
        "themeCollection": {
            "baseTheme": {
                "name": "CY24SU10",
                "reportVersionAtImport": "5.59",
                "type": "SharedResources",
            }
        },
    },
    "definition/pages/pages.json": {
        **schema("pagesMetadata"),
        "pageOrder": [pg],
        "activePageName": pg,
    },
    folder + "page.json": {
        **schema("page", "1.3.0"),
        "name": pg,
        "displayName": "2025年 売上分析",
        "displayOption": "FitToPage",
        "height": 800,
        "width": 1280,
    },
}


def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def color(v):
    return {"solid": {"color": lit("'" + v + "'")}}


def field(c):
    t = "Column" if c in ["商品", "地域", "月"] else "Measure"
    return dict(
        field={t: dict(Expression={"SourceRef": {"Entity": "Sales"}}, Property=c)},
        queryRef="Sales." + c,
        nativeQueryRef=c,
    )


def visual(t, x, y, w, h, title, roles):
    i = len(files)
    vid = f"{i:020x}"
    v = {"visualType": t}
    style = {
        "background": [
            {
                "properties": {
                    "show": lit("true"),
                    "color": color("#F3F7FA"),
                    "transparency": lit("0D"),
                }
            }
        ]
    }
    if roles:
        v["query"] = {
            "queryState": {
                k: {"projections": [field(c) for c in cs]} for k, cs in roles.items()
            }
        }
        style["title"] = [
            {
                "properties": dict(
                    show=lit("true"),
                    text=lit("'" + title + "'"),
                    fontColor=color("#143656"),
                    fontSize=lit("14D"),
                )
            }
        ]
        if "Category" in roles:
            c = roles["Category"][0]
            v["query"]["sortDefinition"] = {
                "sort": [
                    {
                        "field": field(c if c == "月" else "売上額")["field"],
                        "direction": "Ascending" if c == "月" else "Descending",
                    }
                ]
            }
    else:
        style["background"][0]["properties"]["color"] = color("#10334B")
        v["objects"] = {
            "general": [
                {
                    "properties": {
                        "paragraphs": [
                            {
                                "textRuns": [
                                    {
                                        "value": title,
                                        "textStyle": {
                                            "fontSize": "22pt",
                                            "fontWeight": "bold",
                                            "color": "#FFFFFF",
                                        },
                                    },
                                    {
                                        "value": "      2025年  1–12月    /    架空データ    /    単位  円",
                                        "textStyle": {
                                            "fontSize": "13pt",
                                            "color": "#94E7DA",
                                        },
                                    },
                                ]
                            }
                        ]
                    }
                }
            ]
        }
    v["visualContainerObjects"] = style
    files[folder + "visuals/" + vid + "/visual.json"] = {
        **schema("visualContainer", "2.1.0"),
        "name": vid,
        "position": dict(x=x, y=y, width=w, height=h, z=i, tabOrder=i),
        "visual": v,
    }


visual("textbox", 20, 16, 1240, 66, "CAFE    |    売上ダッシュボード", {})
for i, c in enumerate(["売上額", "売上目標", "達成率", "粗利額"]):
    visual("card", 20 + i * 314, 96, 298, 124, c, {"Values": [c]})
visual(
    "lineChart",
    20,
    236,
    1240,
    284,
    "月別の売上と目標",
    {"Category": ["月"], "Y": ["売上額", "売上目標"]},
)
for i, c in enumerate(["商品", "地域"]):
    visual(
        "clusteredBarChart",
        20 + i * 628,
        536,
        612,
        246,
        c + "別の売上",
        {"Category": [c], "Y": ["売上額"]},
    )

rid = create("reports", name, files)
url = pbi + "reports/" + rid
if req(url).json()["datasetId"] != mid:
    raise SystemExit("接続先不一致")
print([p["displayName"] for p in req(url + "/pages").json()["value"]])
