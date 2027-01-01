def run(command):
    return api.execute_command_sync(
        box.name, "/bin/bash", args=["-c", command]
    )

ok = run("""pwd; whoami; python3 -V; python3 -c "print(2+3)" """)
print(ok.status, ok.exit_code, ok.stdout)
ng = run("echo ok; echo test >&2; exit 7")
print(ng.status, ng.exit_code, ng.stdout, ng.stderr, ng.truncated)
