# Windows 构建与复核

## 环境

Windows x64、官方 CPython 3.12 x64、Microsoft Visual C++ v14 x64 运行库。安装器构建使用 Python 3.12 自带的 msilib，不适用 Python 3.13。命令在仓库根目录的 PowerShell 执行。

正式打包前，把与固定依赖匹配的 4 份原始源码压缩包放在 `build/qt-sources/`。可从 [v1.0.0 已归档的对应源码](https://github.com/MONKEY1117/MonkeyClean/releases/tag/v1.0.0) 或[第三方说明](../THIRD_PARTY_NOTICES.md)中的上游目录下载。此次沿用 PySide6 Essentials、Shiboken6 与 Qt 6.12.1，构建脚本也可读取已有 `release/` 或本版本输出目录中校验值匹配的文件。

- `pyside-setup-everywhere-src-6.12.1.tar.xz`
- `qtbase-everywhere-src-6.12.1.tar.xz`
- `qtimageformats-everywhere-src-6.12.1.tar.xz`
- `qtsvg-everywhere-src-6.12.1.tar.xz`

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

首次安装依赖需要网络或本地包源。构建脚本从 pyproject.toml 读取版本号，使用 src/monkeyclean/assets 下的图标，通过 packaging/windows.spec 共享依赖分析。v1.1.0 写入独立的 `release/v1.1.0/` 目录，包含可直接启动的 `MonkeyClean/MonkeyClean.exe`、便携 ZIP、独立 EXE、MSI、Notices ZIP、4 份 Qt 对应源码和 SHA256SUMS.txt。校验清单列出上述 8 个分发文件。重复构建同一版本前，先退出该输出目录里的程序。不同版本使用各自的目录、MSI 产品标识、组件注册表项和开始菜单快捷方式。

仅在本地验证打包流程可运行 `python -m tools.build_windows --trial`，写入 `build/windows/trial/`，跳过打包第三方源码。可用 `python -m tools.verify_windows build/windows/trial` 检查试构建。试构建不用于对外分发。

本项目使用系统提供的 Visual C++ 运行库。构建不分发微软的运行库 DLL。NumPy Windows wheel 中使用专有文件名的 MSVCP140 导入在临时打包副本中改为系统 DLL 名称，原 wheel 和算法保持不变。未打包 OpenCV 视频插件、分类器数据或浏览器组件。

## 复核

verify_windows 检查程序的 x64 GUI 子系统、图标、版本资源、MSI 版本与快捷方式、第三方许可文本及校验清单。便携 ZIP 解压内容与 MSI 管理展开内容均与目录版逐文件比对。管理展开不会注册安装或创建快捷方式，不能替代安装和卸载测试。

check_frozen 在临时目录内分别启动便携版、独立 EXE 和 MSI 展开版，每种启动两次。检查图标、导入、四种透明化算法、两种工作模式切换、透明 PNG、净化后 RGB PNG 及 JPG、批量文件和 ZIP 内容、关闭及重启。检查白底和笔画像素，使用临时偏好设置，子进程的 PATH 只保留 Windows 系统路径。结果写入 `artifacts/frozen-v1.1.0.json`。

打包自检还验证自动矫正 A4 300 DPI PNG、手动四角旋转后横向 A5 150 DPI JPG 的尺寸、打印密度及标识位置。可用 `python -m tools.perspective_benchmark`、`python -m tools.size_check` 和 `python -m tools.geometry_ui` 依次生成独立图例与报告。

## Qt 源码与重新链接

[第三方说明](../THIRD_PARTY_NOTICES.md) 列有动态库位置、对应源码及替换方法。构建定制库时，请根据对应源码中的说明使用兼容的 MSVC x64 工具链构建 Qt Base、SVG、Image Formats 和 Qt for Python。按需替换构建环境中的 Qt DLL、插件和两项 Python 绑定，然后直接运行构建命令，避免重装锁定依赖覆盖定制文件。无需项目方签名或密钥。

公开分发二进制文件时应一并提供所用版本对应源码、构建信息、许可文本与校验和。原始 Qt 源码压缩包独立于本地 PyInstaller 构建，不在应用运行时下载。
