from pathlib import Path
import duckdb
import polars as pl

print(Path("/opt/image-version.txt").read_text().strip())
print(duckdb.__version__, pl.__version__,
      duckdb.sql("SELECT sum(i) FROM range(1,4) t(i)").fetchone()[0],
      pl.Series([1, 2, 3]).sum())
