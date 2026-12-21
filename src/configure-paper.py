# SPDX-License-Identifier: MIT
import base64, hashlib, json, os, socket, struct, sys, uuid

def exact(s,n):
 b=b''
 while len(b)<n:
  p=s.recv(n-len(b))
  if not p:raise RuntimeError('connection closed')
  b+=p
 return b

with socket.create_connection(('127.0.0.1',5000),timeout=6) as s:
 key=base64.b64encode(os.urandom(16)).decode()
 s.sendall((f'GET / HTTP/1.1\r\nHost: localhost:5000\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\nOrigin: https://biaoqian.fengsutb.com\r\n\r\n').encode())
 header=b''
 while not header.endswith(b'\r\n\r\n'):
  header+=exact(s,1)
  if len(header)>16384:raise RuntimeError('large HTTP header')
 if b' 101 ' not in header.split(b'\r\n')[0]:
  print(header.decode(errors='replace'));sys.exit(1)
 expected=base64.b64encode(hashlib.sha1((key+'258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest())
 if expected.lower() not in header.lower():raise RuntimeError('Invalid WS handshake')
 for cmd in ['setPrinterConfig','getPrinterConfig']:
  req={'cmd':cmd,'version':'1.0','requestID':'diagnostic-'+str(uuid.uuid4())}
  if cmd=='getPrinterConfig': req['printer']='SNBC_BTP_L530'
  if cmd=='setPrinterConfig': req['printer']={'name':'SNBC_BTP_L530','paperSize':{'width':76,'height':130},'orientation':1,'autoPageSize':True,'autoOrientation':False,'forceNoPageMargins':True,'horizontalOffset':0,'verticalOffset':0}
  data=json.dumps(req).encode(); mask=os.urandom(4)
  size=len(data); prefix=bytes([0x81,0x80|size]) if size<126 else bytes([0x81,0xfe])+struct.pack('!H',size)
  s.sendall(prefix+mask+bytes(x^mask[i%4] for i,x in enumerate(data)))
  for _ in range(10):
   a,b=exact(s,2); n=b&127
   if n==126:n=struct.unpack('!H',exact(s,2))[0]
   if n==127:n=struct.unpack('!Q',exact(s,8))[0]
   if n>1048576:raise RuntimeError('oversized WS frame')
   m=exact(s,4) if b&128 else None; payload=exact(s,n)
   if m:payload=bytes(x^m[i%4] for i,x in enumerate(payload))
   if a&15==8:raise RuntimeError('WS closed')
   if a&15!=1:continue
   result=json.loads(payload)
   if result.get('requestID')==req['requestID'] or result.get('cmd')==cmd:
    print(json.dumps(result,ensure_ascii=False));break
