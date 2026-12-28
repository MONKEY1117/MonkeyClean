# Windows 构建与复核

## 环境

Windows x64、官方 CPython 3.12 x64、Microsoft Visual C++ v14 x64 运行库。安装器构建使用 Python 3.12 自带的 msilib，不适用 Python 3.13。命令在仓库根目录的 PowerShell 执行。

```powershell
py -3.12 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements-dev-win64.txt -e ".[dev]"
& $py -m pip check
& $py -m ruff check .
& $py -m ruff format --check .
& $py -m pytest -q
& $py -m tools.build_windows
& $py -m tools.verify_windows
& $py -m tools.check_frozen
```

首次安装需要网络或本地包源。构建脚本读入 pyproject.toml 和 src/monkeyclean/assets 下的图标，通过 packaging/windows.spec 共享依赖分析，输出目录版、便携 ZIP、独立 EXE、MSI 和 Notices ZIP。构建时关闭运行中的旧版本。脚本更新 release 下同名构建产物，--trial 在 build/windows/trial 中独立试构建。

本项目使用系统提供的 Visual C++ 运行库。构建不分发微软的运行库 DLL。NumPy Windows wheel 中使用专有文件名的 MSVCP140 导入在临时打包副本中改为系统 DLL 名称，原 wheel 和算法保持不变。未打包 OpenCV 视频插件、分类器数据或浏览器组件。

## 复核

verify_windows 检查程序的 x64 GUI 子系统、资源、ZIP 解压内容及 MSI 管理展开后的逐文件校验值。check_frozen 在临时目录内启动三个版本各两次，用合成图片运行四模式、透明 PNG、批量 PNG、ZIP 和重启检查，子进程的 PATH 只保留 Windows 系统路径。结果在 artifacts/frozen.json。管理展开不会注册安装或创建快捷方式，不能替代安装和卸载测试。

## Qt 源码与重新链接

[第三方说明](../THIRD_PARTY_NOTICES.md) 列有动态库位置、对应源码及替换方法。构建定制库时，请根据对应源码中的说明使用兼容的 MSVC x64 工具链构建 Qt Base、SVG、Image Formats 和 Qt for Python。按需替换构建环境中的 Qt DLL、插件和两项 Python 绑定，然后直接运行构建命令，避免重装锁定依赖覆盖定制文件。无需项目方签名或密钥。

公开分发二进制文件时应一并提供所用版本对应源码、构建信息、许可文本与校验和。原始 Qt 源码压缩包独立于本地 PyInstaller 构建，不在应用运行时下载。
