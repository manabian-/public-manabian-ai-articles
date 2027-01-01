from uuid import uuid4
from shlex import quote
from time import monotonic, sleep
from databricks.sdk.service.sandbox import SandboxState

def wait_running(api, name):
    end = monotonic() + 300
    while monotonic() < end:
        state = api.get_sandbox(name).status.state
        if state == SandboxState.SANDBOX_STATE_RUNNING:
            return
        if state == SandboxState.SANDBOX_STATE_STOPPED:
            raise RuntimeError(name)
        sleep(3)
    raise TimeoutError(name)

def create_pinned(image, digest):
    sandbox_id = "example-" + uuid4().hex[:16]
    print(sandbox_id, flush=True)
    return api.create_sandbox(
        Sandbox(spec=pinned_spec(image, digest)),
        sandbox_id=sandbox_id,
    )

box = create_pinned(image, digest)
wait_running(api, box.name)
script = 'from pathlib import Path; print(Path("/opt/image-version.txt").read_text().strip())'
result = api.execute_command_sync(
    box.name, "/bin/bash", args=["-c", "python -c " + quote(script)]
)
print(result.status, result.exit_code, result.stdout)
