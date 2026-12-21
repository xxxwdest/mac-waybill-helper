# SPDX-License-Identifier: MIT
"""Build a tiny local Win32 helper: OpenPrinterW then Sleep(INFINITE).
Keeps Wine's printer-initialization mutex alive. No UI, jobs, or order access.
PE32 layout uses standard DOS/COFF headers and two sections (RX and RW).
"""
from pathlib import Path
import struct,sys
base=0x400000; data_rva=0x2000
buf=bytearray(60)
def add(b,align=2):
 while len(buf)%align:buf.append(0)
 pos=len(buf);buf.extend(b);return data_rva+pos
def string(s):return add(s.encode()+b'\0')
modules=[]
for dll,fn in [('kernel32.dll','Sleep'),('winspool.drv','OpenPrinterW')]:
 name=string(dll); hint=add(b'\0\0'+fn.encode()+b'\0')
 lookup=add(struct.pack('<II',hint,0),4);iat=add(struct.pack('<II',hint,0),4)
 modules.append((lookup,name,iat))
for i,(lookup,name,iat) in enumerate(modules):struct.pack_into('<IIIII',buf,20*i,lookup,0,0,name,iat)
handle=add(b'\0'*4,4);device=add(('SNBC_BTP_L530\0').encode('utf-16le'))
code=b'\x6a\x00'+b'\x68'+struct.pack('<I',base+handle)+b'\x68'+struct.pack('<I',base+device)+b'\xff\x15'+struct.pack('<I',base+modules[1][2])+b'\x6a\xff\xff\x15'+struct.pack('<I',base+modules[0][2])+b'\xeb\xf6'
header=bytearray(512);header[:2]=b'MZ';struct.pack_into('<I',header,0x3c,0x80)
header[0x80:0x84]=b'PE\0\0';struct.pack_into('<HHIIIHH',header,0x84,0x14c,2,0,0,0,224,0x103)
o=0x98
struct.pack_into('<HBBIIIIII',header,o,0x10b,14,0,512,512,0,0x1000,0x1000,0x2000)
struct.pack_into('<III',header,o+28,base,0x1000,0x200)
struct.pack_into('<HHHHHH',header,o+40,6,0,0,0,6,0)
struct.pack_into('<III',header,o+52,0,0x3000,0x200)
struct.pack_into('<HH',header,o+68,2,0)
struct.pack_into('<IIIIII',header,o+72,0x100000,0x1000,0x100000,0x1000,0,16)
struct.pack_into('<II',header,o+104,data_rva,60)
section=o+224
for i,(name,size,rva,offset,flags) in enumerate([(b'.text',len(code),0x1000,0x200,0x60000020),(b'.data',len(buf),data_rva,0x400,0xc0000040)]):
 struct.pack_into('<8sIIIIIIHHI',header,section+i*40,name,size,rva,512,offset,0,0,0,0,flags)
Path(sys.argv[1]).write_bytes(header+code.ljust(512,b'\0')+buf.ljust(512,b'\0'))
