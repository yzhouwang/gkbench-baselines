"""Detach one run. For hosted mode the credential travels in an anonymous pipe."""
from pathlib import Path
import os, sys, subprocess, time
os.umask(0o077)
mode=sys.argv[1]
assert mode in ('run','practice')
credential=sys.stdin.buffer.read().strip() if mode=='run' else b''
assert mode=='practice' or credential
with open(mode+'.log','ab') as log:
    p=subprocess.Popen(['bash','station.sh',mode], stdin=subprocess.PIPE,stdout=log,stderr=subprocess.STDOUT,start_new_session=True,close_fds=True)
    p.stdin.write(credential)
    p.stdin.close()
    print(mode,p.pid)
