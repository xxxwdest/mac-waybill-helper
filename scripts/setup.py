#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Prepare a NEW local environment; never import an existing Wine prefix."""
import argparse, json, os, shlex, shutil, subprocess, sys
from pathlib import Path
PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT/'src'))
from pe_version import fixed_version
from upgrade_manager import atomic,digest
DEFAULT_ROOT=Path.home()/'Library/Application Support/MacWaybillHelper'
SETTINGS={'printer':'SNBC_BTP_L530','width_mm':76,'height_mm':130,'rotation':180}

def write(path,text,executable=False):
    path.write_text(text);path.chmod(0o700 if executable else 0o600)
def regstring(value):return str(value).replace('\\','\\\\').replace('"','\\"')
def generate(root,python):
    """Local paths are generated at install time; never copied from a real prefix."""
    root=Path(root).resolve(); printing=root/'printing';printing.mkdir(exist_ok=True)
    shutil.copy2(PROJECT/'src/label.ppd',printing/'label.ppd')
    argv=[str(python),str(root/'mac_print_bridge.py'),'bridge','--gs',str(root/'runtime/gs'),
          '--printer','SNBC_BTP_L530','--width','76','--height','130','--rotate','180',
          '--pdf-rotator',str(root/'runtime/rotate-pdf'),'--submit']
    # Last line remains the executable argv so Runtime.verify can inspect exact settings.
    spool='#!/bin/sh\nset -eu\nunset DYLD_INSERT_LIBRARIES DYLD_LIBRARY_PATH DYLD_FALLBACK_LIBRARY_PATH WINESKIN_LIB_PATH_FOR_FALLBACK\n'
    spool+='if [ -e '+shlex.quote(str(root/'updates/printing-paused'))+' ]; then echo "升级中，未提交打印" >&2; exit 1; fi\n'
    spool+='if [ ! -e '+shlex.quote(str(root/'printing/ENABLED'))+' ]; then echo "尚未启用打印，未提交打印" >&2; exit 1; fi\n'
    spool+='exec '+shlex.join(argv)+'\n';write(printing/'spool.sh',spool,True)
    reg='Windows Registry Editor Version 5.00\n\n[HKEY_CURRENT_USER\\Software\\Wine\\Printing\\PPD Files]\n'
    reg+='"SNBC_BTP_L530"="'+regstring(printing/'label.ppd')+'"\n\n'
    reg+='[HKEY_CURRENT_USER\\Software\\Wine\\Printing\\Spooler]\n"CUPS:SNBC_BTP_L530"="'+regstring('|"'+str(printing/'spool.sh')+'"')+'"\n'
    drive=root/'prefix/drive_c';drive.mkdir(parents=True,exist_ok=True)
    write(drive/'printing.reg',reg)
    write(drive/'paper-cache.reg','Windows Registry Editor Version 5.00\n\n[HKEY_LOCAL_MACHINE\\System\\CurrentControlSet\\Control\\Print\\Printers\\SNBC_BTP_L530]\n"Status"=dword:00000000\n"Default DevMode"=-\n\n[HKEY_LOCAL_MACHINE\\System\\CurrentControlSet\\Control\\Print\\Printers\\SNBC_BTP_L530\\PPD Overrides]\n"DefaultPageSize"="Label76x130"\n')
    write(drive/'default-printer.reg','Windows Registry Editor Version 5.00\n\n[HKEY_CURRENT_USER\\Software\\Microsoft\\Windows NT\\CurrentVersion\\Windows]\n"device"="SNBC_BTP_L530,wineps.drv,CUPS:SNBC_BTP_L530"\n')
    aliases=['微软雅黑','微软雅黑 UI','宋体','新宋体','仿宋','等线','Microsoft YaHei','SimSun','NSimSun','SimHei','MS Shell Dlg','MS Shell Dlg 2','MS Sans Serif','Tahoma','Arial']
    fonts='Windows Registry Editor Version 5.00\r\n\r\n[HKEY_LOCAL_MACHINE\\Software\\Microsoft\\Windows NT\\CurrentVersion\\Fonts]\r\n"LXGW Neo XiHei (TrueType)"="LXGWNeoXiHei.ttf"\r\n'
    for key in ['HKEY_LOCAL_MACHINE\\Software\\Microsoft\\Windows NT\\CurrentVersion\\FontSubstitutes','HKEY_CURRENT_USER\\Software\\Wine\\Fonts\\Replacements']:
        fonts+='\r\n['+key+']\r\n'+''.join('"'+alias+'"="LXGW Neo XiHei"\r\n' for alias in aliases)
    (drive/'fonts.reg').write_bytes(fonts.encode('utf-16'))
    atomic(root/'settings.json',SETTINGS)

def prepare(a):
    root=a.root.resolve()
    if root.exists():raise ValueError('目标目录已存在；为保护现有环境，拒绝覆盖。')
    wine=a.wine_bundle.resolve();gs=a.gs.resolve();font=a.font.resolve();tools=a.tools.resolve()
    required=[wine/'bin/wine',wine/'bin/wineserver',gs,font,*[tools/n for n in ['rotate-pdf','pdf-inspect','printer-keeper.exe']]]
    if not all(p.is_file() for p in required):raise ValueError('依赖不完整，请先构建并准备兼容Wine、Ghostscript和字体。')
    if any(str(p).startswith(str(root)+os.sep) for p in required):raise ValueError('依赖必须在新目录外。')
    root.mkdir(parents=True,mode=0o700);write(root/'.mac-waybill-helper','source-project-v1\n');runtime=root/'runtime';runtime.mkdir()
    # Keep a dedicated runtime copy so stopping it cannot stop another Wine installation.
    shutil.copytree(wine,runtime/'wswine.bundle',symlinks=True)
    (runtime/'extra-libs').mkdir()
    if a.extra_libs:shutil.copytree(a.extra_libs,runtime/'extra-libs',dirs_exist_ok=True,symlinks=True)
    # Keep Ghostscript with its external resources/libraries; do not redistribute this directory.
    (runtime/'gs').symlink_to(gs)
    shutil.copy2(font,runtime/'LXGWNeoXiHei.ttf')
    for name in ['rotate-pdf','pdf-inspect']:shutil.copy2(tools/name,runtime/name)
    (root/'prefix/drive_c/windows/Fonts').mkdir(parents=True)
    shutil.copy2(font,root/'prefix/drive_c/windows/Fonts/LXGWNeoXiHei.ttf')
    shutil.copy2(tools/'printer-keeper.exe',root/'prefix/drive_c/printer-keeper.exe')
    for p in (PROJECT/'src').iterdir():
        if p.suffix in {'.py','.sh'}:
            shutil.copy2(p,root/p.name)
            if p.suffix=='.sh':(root/p.name).chmod(0o700)
    generate(root,Path(sys.executable).resolve())
    print('新环境已准备；未执行Wine、官方安装包或打印。下一步：initialize。')

def run_wine(root,args):
    subprocess.run([str(root/'wine-run.sh'),*args],cwd=root,check=True,timeout=300)
def initialize(a):
    root=a.root.resolve();run_wine(root,['wineboot','-u'])
    run_wine(root,['regedit','/S',r'C:\fonts.reg'])
    print('新Wine环境已初始化。请先自行安装官方VC++ x86运行库，再安装官方打印组件。')
def installer(a):
    root=a.root.resolve();source=a.file.resolve()
    if source.suffix.lower()!='.exe' or not source.is_file():raise ValueError('请选择自行从官方获得的exe安装包。')
    if not a.confirm_official_source:raise ValueError('请确认是官方来源，加入 --confirm-official-source 后重试。')
    # No unattended switches, no pre-accepting any legal agreement.
    target=root/'prefix/drive_c/UserSelectedInstaller.exe';shutil.copy2(source,target)
    run_wine(root,[r'C:\UserSelectedInstaller.exe'])
def activate(a):
    root=a.root.resolve();relative=Path(a.client_relative)
    if relative.is_absolute() or '..' in relative.parts:raise ValueError('客户端必须是drive_c内的相对路径。')
    drive=(root/'prefix/drive_c').resolve();client=(drive/relative).resolve()
    if not client.is_relative_to(drive) or client.name!='PDDPrintClient.exe':raise ValueError('客户端路径不正确。')
    version=fixed_version(client)
    atomic(root/'active.json',{'client_relative':relative.as_posix(),'version':'.'.join(map(str,version)),
          'version_tuple':list(version),'client_sha256':digest(client)})
    run_wine(root,['regedit','/S',r'C:\printing.reg'])
    run_wine(root,['regedit','/S',r'C:\paper-cache.reg'])
    run_wine(root,['regedit','/S',r'C:\default-printer.reg'])
    subprocess.run([sys.executable,str(root/'start-client.py')],check=True,timeout=300)
    print('配置与预览检查通过；默认仍禁用实际打印。')
def enable(a):
    root=a.root.resolve()
    subprocess.run([sys.executable,str(root/'upgrade_manager.py'),'verify'],check=True,timeout=90)
    if a.enable_printing:
        (root/'printing/ENABLED').touch(mode=0o600)
        print('已允许后续打印请求；本命令没有提交打印。请先手动打印无客户数据的测试标签。')
    else:
        (root/'printing/ENABLED').unlink(missing_ok=True);print('实际打印已禁用。')
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=DEFAULT_ROOT)
    sub=p.add_subparsers(dest='action',required=True)
    s=sub.add_parser('prepare')
    for arg in ['wine-bundle','gs','font','tools']:s.add_argument('--'+arg,type=Path,required=True)
    s.add_argument('--extra-libs',type=Path);s.set_defaults(fn=prepare)
    sub.add_parser('initialize').set_defaults(fn=initialize)
    s=sub.add_parser('installer');s.add_argument('--file',type=Path,required=True);s.add_argument('--confirm-official-source',action='store_true');s.set_defaults(fn=installer)
    s=sub.add_parser('activate');s.add_argument('--client-relative',required=True);s.set_defaults(fn=activate)
    s=sub.add_parser('printing');s.add_argument('--enable-printing',action='store_true');s.set_defaults(fn=enable)
    a=p.parse_args()
    if a.action != "prepare" and not (a.root.resolve()/".mac-waybill-helper").is_file():
        raise ValueError("不是本项目创建的独立环境，拒绝操作。")
    a.fn(a)
if __name__=='__main__':main()
