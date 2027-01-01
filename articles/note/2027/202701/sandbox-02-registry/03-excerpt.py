from databricks.sdk import WorkspaceClient

w = WorkspaceClient()
parent = "software-artifacts/catalog.schema.example"
for v in w.software_artifacts.list_software_artifact_versions(parent):
    print(v.digest, v.tags, v.as_dict().get("image_acceleration_details"))
