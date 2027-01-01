api.delete_sandbox(box.name)
print("deleted", not any(x.name == box.name for x in api.list_sandboxes()))
