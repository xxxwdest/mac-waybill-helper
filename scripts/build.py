#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build only original sources. Does not download, install, or start software."""
import argparse, os, plistlib, shutil, subprocess, sys
from pathlib import Path

PROJECT=Path(__file__).resolve().parents[1]
def build(output, python):
    output=Path(output).resolve()
    if output.exists():raise ValueError('输出目录已存在，请选择一个新的目录。')
    python=Path(python).resolve()
    if not python.is_file():raise ValueError('Python可执行文件不存在。')
    src=PROJECT/'src'; app=output/'Mac 拼多多面单兼容助手.app'; contents=app/'Contents'
    env=os.environ.copy()
    env['CLANG_MODULE_CACHE_PATH']=str(output/'module-cache')
    env['SWIFT_MODULE_CACHE_PATH']=str(output/'module-cache')
    (contents/'MacOS').mkdir(parents=True); (contents/'Resources').mkdir()
    tools=output/'tools'; tools.mkdir()
    subprocess.run(['xcrun','swiftc',str(src/'App.swift'),'-o',str(contents/'MacOS/MacWaybillHelper'),'-framework','AppKit'],check=True,env=env)
    for name in ['rotate-pdf','pdf-inspect']:
        subprocess.run(['xcrun','swiftc',str(src/(name+'.swift')),'-o',str(tools/name),'-framework','CoreGraphics'],check=True,env=env)
    subprocess.run([str(python),str(PROJECT/'scripts/build_keeper.py'),str(tools/'printer-keeper.exe')],check=True)
    info={'CFBundleName':'Mac 拼多多面单兼容助手','CFBundleDisplayName':'Mac 拼多多面单兼容助手',
          'CFBundleIdentifier':'io.github.macwaybill.helper','CFBundleExecutable':'MacWaybillHelper',
          'CFBundlePackageType':'APPL','CFBundleShortVersionString':'0.1.0','CFBundleVersion':'1',
          'NSHighResolutionCapable':True,'PythonExecutable':str(python)}
    (contents/'Info.plist').write_bytes(plistlib.dumps(info))
    for name in ['LICENSE','THIRD_PARTY_NOTICES.md']:
        shutil.copy2(PROJECT/name,contents/'Resources'/name)
    subprocess.run(['codesign','--force','--sign','-',str(app)],check=True)
    subprocess.run(['codesign','--verify','--strict',str(app)],check=True)
    print(output)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',default=str(PROJECT/'build'))
    p.add_argument('--python',default=sys.executable)
    a=p.parse_args();build(a.output,a.python)
if __name__=='__main__':main()
