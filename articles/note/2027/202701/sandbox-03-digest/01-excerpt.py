from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sandbox import EnvironmentSpec, Sandbox, SandboxSpec

api = WorkspaceClient().sandbox
image = "catalog.schema.example"
spec = SandboxSpec(environment=EnvironmentSpec(image_uri=image + ":demo"))
box = api.create_sandbox(Sandbox(spec=spec), sandbox_id="example-tag-01")
