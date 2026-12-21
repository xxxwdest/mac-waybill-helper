# 第三方依赖与许可边界

MIT 许可证仅覆盖本仓库编写的源码、脚本、虚拟 PPD 和文档，不覆盖外部软件、商标或服务。仓库及源码发布包均不包含下表中的二进制、安装包、字体或运行环境。

| 外部依赖 | 用途 | 来源与许可处理 |
| --- | --- | --- |
| Wine / WineCX 及随附库 | 运行用户安装的 Windows 官方组件 | [Wine LGPL-2.1 许可](https://github.com/wine-mirror/wine/blob/master/COPYING.LIB)、[Sikarugir 引擎项目](https://github.com/Sikarugir-App/Engines)。使用的具体引擎和各动态库按其版本自带许可处理，不能统一改标 MIT。 |
| Ghostscript | 独立进程把 PostScript 转为 PDF | [官方许可入口](https://www.ghostscript.com/licensing/)。AGPL 或商业许可；具体发行版及资源可能有其他条款。仅通过命令行调用并不自动免除许可义务。计划分发包含依赖的产品前，须重新核对整个发行方式的义务。 |
| LXGW Neo XiHei | 中文字形替代 | [字体项目及 IPA Font License 1.0](https://github.com/lxgw/LxgwNeoXiHei/blob/main/LICENSE.md)。本仓库只生成字体别名，不附带字体。 |
| 拼多多 Windows 打印组件 | 官方面单渲染与本地打印协议服务 | 闭源软件，由用户从拼多多官方渠道获得并自行同意协议。未核实再分发授权，本项目不分发、不修改组件，不声称获得平台认证。 |
| Microsoft Visual C++ Redistributable x86 | 官方组件所需运行库 | 从微软官方渠道获得，按微软条款安装。本项目不提供 DLL 或安装包。 |
| macOS、AppKit、CoreGraphics、Rosetta、打印驱动 | 图形界面、PDF 处理及设备输出 | 由系统或厂商提供，遵守各自条款；不附带驱动和系统文件。 |

本项目没有复制 ec-print 的源码；其可作为协议客户端方向的参考：[ec-print](https://github.com/gavin-hao/ec-print)。渲染仍由用户安装的官方组件完成。

本项目不提供官方面单解密实现，不替代商家授权，不访问订单或发货 API。官方名称仅用于说明兼容对象，与平台及打印机厂商不存在背书或合作关系。

后续贡献者若引入其他开源代码，应同时更新来源、版权和许可声明。源码公开不等同于获得第三方软件再分发权。
