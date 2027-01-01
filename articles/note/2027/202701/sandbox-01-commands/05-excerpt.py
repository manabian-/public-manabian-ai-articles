from io import BytesIO

data = "検証用データ\n".encode()
path = "/tmp/example.txt"
api.upload_file(box.name, BytesIO(data), path)
print(run("cat " + path).stdout == data.decode())
print(api.download_file(box.name, path).contents.read() == data)
