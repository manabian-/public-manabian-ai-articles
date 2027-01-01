print(run('python3 -c \'x=27;print(x);open("/tmp/example-py","w").write("P27")\'').stdout)
print(run('python3 -c \'print(globals().get("x","unset"),open("/tmp/example-py").read())\'').stdout)
