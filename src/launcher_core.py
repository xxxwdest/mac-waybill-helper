#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
import json, shutil, socket, subprocess, sys, time, os, signal
from pathlib import Path
BASE=Path(__file__).resolve().parent
WINE=str(BASE/'wine-run.sh')
PREFIX=Path(os.environ.get('PDD_WINEPREFIX',str(BASE/'prefix'))).resolve()
active=json.loads((BASE/'active.json').read_text())
CLIENT_REL=os.environ.get('PDD_CLIENT_REL',active['client_relative'])
CLIENT_DIR=PREFIX/'drive_c'/Path(CLIENT_REL).parent
EXE='C:\\'+CLIENT_REL.replace('/', '\\')
def probe():
 return subprocess.run([sys.executable,str(BASE/'probe-printers.py')],capture_output=True,text=True,timeout=15)
def main():
 try:
  with socket.create_connection(('127.0.0.1',5000),timeout=1): pass
  r=probe()
  if r.returncode==0:
   print('拼多多组件已运行；请在风速中选择 SNBC_BTP_L530。');return 0
  print('5000端口由其他服务占用，请检查隔空播放接收器。');return 1
 except OSError: pass
 # No live printing endpoint: clear only stale processes in this dedicated runtime.
 prefix=str(BASE/'runtime/wswine.bundle/bin')+'/'
 for sig in [signal.SIGTERM, signal.SIGKILL]:
  rows=subprocess.check_output(['/bin/ps','-axo','pid=,command='],text=True)
  for row in rows.splitlines():
   parts=row.strip().split(None,1)
   if len(parts)==2 and parts[1].startswith(prefix):
    try: os.kill(int(parts[0]),sig)
    except ProcessLookupError: pass
  if sig==signal.SIGTERM: time.sleep(1)
 r=subprocess.run([WINE,'cmd','/c','echo','READY'],capture_output=True,timeout=90)
 if r.returncode:print('Wine初始化失败。');return 1
 with (BASE/'keeper.log').open('ab') as keeper_log:
  subprocess.Popen([WINE,r'C:\printer-keeper.exe'],stdout=keeper_log,stderr=keeper_log,start_new_session=True)
 # First let Wine finish its automatic CUPS driver discovery.
 with (BASE/'client-launch.log').open('ab') as log:
  subprocess.Popen([WINE,EXE],cwd=CLIENT_DIR,stdout=log,stderr=log,start_new_session=True)
 warm_deadline=time.monotonic()+40
 while time.monotonic()<warm_deadline:
  try:
   if probe().returncode==0: break
  except (OSError,subprocess.TimeoutExpired): pass
  time.sleep(1)
 else:
  print('组件初始化未完成，请勿批量打印。');return 1
 subprocess.run([WINE,'taskkill.exe','/F','/IM','PDDPrintClient.exe'],capture_output=True,timeout=20)
 for p in (PREFIX/'drive_c/windows/system32/spool/drivers').glob('**/SNBC_BTP_L530.ppd'):
  shutil.copy2(BASE/'printing/label.ppd',p)
 for reg in [r'C:\paper-cache.reg',r'C:\default-printer.reg']:
  r=subprocess.run([WINE,'regedit','/S',reg],capture_output=True,timeout=30)
  if r.returncode:print('独立打印配置未能加载。');return 1
 with (BASE/'client-launch.log').open('ab') as log:
  subprocess.Popen([WINE,EXE],cwd=CLIENT_DIR,stdout=log,stderr=log,start_new_session=True)
 deadline=time.monotonic()+45
 while time.monotonic()<deadline:
  try:
   r=probe()
   if r.returncode==0:
    c=subprocess.run([sys.executable,str(BASE/'configure-paper.py')],capture_output=True,text=True,timeout=20)
    if c.returncode: print('组件已启动，但纸张配置未通过，请勿批量打印。');return 1
    rows=[json.loads(line) for line in c.stdout.splitlines() if line.startswith('{')]
    paper=rows[-1].get('printer',{}).get('paperSize',{})
    if not (758<=paper.get('width',0)<=762 and 1298<=paper.get('height',0)<=1302):
     print('纸张回读与76×130毫米不符，请勿批量打印。');return 1
    print('已启动独立拼多多组件，L530与76×130毫米纸张配置已核对。');return 0
  except (OSError,subprocess.TimeoutExpired):pass
  time.sleep(1)
 print('组件启动未通过连接检查，请查看错误窗口。');return 1
if __name__=='__main__':
 try:sys.exit(main())
 except (OSError,subprocess.TimeoutExpired) as e:
  print('启动未完成：'+str(e));sys.exit(1)
