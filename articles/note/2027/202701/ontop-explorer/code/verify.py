"""Replay the small fixture in memory. No Databricks credentials required."""
from pathlib import Path
import duckdb

root = Path(__file__).parent
db = duckdb.connect(":memory:")
ddl = (root / "setup.sql").read_text()
db.execute(ddl[ddl.index("CREATE TABLE expenses"):].replace(" USING DELTA", ""))
sql = (root / "c1-generated.sql").read_text().replace("`", '"')


def check(statement, expected):
    rows = sorted(db.execute(statement).fetchall())
    print(rows)
    if rows != sorted(expected):
        raise ValueError(f"Expected {expected}")


check(sql, [("W1",), ("W2",)])
check(sql.replace("'C1'", "'C2'"), [("W3",)])
check(sql.replace("'C1'", "'C999'"), [])
check("SELECT part, assembly, wo FROM impacts WHERE ecn='C1'",
      [("P1", "S1", "W1"), ("P2", "S1", "W1"), ("P2", "S2", "W2")])
check("SELECT eid, decision, reason FROM decisions",
      [("E104", "HOLD", "director required"), ("E105", "CLEAR", "at or below limit"),
       ("E106", "CLEAR", "director signed"), ("E107", "HOLD", "director required"),
       ("E108", "REVIEW", "missing or invalid input")])

# Deliberately modify only the joined snapshot, not the original inputs.
db.execute("INSERT INTO impacts VALUES ('A','C3','P1','S4','W4')")
check(sql, [("W1",), ("W2",), ("W4",)])
check("SELECT DISTINCT wo FROM impacts WHERE ecn='C1'", [("W1",), ("W2",)])

# Control: add the same facts to the sources and rebuild the snapshot.
db.execute("INSERT INTO plm VALUES ('A','C3','P1')")
db.execute("INSERT INTO erp VALUES ('A','P1','S4')")
db.execute("INSERT INTO mes VALUES ('A','S4','W4')")
db.execute("DROP TABLE impacts")
db.execute(ddl[ddl.index("CREATE TABLE impacts"):].replace(" USING DELTA", ""))
check(sql, [("W1",), ("W2",), ("W4",)])
check("SELECT DISTINCT wo FROM impacts WHERE ecn='C1'", [("W1",), ("W2",), ("W4",)])

# A role must be configured even at or below the threshold.
rebuild = ddl[ddl.index("CREATE TABLE decisions"):ddl.index("CREATE TABLE plm")]
for role in (None, "", "   "):
    db.execute("UPDATE policies SET required_role = ?", [role])
    db.execute("DROP TABLE decisions")
    db.execute(rebuild.replace(" USING DELTA", ""))
    check("SELECT team, eid, decision, reason FROM decisions",
          [("A", f"E{i}", "REVIEW", "missing or invalid input") for i in range(104, 109)])
