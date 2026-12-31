"""01-execute.py と同じ環境で実行。"""

import runpy
import os
import json

execute = runpy.run_path("01-execute.py")["execute"]
for name, sql, options in [
    ("g_async_bad", "SELEC 1", {"wait_timeout": "0s"}),
    ("h_empty_aggregate", "SELECT COUNT(*), SUM(id) FROM range(100) WHERE id < 0", {}),
]:
    print(
        json.dumps(
            dict(
                test_name=name,
                **execute(sql, os.environ["DATABRICKS_WAREHOUSE_ID"], options),
            )
        )
    )
