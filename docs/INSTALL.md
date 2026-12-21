# 安装与依赖

## 前提

1. macOS 能通过厂商驱动正常识别 BTP-L530，CUPS 队列名为 `SNBC_BTP_L530`。本工具不安装或改动厂商驱动。
2. 安装 Python 3.9+ 和 Xcode Command Line Tools。Apple Silicon 上的 x86 Wine 可能需要用户自行安装 Rosetta。
3. 从相应项目/厂商官方来源准备兼容 Wine 引擎、其所需动态库、Ghostscript、LXGW Neo XiHei 静态 TrueType 字体、微软 VC++ x86 运行库和拼多多打印组件。来源及许可见 [第三方声明](../THIRD_PARTY_NOTICES.md)。
4. 确认5000端口可供本地服务使用。遇到隔空播放或其他程序占用时自行选择停止冲突服务；本项目不关闭防火墙、Gatekeeper、SIP，不导入受信任证书，不更改浏览器安全选项。若系统阻止运行，先核对来源、签名及正式签名构建，不建议关闭保护。

源码支持的 Wine 目录布局为 `wswine.bundle/bin/wine`、`bin/wineserver`，与 WineCX 32on64 引擎相符。通用 `wine` 命令不一定可直接替换。需保留该引擎完整文件布局和运行依赖，不能只拷一个可执行文件。仓库不从原付费助手提取或分发任何文件。

Ghostscript 可使用用户自行合法安装的命令，保留其所需字体/资源库。本地运行兼容性和依赖许可需要分别确认。

## 构建

在项目根目录执行：

```sh
python3 scripts/build.py
```

若 `build` 已存在，脚本会拒绝覆盖。可用 `--output` 指定新的构建目录。

## 准备全新环境

把自行下载的依赖放到仓库之外，例如其上级目录 `local-dependencies`。下面的路径需要按实际下载布局调整：

```sh
dependency_dir="$(pwd)/../local-dependencies"
python3 scripts/setup.py prepare \
  --wine-bundle "$dependency_dir/wswine.bundle" \
  --extra-libs "$dependency_dir/extra-libs" \
  --gs "$dependency_dir/ghostscript/bin/gs" \
  --font "$dependency_dir/LXGWNeoXiHei.ttf" \
  --tools build/tools
```

`--extra-libs` 对不需要额外库的引擎可省略。此步骤复制依赖到专用本地目录，尚不执行它们；不复制任何现有 prefix。目标已存在会拒绝覆盖。依赖检查失败留下的未完成目录须自行核对后处理，不会自动删除数据。

公开版数据目录固定为 `~/Library/Application Support/MacWaybillHelper`。与此前本机应用的目录相互独立。不要将原应用目录复制到公开版或上传。CLI 的 `--root` 可用于开发测试；图形界面只使用默认目录。

接下来这些步骤会执行你自行准备的软件，请先核对其来源：

```sh
python3 scripts/setup.py initialize
python3 scripts/setup.py installer \
  --file "$dependency_dir/VC_redist.x86.exe" --confirm-official-source
python3 scripts/setup.py installer \
  --file "$dependency_dir/PDDPrintClient.exe" --confirm-official-source
```

安装向导中的协议由使用者自行阅读和确认。脚本没有静默同意协议、导入账号或绕过激活的功能。微软安装包和官方组件安装包的实际文件名可能不同。

安装完成后，按实际安装位置登记客户端相对路径（相对于新环境的 `drive_c`）：

```sh
python3 scripts/setup.py activate \
  --client-relative 'Program Files/PddPrint/1.8.9.1080909/PDDPrintClient.exe'
```

上面的目录是已验证版本的例子，不应硬套未来版本。此步骤注册自有虚拟 PPD、76×130配置并启动检查；不会打印。若组件提示运行库缺失，先确认 Wine 位数及官方 VC++ x86 运行库，勿从不明网站下载单个 DLL。

## 打开应用及启用打印

先将 `build/Mac 拼多多面单兼容助手.app` 拖到自己选择的“应用程序”目录，再双击打开。安装过程不会替换已有“拼多多打印组件”应用；两套组件不能同时占用5000端口。

默认没有实际打印权限标记，收到的打印请求将失败返回，不会假报出纸成功。确认检查通过后，显式启用后续打印：

```sh
python3 scripts/setup.py printing --enable-printing
```

该命令本身不打印。先用无客户信息、写有 TEST ONLY 的单页测试标签，核对76×130、四周边框、中文和180°方向；再使用自己授权的业务流程。禁用实际打印：

```sh
python3 scripts/setup.py printing
```

启用或禁用均先做组件检查；若组件不可用，可直接移除自己目录内 `printing/ENABLED` 标记来禁用。不要同时开启新旧两套应用，避免端口冲突或误判服务。
