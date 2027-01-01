"""認証済み api と SandboxSpec を渡す例。名前一致時に終了時の削除を試みます。失敗時は残存を確認してください。"""
from contextlib import contextmanager
from time import monotonic, sleep
from uuid import uuid4
from databricks.sdk.service.sandbox import Sandbox, SandboxState

@contextmanager
def temporary_box(api, spec):
    sandbox_id = "example-" + uuid4().hex[:16]
    print("requested", sandbox_id, flush=True)
    created = api.create_sandbox(Sandbox(spec=spec), sandbox_id=sandbox_id)
    name = created.name
    if name != "sandboxes/" + sandbox_id:
        raise RuntimeError("返却名を確認してください", sandbox_id, name)
    try:
        end = monotonic() + 300
        while monotonic() < end:
            state = api.get_sandbox(name).status.state
            if state == SandboxState.SANDBOX_STATE_RUNNING:
                yield created
                return
            if state == SandboxState.SANDBOX_STATE_STOPPED:
                raise RuntimeError(name)
            sleep(3)
        raise TimeoutError(name)
    finally:
        api.delete_sandbox(name)
        if any(item.name == name for item in api.list_sandboxes()):
            raise RuntimeError("削除状態を再確認してください", name)

# 使用例（終了すると削除されるため必要なデータは with 内で退避）
# with temporary_box(api, spec) as box:
#     print(api.execute_command_sync(box.name, "/bin/bash", args=["-c", "pwd"]).stdout)
# 作成応答未取得時は表示した ID から状態と所有者を確認。既存資産は自動削除しません。
