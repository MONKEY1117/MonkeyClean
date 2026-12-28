<div align="center">

**简体中文** · [English](README_EN.md)

<img src="src/monkeyclean/assets/monkey-512.png" width="128" alt="Monkey Clean">

# Monkey Clean

**给你的图片洗个澡。**

[![GitHub Release](https://img.shields.io/github/v/release/MONKEY1117/MonkeyClean?color=287be6)](https://github.com/MONKEY1117/MonkeyClean/releases/latest)
[![License](https://img.shields.io/github/license/MONKEY1117/MonkeyClean?color=26856a)](LICENSE)
![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011%20x64-2476ca)
[![Python](https://img.shields.io/badge/Python-3.12-365674)](pyproject.toml)
[![Downloads](https://img.shields.io/github/downloads/MONKEY1117/MonkeyClean/total?color=158477&label=Downloads)](https://github.com/MONKEY1117/MonkeyClean/releases)
[![GitHub Stars](https://img.shields.io/github/stars/MONKEY1117/MonkeyClean?color=b07523)](https://github.com/MONKEY1117/MonkeyClean/stargazers)

**[下载最新版](https://github.com/MONKEY1117/MonkeyClean/releases/latest)　 · 　[使用说明](docs/guide.md)　 · 　[反馈问题](https://github.com/MONKEY1117/MonkeyClean/issues/new/choose)**

</div>

Monkey Clean 是一款免费、开源、完全离线的 Windows 图片去底工具。把拍下的手绘电路图、手写公式或签名拖进窗口，就能把纸张和阴影变成透明背景，保留笔迹原有的颜色与深浅，方便插入报告、讲义和幻灯片。

无需注册，无需联网，图片始终留在本机。

![拖动蓝色分隔线，对照原始纸面与透明结果](docs/screenshots/workspace.png)

## 下载与使用

**推荐 [Windows x64 便携版 ZIP](https://github.com/MONKEY1117/MonkeyClean/releases/download/v1.0.0/MonkeyClean-v1.0.0-Windows-x64-Portable.zip)**。完整解压后打开 `MonkeyClean.exe`，保留同级的 `_internal` 文件夹。无需安装 Python。

希望从开始菜单启动？选择 [MSI 安装版](https://github.com/MONKEY1117/MonkeyClean/releases/download/v1.0.0/MonkeyClean-v1.0.0-Windows-x64-Setup.msi)。也可以直接运行 [独立 EXE](https://github.com/MONKEY1117/MonkeyClean/releases/download/v1.0.0/MonkeyClean-v1.0.0-Windows-x64.exe)，首次启动需要解压到临时目录，通常稍慢。

适用于 Windows 10/11 64 位。程序未签名，请从 [GitHub Releases](https://github.com/MONKEY1117/MonkeyClean/releases/latest) 获取并核对 SHA-256。如系统提示缺少 MSVCP 或 VCRUNTIME，请安装 [微软官方 x64 运行库](https://aka.ms/vs/17/release/vc_redist.x64.exe)。

1. **导入**　拖入图片或整个文件夹，也可按 `Ctrl+V` 粘贴。支持 PNG、JPEG、WebP 和 BMP。
2. **调整**　先试默认的自适应去底。拖动分界线检查细节，按住空格查看原图。如果细线变淡，可降低背景过滤或提高笔迹浓度。
3. **导出**　按 `Ctrl+S` 保存原分辨率透明 PNG。按 `Ctrl+Shift+S` 批量导出 PNG 或 ZIP，同名文件自动编号。

## 换个背景看效果

从左到右是原始纸面、棋盘格上的透明 PNG，以及把同一张 PNG 放到浅蓝背景后的效果。棋盘格只用于预览。

![月相观测图的原始纸面、透明结果和换底效果](docs/screenshots/comparison.png)

## 哪种模式适合你的图片？

| 模式 | 适用场景 | 调整建议 |
| --- | --- | --- |
| 自适应去底 · Adaptive | 手绘线路、手写文字、一般纸质照片 | 默认保留笔色，用背景过滤减少纸纹 |
| 全局阈值 · Global | 均匀白底的电子图片、扫描件 | 调整亮度阈值和过渡宽度，保留柔和边缘 |
| 强阴影校正 · Shadow | 手机投影、局部发灰、明暗不均 | 调高阴影校正，检查实心笔画 |
| 浅色笔迹 · Faint | 铅笔、浅墨水、低对比公式 | 增强浅线条，注意纸纹也可能变明显 |

## 逐张微调，整批导出

| 实时调整 | 批量处理 |
| --- | --- |
| ![调节笔迹浓度与线宽](docs/screenshots/adjust.png) | ![三张图片批量导出](docs/screenshots/batch.png) |
| 保留原色，或指定纯黑、深灰及自定义颜色。调节浓度、粗细和边缘柔和度。 | 每张图片独立保存本次调整，也能一键应用到全部。支持查看进度和取消。 |

在棋盘格、白底或黑底间切换，滚轮缩放、拖动平移。工作区支持浅色和深色主题。

![深色主题下的阴影校正](docs/screenshots/dark.png)

超过 600 万像素的图片使用缩略预览，导出时按原尺寸重新计算。宽实心色块和极浅笔迹建议在导出后再检查一次。以上示例均由程序绘制。

<details>
<summary><strong>开发者 · 从源码运行、测试和构建</strong></summary>

Windows x64、Python 3.12、PySide6、OpenCV、NumPy 和 Pillow。使用 pytest 与 Ruff 检查代码，使用 PyInstaller 构建。首次获取依赖需要网络或本地包源。

```powershell
py -3.12 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements-dev-win64.txt -e ".[dev]"
& $py -m monkeyclean
& $py -m pytest -q
& $py -m tools.build_windows
```

[算法与架构](docs/architecture.md) · [Windows 构建与复核](docs/BUILD.md) · [贡献指南](CONTRIBUTING.md) · [版本记录](CHANGELOG.md)

</details>

## 许可

© 2026 MONKEY1117。项目原创代码和图标采用 [MIT](LICENSE) 许可。Qt 等第三方组件按各自许可分发，详见[第三方声明与对应源码](THIRD_PARTY_NOTICES.md)。

如果 Monkey Clean 帮你省下了整理插图的时间，欢迎给项目一颗 Star。
