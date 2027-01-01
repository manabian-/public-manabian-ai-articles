import os
from databricks.sdk import WorkspaceClient

w = WorkspaceClient()
app = w.apps.get(os.environ["APP_NAME"])
print(app.compute_status.state, app.app_status.state)
# ブラウザーで同じチャットに次の2通を順番に送ります。
# My test code is Cedar729. Reply only OK.
# What was my test code?
