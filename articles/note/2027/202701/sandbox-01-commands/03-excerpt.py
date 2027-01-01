print(run('export A27=yes; echo $$ "$A27"; echo H27 >/tmp/example-sh; python3 -c \'import os;print("child",os.getenv("A27"))\'').stdout)
print(run('echo $$ ${A27-unset}; cat /tmp/example-sh').stdout)

