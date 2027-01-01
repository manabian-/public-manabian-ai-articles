from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sandbox import Sandbox, SandboxSpec
from databricks.sdk.service.sandbox import SandboxState
from time import monotonic, sleep
from uuid import uuid4

api = WorkspaceClient().sandbox
sandbox_id = "example-" + uuid4().hex[:16]
print(sandbox_id, flush=True)
box = api.create_sandbox(
    Sandbox(spec=SandboxSpec()),
    sandbox_id=sandbox_id,
)
print("create", box.status.state.value)
deadline = monotonic() + 300
while monotonic() < deadline:
    state = api.get_sandbox(box.name).status.state
    print("get", state.value)
    if state == SandboxState.SANDBOX_STATE_RUNNING:
        break
    if state == SandboxState.SANDBOX_STATE_STOPPED:
        raise RuntimeError(box.name)
    sleep(3)
else:
    raise TimeoutError(box.name)
