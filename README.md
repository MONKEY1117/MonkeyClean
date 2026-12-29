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

Monkey Clean 是一款免费开源的 Windows 图片处理工具。你可以把手写公式和线路图变成透明插图，也可以把手机拍下的报告纸矫正、去阴影、增强文字，再合并成一份适合打印的 A4 PDF。所有处理都在本机完成，无需注册、联网或上传图片。

| 工作模式 | 适合的图片 | 导出 |
| --- | --- | --- |
| **背景透明化** | 手写公式、签名、手绘线路图 | 透明 PNG 或 PDF |
| **纸张净化** · 1.1 新增 | 实验报告纸、表格、试卷、笔记 | 白底 PNG、高质量 JPG 或 PDF |

![同一个窗口中对比纸张净化前后的实验报告](docs/screenshots/paper.png)

## 下载与使用

**Windows 10 / 11 x64 · v1.1.0**　[便携版 ZIP（推荐）](https://github.com/MONKEY1117/MonkeyClean/releases/download/v1.1.0/MonkeyClean-v1.1.0-Windows-x64-Portable.zip) · [安装版 MSI](https://github.com/MONKEY1117/MonkeyClean/releases/download/v1.1.0/MonkeyClean-v1.1.0-Windows-x64-Setup.msi) · [独立 EXE](https://github.com/MONKEY1117/MonkeyClean/releases/download/v1.1.0/MonkeyClean-v1.1.0-Windows-x64.exe) · [更新说明与校验值](https://github.com/MONKEY1117/MonkeyClean/releases/tag/v1.1.0)

首选以 `Windows-x64-Portable.zip` 结尾的便携版。完整解压后打开 `MonkeyClean.exe`，保留同级的 `_internal` 文件夹。用 `Setup.msi` 安装可从开始菜单启动。独立的 `Windows-x64.exe` 会自动解压到临时目录，启动稍慢。三种版本均无需安装 Python。

适用于 Windows 10/11 64 位。程序未签名，请从 [GitHub Releases](https://github.com/MONKEY1117/MonkeyClean/releases/latest) 获取并核对 SHA-256。如系统提示缺少 MSVCP 或 VCRUNTIME，请安装 [微软官方 x64 运行库](https://aka.ms/vs/17/release/vc_redist.x64.exe)。

1. **导入**　拖入图片或整个文件夹，也可按 `Ctrl+V` 粘贴。支持 PNG、JPEG、WebP 和 BMP。
2. **选择模式**　顶部选择「背景透明化」或「纸张净化」。用「对比」拖动分隔线，按住空格看原图。切换模式保留列表、选中项和两套调整。
3. **导出**　按 `Ctrl+S` 保存当前图片，或用 `Ctrl+Shift+S` 批量导出到文件夹或 ZIP。同名文件自动编号。

## 导出 PDF

在右侧「导出格式」选择 PDF。用 **导出 PDF** 保存当前页，或用 **合并 PDF** 按图片列表顺序生成一份多页文档。纸张净化保留各页的纸型和方向，背景透明化保留透明通道。PDF 为无损图片，文字不可搜索。

![在右侧选择 PDF，导出当前页或合并全部图片](docs/screenshots/pdf.png)

## 用手机照片制作白底底版

选「纸张净化」，保留默认值，点击「导出 PNG」。程序按局部光照还原纸色，保护细线和彩色印刷，保留原图的像素尺寸和版面。白色会直接写入 `原文件名_cleaned.png`，可以插入 Word 或 WPS。需要小文件时选择高质量 JPG。

![实验报告模拟照片与默认净化结果](docs/screenshots/paper-comparison.png)

若浅色横线太淡，先提高「细线保护」或降低「净化强度」。默认保留整张照片，不会重排文字。[了解算法和测试方法](docs/paper.md)

小字发灰时，在「文字与线条」下勾选「文字清晰度增强」，先试「印刷增强」，放大到 100% 查看字内空隙和表格细线。含彩色印章的页面可用「自然增强」。[查看三档设置](docs/guide.md#文字清晰度增强)

## 把斜拍的报告纸导出为 A4

展开「纸张矫正与尺寸」，勾选「自动透视矫正」，检查纸边后点击「A4 推荐」。默认采用纵向 300 DPI，强制拉伸至 **2480 × 3508 像素**。检测把握不足时保留全图，可在「手动四角」中拖动角点并实时预览。

![斜拍报告纸与矫正净化结果](docs/screenshots/before-after.png)

要让校徽保持原比例，可改选「等比例补白」。选择「等比例裁剪」前请核对蓝框，框外内容会被移除。支持 A3 至 A6、两种 B5、Letter、Legal 及自定义毫米尺寸。[查看规格与 DPI](docs/sizes.md) · [查看四角操作](docs/guide.md)

## 背景透明化

默认「自适应去底」延续 1.0 的逐像素处理。白色、黑色和棋盘格只影响预览，导出的 `原文件名_transparent.png` 保留透明通道。

![拖动蓝色分隔线，对照原始纸面与透明结果](docs/screenshots/workspace.png)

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

超过 600 万像素的图片使用缩略预览，导出时从原始图像按指定尺寸重新计算。宽实心色块和极浅笔迹建议在导出后再检查一次。以上示例均由程序绘制。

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
