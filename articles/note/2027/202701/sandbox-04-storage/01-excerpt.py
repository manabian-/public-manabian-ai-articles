from databricks.sdk.service.sandbox import EnvironmentSpec, SandboxSpec, StorageSpec

spec = SandboxSpec(
    environment=EnvironmentSpec(image_uri=f"{image}@{digest}"),
    storage=StorageSpec(persistence_enabled=True),
)
