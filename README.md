# Mac 拼多多面单兼容助手

一个第三方 macOS 面单打印兼容工具：使用用户自行安装的 **拼多多 Windows 官方打印组件 + 独立 Wine 环境**，把官方渲染输出交给 macOS CUPS 和现有 USB 打印机。

**本项目不是拼多多官方产品，也不是原生重写的面单渲染 SDK。** 不包含官方组件、Wine、Ghostscript、字体、微软运行库、打印驱动或任何订单数据。商家授权、平台协议及使用资格仍由用户自行满足。

## 已实现

- Swift / AppKit 原生启动窗口，关闭窗口后后台组件继续运行。
- 本地 WebSocket 连接检查、打印机和纸张配置回读。
- SNBC BTP-L530、76×130 mm、页面内容旋转180°；通过 CoreGraphics 重绘实现，不仅修改 PDF 旋转标记。
- 官方新版检测、升级前备份、隔离安装、切换前后验证、失败自动回退和手动回退。
- 默认禁用实际打印；验证仅生成临时合成 PDF，不申请运单或发货。
- 本地构建、初始化、离线测试及源码发布检查脚本。

```mermaid
flowchart LR
    A[风速打单网页] -->|本机 WebSocket| B[用户安装的官方组件 · Wine]
    B --> C[PostScript 打印桥]
    C --> D[Ghostscript 转 PDF]
    D --> E[CoreGraphics 旋转180°]
    E --> F[macOS CUPS · BTP-L530]
```

## 支持范围与状态

这是从一台成功打单的 Mac 环境抽取的源码预览版。原环境已确认中文及76×130 / 180°实际出纸方向；公开版改用了独立名称和数据目录，尚未在另一台全新 Mac 上完成安装和实体面单验证。

已知参考组合：WineCX 32on64 21.2.0、官方客户端 PE 版本1.8.9.9（安装目录1.8.9.1080909）、LXGW Neo XiHei。它们是兼容性记录，不代表推荐继续使用旧版依赖；使用新版本须重新验证。其他打印机、纸张、Wine版本和系统版本尚未保证兼容。

这是完整的本项目源码及构建流程，**不是下载即用、包含全部运行库的一键安装器**。尚未提供 Developer ID 签名、公证或跨机器兼容性承诺。

## 快速查看和构建

需要 macOS、Xcode Command Line Tools（Swift、CoreGraphics SDK）和 Python 3.9+。构建、离线测试及源码审查不会访问打印机或执行官方组件：

```sh
python3 -m unittest discover -s tests -v
python3 scripts/release.py
python3 scripts/build.py
```

生成 `build/Mac 拼多多面单兼容助手.app` 和 `build/tools/`。这里只编译本项目源码，不下载依赖、不启动应用、不改变系统设置。应用记录构建所用 Python 的位置，移动/卸载该解释器后需要重新构建。

首次使用前按照 [安装与依赖说明](docs/INSTALL.md) 准备一个全新独立环境，然后将构建的 `.app` 手动放入自己的 `~/Applications` 或系统“应用程序”。**不要用旧的已登录 Wine prefix 作为素材。**

## 日常使用和升级

完成配置并用合成测试标签确认纸张及方向后，打开应用，在风速中选择 `SNBC_BTP_L530`。组件运行需要5000端口；若冲突先识别占用程序，本项目不会替你更改系统设置。

检查新版 → 备份并升级 → 自行完成官方安装向导 → 验证升级。检查失败自动回退；有备份时可手动恢复。详细状态和限制见 [使用与升级](docs/USAGE.md)。

## 源码结构

| 路径 | 内容 |
| --- | --- |
| `src/App.swift` | 原生界面 |
| `src/launcher_core.py`、`wine-run.sh` | 独立组件启动与配置 |
| `src/upgrade_manager.py`、`runtime_ops.py` | 备份、升级、验证和回退 |
| `src/mac_print_bridge.py`、`rotate-pdf.swift` | PS → PDF → CUPS、内容旋转 |
| `src/probe*.py`、`configure-paper.py` | 本地协议查询与固定纸张配置 |
| `src/pe_version.py` | 标准 PE 版本资源读取，不执行安装包 |
| `scripts/` | 构建、独立环境准备、源码审查及打包 |
| `tests/` | 合成数据离线测试 |

## 隐私、许可和发布

自有源码使用 [MIT License](LICENSE)；外部依赖按 [第三方声明](THIRD_PARTY_NOTICES.md) 另行处理。MIT 不授予官方组件再分发权，也不免除 Ghostscript 等依赖的许可义务。

仓库不包含本机用户名、完整 Wine 环境、官方程序、客户面单、账号信息、安装包或运行日志。扫描工具只是辅助检查，不能证明覆盖所有秘密类型。发布时仅上传本目录的源码文件，**不要上传本机可运行环境或整个聊天工作目录**。

- [发布检查与打包](docs/RELEASING.md)
- [安全及隐私说明](SECURITY.md)
- [贡献说明](CONTRIBUTING.md)
- [当前验证记录](docs/VALIDATION.md)
