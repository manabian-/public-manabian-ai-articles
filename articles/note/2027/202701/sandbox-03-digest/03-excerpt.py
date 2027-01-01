def pinned_spec(image, digest):
    return SandboxSpec(
        environment=EnvironmentSpec(image_uri=f"{image}@{digest}")
    )
