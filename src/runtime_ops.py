# SPDX-License-Identifier: MIT
import hashlib, json, os, shlex, signal, subprocess, sys, tempfile, time
from pathlib import Path

class RuntimeFailure(RuntimeError): pass

class Runtime:
    def __init__(self,root):self.root=Path(root)
    def idle(self):
        r=subprocess.run(['/usr/bin/lpstat','-W','not-completed','-o','SNBC_BTP_L530'],capture_output=True,text=True,timeout=15)
        if r.returncode:raise RuntimeFailure('无法确认打印队列状态，未停止组件。')
        if r.stdout.strip():raise RuntimeFailure('L530仍有未完成打印任务，请完成后再升级。')
    def stop(self):
        prefix=str(self.root/'runtime/wswine.bundle/bin')+'/'
        for sig in (signal.SIGTERM,signal.SIGKILL):
            rows=subprocess.check_output(['/bin/ps','-axo','pid=,command='],text=True)
            for row in rows.splitlines():
                parts=row.strip().split(None,1)
                if len(parts)==2 and parts[1].startswith(prefix):
                    try:os.kill(int(parts[0]),sig)
                    except ProcessLookupError:pass
            if sig==signal.SIGTERM:time.sleep(1)
    def start(self,prefix,client):
        env=os.environ.copy();env['PDD_WINEPREFIX']=str(prefix);env['PDD_CLIENT_REL']=client
        r=subprocess.run([sys.executable,str(self.root/'launcher_core.py')],cwd=self.root,env=env,capture_output=True,text=True,timeout=230)
        if r.returncode:raise RuntimeFailure(r.stdout.strip() or '新版组件启动检查未通过。')
    def installer(self,prefix,path):
        env=os.environ.copy();env['PDD_WINEPREFIX']=str(prefix)
        dest=Path(prefix)/'drive_c/PDDPrintClient-update.exe'
        import shutil
        shutil.copy2(path,dest)
        with (self.root/'updates/installer.log').open('ab') as log:
            p=subprocess.Popen([str(self.root/'wine-run.sh'),r'C:\PDDPrintClient-update.exe'],env=env,cwd=self.root,stdout=log,stderr=log,start_new_session=True)
        return p.pid
    def installer_running(self):
        rows=subprocess.check_output(['/bin/ps','-axo','command='],text=True)
        root=str(self.root/'runtime/wswine.bundle/bin')+'/'
        return any(r.startswith(root) and 'PDDPrintClient-update.exe' in r for r in rows.splitlines())
    def verify(self,prefix,client,settings):
        # Only read-only protocol queries. Never a print or waybill request.
        r=subprocess.run([sys.executable,str(self.root/'probe.py')],capture_output=True,text=True,timeout=25)
        if r.returncode:raise RuntimeFailure('本地WebSocket或只读打印机查询未通过。')
        rows=[json.loads(x) for x in r.stdout.splitlines() if x.startswith('{')]
        printers=next((x for x in rows if x.get('cmd')=='getPrinters'),{})
        config=next((x for x in rows if x.get('cmd')=='getPrinterConfig'),{}).get('printer',{})
        if not any(p.get('name')==settings['printer'] for p in printers.get('printers',[])):
            raise RuntimeFailure('组件未返回BTP-L530。')
        if printers.get('defaultPrinter')!=settings['printer']:raise RuntimeFailure('默认打印机未保留为L530。')
        paper=config.get('paperSize',{})
        if not (758<=paper.get('width',0)<=762 and 1298<=paper.get('height',0)<=1302):
            raise RuntimeFailure('76×130毫米纸张回读不符。')
        tokens=shlex.split((self.root/'printing/spool.sh').read_text().splitlines()[-1])
        def val(flag):return tokens[tokens.index(flag)+1]
        if val('--rotate')!='180' or val('--width')!='76' or val('--height')!='130':
            raise RuntimeFailure('打印桥纸张或180°旋转配置未保留。')
        self.preview_test(tokens)
        return ['WebSocket连接','BTP-L530与默认打印机','76×130毫米纸张','180°内容旋转与合成PDF转换']
    def preview_test(self,tokens):
        with tempfile.TemporaryDirectory(prefix='pdd-upgrade-preview-') as d:
            pdf=Path(d)/'test.pdf'; report=Path(d)/'rotation.json'
            # Use the real bridge but replace submission with preview-only output.
            argv=tokens[1:] if tokens[0]=='exec' else tokens
            argv=[x for x in argv if x!='--submit']+['--output',str(pdf)]
            ps=b'%!PS-Adobe-3.0\n<< /PageSize [215.44 368.504] >> setpagedevice\n/Helvetica findfont 12 scalefont setfont\n20 330 moveto (UPGRADE TEST ONLY) show\nshowpage\n'
            r=subprocess.run(argv,input=ps,capture_output=True,timeout=40)
            if r.returncode!=2 or not pdf.is_file():raise RuntimeFailure('合成PDF预览转换失败。')
            r=subprocess.run([str(self.root/'runtime/pdf-inspect'),str(pdf)],capture_output=True,text=True,timeout=10)
            if r.returncode:raise RuntimeFailure('旋转后的PDF无法读取。')
            info=json.loads(r.stdout)
            if info['pages']!=1 or info['rotation']!=0 or abs(info['width']-215.44)>1 or abs(info['height']-368.504)>1:
                raise RuntimeFailure('合成PDF尺寸或旋转标记不符。')
            normal=Path(d)/'normal.pdf'
            normal_args=list(argv)
            normal_args[normal_args.index('--rotate')+1]='0'
            normal_args[normal_args.index('--output')+1]=str(normal)
            r=subprocess.run(normal_args,input=ps,capture_output=True,timeout=40)
            if r.returncode!=2:raise RuntimeFailure('合成旋转对照页生成失败。')
            r=subprocess.run([str(self.root/'runtime/pdf-inspect'),str(normal)],capture_output=True,text=True,timeout=10)
            if r.returncode:raise RuntimeFailure('合成旋转对照页无法读取。')
            baseline=json.loads(r.stdout)
            if abs(info['inkY']-baseline['inkY'])<0.5 or abs(info['inkY']+baseline['inkY']-1)>0.06 or abs(info['inkX']+baseline['inkX']-1)>0.06:
                raise RuntimeFailure('合成页面内容的180°旋转验证未通过。')
