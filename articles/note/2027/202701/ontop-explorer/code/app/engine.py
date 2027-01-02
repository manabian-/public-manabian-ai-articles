"""One Ontop engine per worker, accessed under the HTTP layer's lock."""

from contextlib import closing
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import tempfile, os, re
import jpype
import jdk4py

J = jpype.JClass


class Invalid(ValueError):
    pass


def start():
    if jpype.isJVMStarted():
        return
    root = Path(tempfile.mkdtemp(prefix="ontop-"))
    bundle = root / "libs.zip"
    with bundle.open("wb") as out:
        for f in sorted(Path("runtime").glob("lib*.bin")):
            out.write(f.read_bytes())
    if (
        sha256(bundle.read_bytes()).hexdigest()
        != Path("runtime/checksum").read_text().strip()
    ):
        raise RuntimeError("runtime integrity")
    with ZipFile(bundle) as z:
        z.extractall(root)
    jpype.startJVM(
        str(jdk4py.JAVA_HOME / "lib/server/libjvm.so"),
        "-Xmx1100m",
        "-Xss2m",
        "--add-opens=java.base/java.nio=ALL-UNNAMED",
        "-Dlogback.configurationFile=" + str(Path("logback.xml").resolve()),
        classpath=[str(root / "*")],
        convertStrings=True,
    )


def checked(query):
    if len(query.encode()) > 4096 or query.count("{") > 10 or query.count("(") > 20:
        raise Invalid("クエリが長すぎます。")
    try:
        parsed = J("org.eclipse.rdf4j.query.parser.sparql.SPARQLParser")().parseQuery(
            query, None
        )
    except Exception:
        raise Invalid("SPARQL の構文を確認してください。") from None
    if (
        parsed.getClass().getSimpleName() != "ParsedTupleQuery"
        or parsed.getDataset() is not None
    ):
        raise Invalid("データセット指定のない SELECT のみ実行できます。")
    node = parsed.getTupleExpr()
    if node.getClass().getSimpleName() == "QueryRoot":
        node = node.getArg()
    if node.getClass().getSimpleName() == "Slice":
        if node.getOffset() > 1000 or node.getLimit() > 100:
            raise Invalid("LIMIT は100以下、OFFSET は1000以下です。")
        if node.getLimit() < 0:
            query += "\nLIMIT 100"
    else:
        query += "\nLIMIT 100"
    patterns = []
    variable_predicates = 0

    def visit(n):
        nonlocal variable_predicates
        name = n.getClass().getSimpleName()
        if name == "StatementPattern":
            if n.getContextVar() is not None:
                raise Invalid("GRAPH は使用できません。")
            patterns.append(set(n.getBindingNames()))
            if not n.getPredicateVar().hasValue():
                variable_predicates += 1
        elif name in ("QueryRoot", "Slice", "Distinct", "Projection"):
            visit(n.getArg())
        elif name == "Order":
            for el in n.getElements():
                visit(el.getExpr())
            visit(n.getArg())
        elif name == "Filter":
            visit(n.getCondition())
            visit(n.getArg())
        elif name in ("Join", "Compare", "And", "Or"):
            visit(n.getLeftArg())
            visit(n.getRightArg())
        elif name not in ("Var", "ValueConstant"):
            raise Invalid(
                "未対応の SPARQL 演算です。基本グラフパターンと比較条件を使ってください。"
            )

    visit(parsed.getTupleExpr())
    if not 1 <= len(patterns) <= 6:
        raise Invalid("トリプルパターンは1〜6個までです。")
    if variable_predicates > 1:
        raise Invalid("変数の述語は1つまでです。")
    connected = patterns.pop()
    while patterns:
        for i, variables in enumerate(patterns):
            if variables & connected:
                connected.update(patterns.pop(i))
                break
        else:
            raise Invalid("トリプル間で変数を共有してください。")
    return query


def native(tree):
    node = tree.getRootNode()
    if hasattr(node, "getNativeQueryString"):
        return [node.getNativeQueryString()]
    return [s for child in tree.getChildren() for s in native(child)]


def term(v):
    if v is None:
        return None
    if hasattr(v, "getIRI"):
        return {"type": "uri", "value": v.getValue()}
    if hasattr(v.getType(), "getIRI"):
        return {
            "type": "literal",
            "value": v.getValue(),
            "datatype": str(v.getType().getIRI()).strip("<>"),
        }
    return {"type": "bnode", "value": v.getValue()}


class Engine:
    def __init__(self):
        self.pool = None
        self.identity = None

    def close(self):
        pool, self.pool = self.pool, None
        if pool:
            pool.close()

    def connect(self, host, token, proxy=""):
        wh = os.environ["WAREHOUSE_ID"]
        if not re.fullmatch(r"[a-zA-Z0-9.-]+", host) or not re.fullmatch(
            "[a-f0-9]{16}", wh
        ):
            raise RuntimeError("connection parameters")
        key = sha256(token.encode()).digest()
        if self.pool and self.identity == key:
            return
        self.close()
        url = (
            f"jdbc:databricks://{host}:443/demo;transportMode=http;ssl=1;httpPath=/sql/1.0/warehouses/{wh};ConnCatalog=ontop_explorer;ConnSchema=demo;AuthMech=3;UseNativeQuery=1;EnableQueryResultDownload=0;EnableTelemetry=0;SocketTimeout=75"
            + proxy
        )
        self.cfg = (
            J("it.unibz.inf.ontop.injection.OntopSQLOWLAPIConfiguration")
            .defaultBuilder()
            .nativeOntopMappingFile("graph.obda")
            .jdbcUrl(url)
            .jdbcDriver("com.databricks.client.jdbc.Driver")
            .jdbcUser("token")
            .jdbcPassword(token)
            .build()
        )
        self.pool = self.cfg.loadQueryEngine()
        self.pool.connect()
        self.identity = key

    def query(self, text, sql_only):
        q = self.cfg.getKGQueryFactory().createSelectQuery(text)
        with (
            closing(self.pool.getConnection()) as con,
            closing(con.createStatement()) as st,
        ):
            st.setQueryTimeout(60)
            tree = st.getExecutableQuery(
                q, J("com.google.common.collect.ImmutableMultimap").of()
            ).getTree()
            result = {
                "query": text,
                "sql": native(tree),
                "executed": not sql_only,
                "columns": [],
                "rows": [],
            }
            if sql_only:
                return result
            with closing(st.execute(q)) as rs:
                cols = list(rs.getSignature())
                result["columns"] = cols
                while rs.hasNext() and len(result["rows"]) < 100:
                    row = rs.next()
                    result["rows"].append({k: term(row.getConstant(k)) for k in cols})
            return result
