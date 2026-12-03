import socket,sys,time,re
s=socket.socket(socket.AF_UNIX); s.connect(sys.argv[1]); s.settimeout(1)
def rd(t):
    end=time.time()+t; buf=b""
    while time.time()<end:
        try:
            d=s.recv(65536)
            if not d: break
            buf+=d
        except socket.timeout: pass
    return buf.decode(errors="replace")
def send(x): s.sendall(x.encode())
out=rd(2)
send("\n"); out=rd(3)
if "login:" in out and "Password" not in out:
    send("root\n"); out=rd(3)
    if "Password" in out: send("\n"); out=rd(3)
for cmd in sys.argv[2:]:
    send(cmd+"\n"); o=rd(8); print("$ "+cmd); print(re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]","",o)[-2500:])
