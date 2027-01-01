artifacts = w.software_artifacts
parent = "schemas/catalog.schema"
name = "software-artifacts/catalog.schema.example"
visible = any(x.name == name for x in artifacts.list_software_artifacts(parent))
print(visible)
detail = artifacts.get_software_artifact(name)
