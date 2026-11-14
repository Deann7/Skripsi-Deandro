import socket, threading, time, struct, json, sys
N=int(sys.argv[1]); port=38492; packets=[]; stop=False
# AF_PACKET in this isolated network namespace; timestamp each SCTP DATA/SACK.
raw=socket.socket(socket.AF_PACKET,socket.SOCK_RAW,socket.htons(3)); raw.bind(('lo',0)); raw.settimeout(.1)
def capture():
 while not stop:
  try: frame,addr=raw.recvfrom(65535)
  except socket.timeout: continue
  except OSError: break
  now=time.monotonic_ns()
  if len(frame)<14+20+12 or frame[12:14]!=b'\x08\x00': continue
  ip=frame[14:]
  ihl=(ip[0]&15)*4
  if ip[9]!=132 or len(ip)<ihl+16: continue
  src=socket.inet_ntoa(ip[12:16]); dst=socket.inet_ntoa(ip[16:20]); sctp=ip[ihl:]
  sport,dport=struct.unpack('!HH',sctp[:4]); off=12
  while off+4<=len(sctp):
   typ,flags,ln=struct.unpack('!BBH',sctp[off:off+4])
   if ln<4 or off+ln>len(sctp): break
   if typ==0 and ln>=16: packets.append({'t':now,'kind':'DATA','src':src,'dst':dst,'sport':sport,'dport':dport,'tsn':struct.unpack('!I',sctp[off+4:off+8])[0],'dir':addr[2]})
   elif typ==3 and ln>=16: packets.append({'t':now,'kind':'SACK','src':src,'dst':dst,'sport':sport,'dport':dport,'cum_ack':struct.unpack('!I',sctp[off+4:off+8])[0],'dir':addr[2]})
   off += (ln+3)&~3
th=threading.Thread(target=capture,daemon=True); th.start()
received=[]
ls=socket.socket(socket.AF_INET,socket.SOCK_STREAM,socket.IPPROTO_SCTP); ls.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1); ls.bind(('127.0.0.1',port)); ls.listen(1); ls.settimeout(5)
def server():
 for i in range(N):
  c,_=ls.accept(); c.settimeout(3); d=c.recv(32); received.append((i,time.monotonic_ns(),len(d))); c.close()
st=threading.Thread(target=server,daemon=True); st.start()
for i in range(N):
 c=socket.socket(socket.AF_INET,socket.SOCK_STREAM,socket.IPPROTO_SCTP); c.settimeout(3); c.connect(('127.0.0.1',port)); t=time.monotonic_ns(); c.sendall(b'x'); time.sleep(.4); c.close(); time.sleep(.35)
st.join(10); time.sleep(.3); stop=True; th.join(1); raw.close(); ls.close()
print(json.dumps({'n':N,'received':len(received),'packets':packets,'recv':received}))
