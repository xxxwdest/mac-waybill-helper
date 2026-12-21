# SPDX-License-Identifier: MIT
"""Transactional official-component upgrades. No order APIs and no automatic printing."""
import argparse, contextlib, fcntl, hashlib, json, os, re, shutil, subprocess, sys, time, urllib.request, urllib.parse, uuid
from datetime import datetime, timezone
from pathlib import Path
from pe_version import fixed_version,VersionError
from runtime_ops import Runtime,RuntimeFailure

OFFICIAL='https://meta.pinduoduo.com/api/one/app/v1/lateststable?appId=com.xunmeng.pddprint&platform=windows&subType=main'
BUSY={'backing_up','staging','installing','validating','promoting','restoring'}
EXCLUDE={'Temp','temp','Logs','logs','Log','CmtData','Cache','GPUCache','Code Cache','PrintClient'}

class UpdateError(RuntimeError):pass

def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def load(path,default=None):
    try:return json.loads(Path(path).read_text())
    except FileNotFoundError:return {} if default is None else default
def atomic(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
    with tmp.open('w') as f:
        os.chmod(tmp,0o600);json.dump(data,f,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)
def stamp():return datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]
def version_text(v):return '.'.join(map(str,v))
def trusted_url(url):
    p=urllib.parse.urlsplit(url);h=(p.hostname or '').lower()
    return p.scheme=='https' and (h=='meta.pinduoduo.com' or h.endswith('.pddpic.com') or h=='pddpic.com' or h.endswith('.pinduoduo.com') or h.endswith('.yangkeduo.com'))
class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not trusted_url(newurl):raise UpdateError('官方安装包跳转到未允许的地址，已停止下载。')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

class Manager:
    def __init__(self,root,runtime=None):
        self.root=Path(root).resolve();self.runtime=runtime or Runtime(self.root)
        self.updates=self.root/'updates';self.updates.mkdir(parents=True,exist_ok=True,mode=0o700)
    @property
    def prefix(self):return self.root/'prefix'
    @property
    def active(self):return load(self.root/'active.json')
    @property
    def state(self):return load(self.updates/'state.json',{'phase':'idle'})
    @property
    def settings(self):
        s=load(self.root/'settings.json')
        if s!={'printer':'SNBC_BTP_L530','width_mm':76,'height_mm':130,'rotation':180}:
            raise UpdateError('纸张或旋转设置不符合保留要求，已停止操作。')
        return s
    def write_state(self,**kw):
        s=self.state;s.update(kw);atomic(self.updates/'state.json',s);return s
    @contextlib.contextmanager
    def lock(self):
        with (self.updates/'operation.lock').open('a') as f:
            try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:raise UpdateError('另一个启动或升级操作正在进行，请稍后再试。')
            try:yield
            finally:fcntl.flock(f,fcntl.LOCK_UN)
    def checked_path(self,path,parent):
        p=Path(path).resolve();parent=Path(parent).resolve()
        if not p.is_relative_to(parent):raise UpdateError('升级路径越界，已停止。')
        return p
    def gate(self,on):
        p=self.updates/'printing-paused'
        if on:p.touch(mode=0o600,exist_ok=True)
        else:p.unlink(missing_ok=True)
    def require_idle(self):
        if self.state.get('phase','idle')!='idle':raise UpdateError('有未完成升级，请先完成安装并验证，或回退。')
        self.runtime.idle()
    def status(self):
        s=self.state;a=self.active;c=load(self.updates/'candidate.json')
        return {'ok':True,'phase':s.get('phase','idle'),'current_version':a.get('version','未知'),
                'candidate_version':c.get('version'),'available':bool(c.get('available',False) and tuple(c.get('version_tuple',[]))>tuple(a.get('version_tuple',[]))),
                'can_validate':s.get('phase')=='installing','can_rollback':bool(s.get('transaction') or s.get('last_backup')),
                'message':s.get('message','当前配置：76×130 mm，旋转180°。')}
    def check(self):
        if self.state.get('phase') in BUSY:raise UpdateError('升级进行中，请先完成验证或回退。')
        directory=self.updates/'downloads';directory.mkdir(exist_ok=True)
        tmp=directory/(uuid.uuid4().hex+'.part')
        try:
            opener=urllib.request.build_opener(SafeRedirect())
            req=urllib.request.Request(OFFICIAL,headers={'User-Agent':'LocalPDDPrintUpdater/1.1'})
            with opener.open(req,timeout=25) as response,tmp.open('wb') as f:
                if not trusted_url(response.url):raise UpdateError('下载来源未通过官方域名检查。')
                final_url=response.url;total=0
                while True:
                    b=response.read(1024*1024)
                    if not b:break
                    total+=len(b)
                    if total>300*1024*1024:raise UpdateError('安装包超过300MB限制，已停止。')
                    f.write(b)
            v=fixed_version(tmp);sha=digest(tmp);dest=directory/(sha+'.exe')
            if dest.exists():tmp.unlink()
            else:os.replace(tmp,dest)
            current=tuple(self.active['version_tuple']);baseline=self.active.get('installer_sha256')
            available=v>current
            if available:message='发现官方新版 '+version_text(v)+'，可先备份再升级。'
            elif v==current and baseline and sha!=baseline:message='官方包版本号相同但文件已变化，未将其视为可自动升级的新版。'
            elif v<current:message='官方返回版本不高于已安装版本，未开放降级安装。'
            else:message='当前已是检测到的官方版本 '+version_text(v)+'。'
            c={'path':str(dest),'sha256':sha,'version':version_text(v),'version_tuple':list(v),'url':final_url,'available':available,'checked_at':stamp(),'message':message}
            atomic(self.updates/'candidate.json',c)
            return {'ok':True,**c}
        finally:tmp.unlink(missing_ok=True)
    def _ignore(self,directory,names):
        p=Path(directory)
        return [n for n in names if n in EXCLUDE or (p.name.lower()=='spool' and n.lower()=='printers')]
    def _copy_prefix(self,source,target):
        shutil.copytree(source,target,symlinks=True,ignore=self._ignore)
    def _rebase(self,prefix,old,new):
        for p in [prefix/'system.reg',prefix/'user.reg',prefix/'userdef.reg',*(prefix/'drive_c').glob('*.reg')]:
            if not p.is_file():continue
            raw=p.read_bytes()
            if raw.startswith(b'\xff\xfe'):p.write_text(raw.decode('utf-16').replace(str(old),str(new)),encoding='utf-16')
            else:p.write_bytes(raw.replace(str(old).encode(),str(new).encode()))
        z=prefix/'dosdevices/z:'
        if z.is_symlink():z.unlink();z.symlink_to(self.root,target_is_directory=True)
    def snapshot(self):
        self.settings
        a=self.active
        exe=self.prefix/'drive_c'/a['client_relative']
        size=sum(p.stat().st_size for p in self.prefix.rglob('*') if p.is_file() and not p.is_symlink())
        if shutil.disk_usage(self.root).free < size*3+512*1024*1024:raise UpdateError('备份与隔离升级所需空间不足。')
        backups=self.root/'backups';backups.mkdir(exist_ok=True,mode=0o700)
        folder=backups/stamp();folder.mkdir(mode=0o700)
        self._copy_prefix(self.prefix,folder/'prefix')
        shutil.copytree(self.root/'printing',folder/'printing',symlinks=True)
        active=dict(a);active['client_sha256']=digest(exe)
        atomic(folder/'active.json',active);atomic(folder/'settings.json',self.settings)
        manifest={'active':active,'files':{}}
        for name in ['active.json','settings.json','printing/label.ppd','printing/spool.sh']:
            manifest['files'][name]=digest(folder/name)
        manifest['client_sha256']=digest(folder/'prefix/drive_c'/a['client_relative'])
        atomic(folder/'manifest.json',manifest)
        (folder/'COMPLETE').write_text('complete\n')
        return folder
    def verify_snapshot(self,folder):
        folder=self.checked_path(folder,self.root/'backups')
        if not (folder/'COMPLETE').is_file():raise UpdateError('备份未完整完成，不能用于回退。')
        m=load(folder/'manifest.json')
        for name,sha in m.get('files',{}).items():
            p=self.checked_path(folder/name,folder)
            if digest(p)!=sha:raise UpdateError('备份完整性检查失败，未替换现有版本。')
        a=load(folder/'active.json');exe=folder/'prefix/drive_c'/a['client_relative']
        if digest(exe)!=m.get('client_sha256'):raise UpdateError('备份组件文件校验失败。')
        return folder,a
    def _new_transaction(self,backup,kind):
        t={'id':stamp(),'backup':str(backup),'old_active':self.active,'kind':kind}
        t['stage']=str(self.updates/('stage-'+t['id'])/'prefix')
        t['previous']=str(self.updates/('previous-'+t['id'])/'prefix')
        return t
    def prepare(self):
        self.require_idle();self.settings
        c=load(self.updates/'candidate.json')
        if not c.get('available'):raise UpdateError('请先检查新版；当前没有可升级的新版本。')
        installer=self.checked_path(c['path'],self.updates/'downloads')
        if digest(installer)!=c['sha256'] or tuple(fixed_version(installer))!=tuple(c['version_tuple']):raise UpdateError('安装包完整性或版本校验失败。')
        self.gate(True);self.write_state(phase='backing_up',message='正在备份，打印已暂停。',transaction=None)
        try:
            self.runtime.stop();backup=self.snapshot();t=self._new_transaction(backup,'upgrade')
            self.write_state(phase='staging',transaction=t)
            stage=Path(t['stage']);stage.parent.mkdir(parents=True)
            self._copy_prefix(backup/'prefix',stage);self._rebase(stage,self.prefix,stage)
            t['candidate']=c
            self.write_state(phase='installing',transaction=t,message='请完成官方安装向导，再点击验证升级；打印暂时暂停。')
            t['installer_pid']=self.runtime.installer(stage,installer)
            self.write_state(transaction=t)
            return {'ok':True,'phase':'installing','message':'旧版已备份。请阅读并完成官方安装向导，完成后点击“验证升级”。'}
        except Exception as e:
            return self._failed(e)
    def discover(self,prefix):
        choices=[]
        for p in (Path(prefix)/'drive_c/Program Files/PddPrint').glob('*/PDDPrintClient.exe'):
            if not re.fullmatch(r'\d+(?:\.\d+){2,5}',p.parent.name):continue
            v=fixed_version(p);choices.append((v,tuple(map(int,p.parent.name.split('.'))),p))
        if not choices:raise UpdateError('新版安装目录未找到可识别的官方客户端。')
        v,_,p=max(choices)
        return {'client_relative':p.relative_to(Path(prefix)/'drive_c').as_posix(),'version':version_text(v),'version_tuple':list(v),'client_sha256':digest(p)}
    def _promote(self,t,a):
        stage=self.checked_path(t['stage'],self.updates);previous=self.checked_path(t['previous'],self.updates)
        self.runtime.stop();self.write_state(phase='promoting',transaction=t)
        self._rebase(stage,stage,self.prefix)
        previous.parent.mkdir(parents=True,exist_ok=True)
        self.prefix.rename(previous)
        stage.rename(self.prefix)
        atomic(self.root/'active.json',a)
        self.runtime.start(self.prefix,a['client_relative'])
        tests=self.runtime.verify(self.prefix,a['client_relative'],self.settings)
        self.gate(False)
        self.write_state(phase='idle',transaction=None,last_backup=t['backup'],message='验证通过，当前版本 '+a['version']+'；76×130与180°设置已保留。',last_tests=tests)
        return {'ok':True,'phase':'idle','version':a['version'],'tests':tests,'message':'组件已切换到 '+a['version']+'，连接、纸张及合成PDF检查通过。尚未验证实际标准面单出纸。'}
    def validate(self):
        s=self.state;t=s.get('transaction')
        if s.get('phase')!='installing' or not t:raise UpdateError('没有等待验证的升级。')
        if self.runtime.installer_running():raise UpdateError('官方安装向导尚未退出，请完成后再验证。')
        try:
            self.write_state(phase='validating',message='正在验证隔离环境。')
            stage=self.checked_path(t['stage'],self.updates);a=self.discover(stage)
            if tuple(a['version_tuple'])<tuple(t['candidate']['version_tuple']) or a['client_sha256']==t['old_active']['client_sha256']:
                raise UpdateError('未检测到预期新版，安装可能已取消或尚未完成。')
            a['installer_sha256']=t['candidate']['sha256']
            self.runtime.stop();self.runtime.start(stage,a['client_relative'])
            self.runtime.verify(stage,a['client_relative'],self.settings)
            return self._promote(t,a)
        except Exception as e:return self._failed(e)
    def _restore_transaction(self,t,reason):
        backup,a=self.verify_snapshot(t['backup'])
        self.runtime.stop();previous=Path(t['previous'])
        if previous.exists():
            if self.prefix.exists():
                failed=self.updates/('failed-'+stamp());self.prefix.rename(failed)
            previous.rename(self.prefix)
        elif not self.prefix.exists():
            restore=self.updates/('restore-'+stamp())
            self._copy_prefix(backup/'prefix',restore);restore.rename(self.prefix)
        atomic(self.root/'active.json',a)
        shutil.copytree(backup/'printing',self.root/'printing',dirs_exist_ok=True,symlinks=True)
        atomic(self.root/'settings.json',load(backup/'settings.json'))
        self.runtime.start(self.prefix,a['client_relative'])
        self.runtime.verify(self.prefix,a['client_relative'],self.settings)
        self.gate(False)
        self.write_state(phase='idle',transaction=None,message='升级未通过，已恢复 '+a['version']+'。原因：'+str(reason),last_error=str(reason))
        return {'ok':False,'rolled_back':True,'version':a['version'],'message':'升级未通过，已恢复旧版 '+a['version']+'。'+str(reason)}
    def _failed(self,error):
        t=self.state.get('transaction')
        try:
            if t:return self._restore_transaction(t,error)
            a=self.active;self.runtime.start(self.prefix,a['client_relative']);self.runtime.verify(self.prefix,a['client_relative'],self.settings)
            self.gate(False);self.write_state(phase='idle',transaction=None,message='操作未完成，原版本已恢复。'+str(error))
            return {'ok':False,'rolled_back':True,'message':'操作未完成，原版本已恢复。'+str(error)}
        except Exception as restore_error:
            self.write_state(phase='rollback_error',message='自动回退未完全通过，请保留备份并重试回退。',last_error=str(error),rollback_error=str(restore_error))
            return {'ok':False,'rolled_back':False,'message':'自动回退未完全通过。请点击回退重试；打印保持暂停。'+str(restore_error)}
    def rollback(self):
        s=self.state
        if s.get('transaction'):
            self.runtime.idle();return self._restore_transaction(s['transaction'],'用户请求回退。')
        self.require_idle();folder=s.get('last_backup')
        if not folder:raise UpdateError('尚无可用的上一版备份。')
        target,a=self.verify_snapshot(folder)
        self.gate(True);self.write_state(phase='backing_up',transaction=None)
        try:
            self.runtime.stop();current=self.snapshot();t=self._new_transaction(current,'manual_rollback')
            self.write_state(phase='restoring',transaction=t)
            stage=Path(t['stage']);stage.parent.mkdir(parents=True)
            self._copy_prefix(target/'prefix',stage)
            self._rebase(stage,self.prefix,stage)
            shutil.copytree(target/'printing',self.root/'printing',dirs_exist_ok=True,symlinks=True)
            atomic(self.root/'settings.json',load(target/'settings.json'))
            return self._promote(t,a)
        except Exception as e:return self._failed(e)
    def recover(self):
        s=self.state
        if s.get('phase') in {'backing_up','staging','validating','promoting','restoring'}:
            return self._failed('检测到上次升级中断。')
        if s.get('phase')=='rollback_error':raise UpdateError('上次回退未通过，请点击回退重试；打印仍暂停。')
        if s.get('phase','idle')=='idle':self.gate(False)
        return {'ok':True,'phase':s.get('phase','idle'),'message':s.get('message','')}
    def verify_current(self):
        if self.state.get('phase') in BUSY:raise UpdateError('升级尚未完成。')
        a=self.active;tests=self.runtime.verify(self.prefix,a['client_relative'],self.settings)
        return {'ok':True,'tests':tests,'message':'当前版本连接、纸张和合成PDF检查通过，未提交实际打印。'}

def cli():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['status','check','prepare','validate','rollback','recover','verify'])
    a=p.parse_args();m=Manager(Path(__file__).resolve().parent)
    try:
        if a.action=='status':r=m.status()
        else:
            with m.lock():r=getattr(m,{'verify':'verify_current'}.get(a.action,a.action))()
    except Exception as e:r={'ok':False,'message':str(e)}
    print(json.dumps(r,ensure_ascii=False));return 0 if r.get('ok') else 1
if __name__=='__main__':sys.exit(cli())
