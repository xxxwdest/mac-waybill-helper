# 源码发布

公开仓库为 [xxxwdest/mac-waybill-helper](https://github.com/xxxwdest/mac-waybill-helper)。项目简介“Mac 面单打印兼容工具：独立 Wine、官方组件、CUPS，支持升级备份与回退”。不要使用官方标志或声称平台认证。

1. 阅读 README、许可证和第三方声明，确认公开范围。
2. 运行离线测试和 `python3 scripts/release.py`。
3. 在本目录创建新 Git 仓库，只添加源码文件，人工检查 `git diff --cached`。不要在上级工作目录执行 `git add .`。
4. 发布前确认暂存文件中没有运行环境、安装包、账号、截图或面单；已有 Git 历史也需检查。
5. 需要源码压缩包时执行：

```sh
python3 scripts/release.py --zip ../mac-waybill-helper-source.zip
```

打包器采用源码白名单，拒绝未知文件、符号链接和常见秘密模式；排除 `build/`、`dist/`、`.git/`、虚拟环境和 Python 缓存。不要将生成的 ZIP 放进源码目录。

CI 只做离线测试、源码扫描与编译，不下载或执行官方组件，不上传构建产物。后续版本的推送和公开发布由维护者决定；只发布经过审查的源码。

## 发布可运行安装包前

本仓库提供源码发布准备，未完成包含依赖的二进制发行审查。未来发布 app/dmg 前须重新处理：完整依赖许可和对应源码义务、官方组件再分发授权、macOS 签名公证、安装器来源验证、全新机器安装测试和真实测试标签验证。

不能把本机的完整备份 ZIP、Wine prefix 或原付费助手的安装镜像当作项目 Release。
