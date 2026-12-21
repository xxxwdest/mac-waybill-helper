#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Fail-closed source-only audit and ZIP packaging. No network or Git mutations."""
import argparse, hashlib, json, re, zipfile
from pathlib import Path
PROJECT=Path(__file__).resolve().parents[1]
TOP={'README.md','LICENSE','THIRD_PARTY_NOTICES.md','SECURITY.md','CONTRIBUTING.md','CHANGELOG.md','.gitignore'}
DIRS={'src','scripts','tests','docs','.github'}
EXT={'.py','.swift','.sh','.ppd','.md','.yml','.yaml','.json'}
SKIP={'build','dist','.git','__pycache__','.venv'}
MAGIC=(b'MZ',b'\xcf\xfa\xed\xfe',b'\xfe\xed\xfa\xcf',b'PK\x03\x04',b'%PDF-',b'\x89PNG')
PATTERNS=[('本机用户绝对路径',re.compile(r'/(?:Users|home)/[^/\s"\']+')),
 ('系统临时目录',re.compile(r'/(?:private/)?var/folders/')),
 ('私钥',re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----')),
 ('GitHub令牌',re.compile(r'\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})\b')),
 ('显式凭据赋值',re.compile(r'(?i)(?:access_token|refresh_token|client_secret|password)\s*[=:]\s*["\'][^"\']{8,}["\']'))]

def files(root=PROJECT):
    root=Path(root); selected=[]
    for p in sorted(root.rglob('*')):
        rel=p.relative_to(root)
        if any(x in SKIP for x in rel.parts):continue
        if p.is_symlink():raise ValueError('发布目录不允许符号链接：'+str(rel))
        if p.is_dir():continue
        if not (str(rel) in TOP or (rel.parts[0] in DIRS and p.suffix in EXT)):
            raise ValueError('非源码白名单文件：'+str(rel))
        data=p.read_bytes()
        if len(data)>1024*1024 or data.startswith(MAGIC):raise ValueError('疑似二进制或过大文件：'+str(rel))
        text=data.decode('utf-8')
        for label,pattern in PATTERNS:
            if pattern.search(text):raise ValueError(label+'：'+str(rel))
        selected.append(p)
    return selected

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--zip',type=Path);a=p.parse_args()
    selected=files()
    if a.zip:
        dest=a.zip.resolve()
        if dest.is_relative_to(PROJECT):raise ValueError('压缩包必须放在项目目录之外，避免混入下次发布。')
        if dest.exists():raise ValueError('压缩包已存在，请选择新路径。')
        with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED) as z:
            for item in selected:z.write(item,Path('mac-waybill-helper')/item.relative_to(PROJECT))
        with zipfile.ZipFile(dest) as z:
            if z.testzip():raise ValueError('ZIP CRC校验失败。')
        print(json.dumps({'files':len(selected),'sha256':hashlib.sha256(dest.read_bytes()).hexdigest()},ensure_ascii=False))
    else:print('源码白名单与隐私模式扫描通过：'+str(len(selected))+'个文件；不等同于覆盖所有秘密类型。')
if __name__=='__main__':main()
