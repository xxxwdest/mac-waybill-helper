# SPDX-License-Identifier: MIT
"""Bounded reader for the standard PE RT_VERSION resource; no executable code runs."""
import struct
from pathlib import Path

class VersionError(ValueError): pass

def fixed_version(path):
    data=Path(path).read_bytes()
    def u16(p):
        if p<0 or p+2>len(data):raise VersionError('truncated PE')
        return struct.unpack_from('<H',data,p)[0]
    def u32(p):
        if p<0 or p+4>len(data):raise VersionError('truncated PE')
        return struct.unpack_from('<I',data,p)[0]
    if data[:2]!=b'MZ':raise VersionError('not a Windows executable')
    pe=u32(0x3c)
    if data[pe:pe+4]!=b'PE\0\0':raise VersionError('invalid PE header')
    count=u16(pe+6); optional=pe+24; size=u16(pe+20)
    if count>96:raise VersionError('excessive sections')
    magic=u16(optional); directory=optional+(96 if magic==0x10b else 112 if magic==0x20b else 0)
    if directory==optional:raise VersionError('unknown PE format')
    resource_rva=u32(directory+16); resource_size=u32(directory+20)
    sections=[]
    for i in range(count):
        p=optional+size+i*40
        virtual=u32(p+8); rva=u32(p+12); rawsize=u32(p+16); raw=u32(p+20)
        sections.append((rva,max(virtual,rawsize),raw,rawsize))
    def offset(rva,length=1):
        for va,extent,raw,rawsize in sections:
            if va<=rva and rva+length<=va+rawsize:
                p=raw+rva-va
                if p+length<=len(data):return p
        raise VersionError('resource outside file')
    if not resource_rva or not resource_size:raise VersionError('no version resource')
    root=offset(resource_rva)
    def entries(rel):
        if rel<0 or rel+16>resource_size:raise VersionError('resource bounds')
        p=root+rel; n=u16(p+12)+u16(p+14)
        if n>4096 or rel+16+n*8>resource_size:raise VersionError('resource directory bounds')
        return [(u32(p+16+i*8),u32(p+20+i*8)) for i in range(n)]
    versions=[v for k,v in entries(0) if k==16]
    if not versions:raise VersionError('RT_VERSION missing')
    pointer=versions[0]
    for _ in range(4):
        if not pointer&0x80000000:break
        rows=entries(pointer&0x7fffffff)
        if not rows:raise VersionError('empty version directory')
        pointer=rows[0][1]
    if pointer&0x80000000 or pointer+16>resource_size:raise VersionError('invalid version leaf')
    leaf=root+pointer; rva=u32(leaf); n=u32(leaf+4)
    if n>1024*1024:raise VersionError('version resource too large')
    start=offset(rva,n); block=data[start:start+n]
    if len(block)<6:raise VersionError('version block missing')
    total,value_len,_=struct.unpack_from('<HHH',block)
    if total>len(block):raise VersionError('truncated version block')
    end=6
    while end+2<=len(block) and block[end:end+2]!=b'\0\0':end+=2
    if block[6:end].decode('utf-16le')!='VS_VERSION_INFO':raise VersionError('wrong version resource key')
    p=(end+2+3)&~3
    if value_len<52 or p+52>len(block):raise VersionError('fixed version missing')
    sig,_,file_hi,file_lo,product_hi,product_lo=struct.unpack_from('<6I',block,p)
    if sig!=0xfeef04bd:raise VersionError('invalid version signature')
    hi,lo=(product_hi,product_lo) if product_hi or product_lo else (file_hi,file_lo)
    return (hi>>16,hi&65535,lo>>16,lo&65535)

if __name__=='__main__':
    import sys
    for p in sys.argv[1:]:print(Path(p).name,'.'.join(map(str,fixed_version(p))))
