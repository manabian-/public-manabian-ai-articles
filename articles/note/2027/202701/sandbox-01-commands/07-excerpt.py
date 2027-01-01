from google.protobuf.duration_pb2 import Duration
from time import sleep

result = api.execute_command_sync(
    box.name, "/bin/bash",
    args=["-c", "sleep 60 & echo $! >/tmp/example-pid; ps -p $! -o pid,comm; wait"],
    execution_timeout=Duration(seconds=1),
)
print(result.status, result.stdout)
sleep(2)
print(run('ps -p "$(cat /tmp/example-pid)" -o pid,comm,stat').stdout)
