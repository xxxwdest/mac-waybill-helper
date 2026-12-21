#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
import subprocess,sys
from pathlib import Path
from upgrade_manager import Manager,UpdateError,BUSY

def main():
    m=Manager(Path(__file__).resolve().parent)
    with m.lock():
        m.recover()
        if m.state.get('phase') in BUSY:
            print('升级进行中，请完成官方安装向导，再点击“验证升级”或“回退”。打印暂时暂停。');return 2
        if m.state.get('phase')=='rollback_error':
            print('上次回退未通过，请点击“回退”重试。');return 1
        r=subprocess.run([sys.executable,str(m.root/'launcher_core.py')],cwd=m.root,capture_output=True,text=True,timeout=230)
        if r.returncode:
            print(r.stdout.strip() or '组件尚未就绪。');return 1
        m.verify_current()
        print('打印组件已就绪：L530 · 76×130 mm · 旋转180°。');return 0
if __name__=='__main__':
    try:sys.exit(main())
    except Exception as e:print('启动未完成：'+str(e));sys.exit(1)
