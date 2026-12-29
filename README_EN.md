<div align="center">

[简体中文](README.md) · **English**

<img src="src/monkeyclean/assets/monkey-512.png" width="128" alt="Monkey Clean">

# Monkey Clean

**Give your images a bath.**

[![GitHub Release](https://img.shields.io/github/v/release/MONKEY1117/MonkeyClean?color=287be6)](https://github.com/MONKEY1117/MonkeyClean/releases/latest)
[![License](https://img.shields.io/github/license/MONKEY1117/MonkeyClean?color=26856a)](LICENSE)
![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011%20x64-2476ca)
[![Python](https://img.shields.io/badge/Python-3.12-365674)](pyproject.toml)
[![Downloads](https://img.shields.io/github/downloads/MONKEY1117/MonkeyClean/total?color=158477&label=Downloads)](https://github.com/MONKEY1117/MonkeyClean/releases)
[![GitHub Stars](https://img.shields.io/github/stars/MONKEY1117/MonkeyClean?color=b07523)](https://github.com/MONKEY1117/MonkeyClean/stargazers)

**[Download latest](https://github.com/MONKEY1117/MonkeyClean/releases/latest)　 · 　[Quick start](#quick-start)　 · 　[Report an issue](https://github.com/MONKEY1117/MonkeyClean/issues/new/choose)**

</div>

Monkey Clean is a free, open-source Windows app for handwritten notes, diagrams and photographed documents. Turn sketches into transparent illustrations, or straighten pages, remove shadows, sharpen print and combine them into an A4 PDF. Everything runs offline without an account or uploads. The interface is in Simplified Chinese.

| Workspace | Best for | Output |
| --- | --- | --- |
| **Background removal** · 背景透明化 | Diagrams, signatures and handwritten formulas | Transparent PNG or PDF |
| **Paper cleanup** · 纸张净化 · new in 1.1 | Lab forms, worksheets, tables and notes | White RGB PNG, high-quality JPEG or PDF |

![Comparing a synthetic lab sheet with its cleaned result](docs/screenshots/paper.png)

## Quick start

**Windows 10 / 11 x64 · v1.1.0**　[Portable ZIP (recommended)](https://github.com/MONKEY1117/MonkeyClean/releases/download/v1.1.0/MonkeyClean-v1.1.0-Windows-x64-Portable.zip) · [MSI installer](https://github.com/MONKEY1117/MonkeyClean/releases/download/v1.1.0/MonkeyClean-v1.1.0-Windows-x64-Setup.msi) · [Standalone EXE](https://github.com/MONKEY1117/MonkeyClean/releases/download/v1.1.0/MonkeyClean-v1.1.0-Windows-x64.exe) · [Release notes and checksums](https://github.com/MONKEY1117/MonkeyClean/releases/tag/v1.1.0)

Extract the entire `Windows-x64-Portable.zip` archive and open `MonkeyClean.exe`. Keep the adjacent `_internal` directory. Choose `Setup.msi` for a Start menu entry or `Windows-x64.exe` for a standalone file that unpacks on startup. No Python installation is required.

Use Windows 10 or 11 x64. The builds are unsigned. Download from [Releases](https://github.com/MONKEY1117/MonkeyClean/releases/latest) and compare the SHA-256 checksums. If MSVCP or VCRUNTIME is missing, install the [Microsoft x64 runtime](https://aka.ms/vs/17/release/vc_redist.x64.exe).

1. **Import** files or folders by dragging them into the workspace, or paste with `Ctrl+V`. PNG, JPEG, WebP and BMP are supported.
2. **Select a workspace** at the top. Choose 对比 and drag the divider to compare. Hold Space to see the original. The selected file and both sets of adjustments survive a workspace switch.
3. **Export** at the selected resolution with `Ctrl+S` or use `Ctrl+Shift+S` for a folder or ZIP. Existing filenames receive a numbered suffix.

## Export PDF

Select PDF under 导出格式. Use **Ctrl+S** for one page or **Ctrl+Shift+S** to merge the list in order. Each page keeps its own print size and orientation. Background removal preserves transparency. The PDF contains losslessly compressed images without searchable text.

![Choose PDF to export one page or merge the list](docs/screenshots/pdf.png)

## Clean a page for reuse

Select 纸张净化 and export with the defaults. Local illumination correction compensates for color casts and shadows while protecting fine rules and colored artwork. The white background is written to `name_cleaned.png`. Choose JPG for a smaller file.

![Simulated phone photo and paper cleanup with default settings](docs/screenshots/paper-comparison.png)

For weak ruling, increase 细线保护 (fine-line protection) or reduce 净化强度 (cleanup strength). 文字浓度 adjusts ink density. The default workflow preserves the entire EXIF-oriented frame.

For faint print, enable 文字清晰度增强 in the paper panel. Start with 印刷增强 (Print), inspect small letters at 100%, and export PNG. 自然增强 (Natural) is gentler on colorful pages. 高清黑白 gives high-contrast grayscale. These filters cannot recover missing detail.

## Straighten a photographed form and print at A4

Expand 纸张矫正与尺寸, enable 自动透视矫正 and check the page edges. If the outline is uncertain, the app keeps the whole image. Drag the four handles in 手动四角 to correct it manually. The A4 推荐 preset stretches the selected area to **2480 × 3508 pixels at 300 DPI** in portrait orientation.

![Before and after perspective correction and cleanup](docs/screenshots/before-after.png)

Use 等比例补白 to preserve proportions with white padding. 等比例裁剪 crops to fill the page and asks for confirmation. Check the blue frame first. A3–A6, ISO and JIS B5, Letter, Legal, custom millimetres, landscape and custom DPI are available. [Page sizes](docs/sizes.md)

## Remove a background

Start with Adaptive for the same default result as 1.0. White, black and checkerboard backgrounds affect the preview only. The exported `name_transparent.png` keeps its alpha channel.

![Slide the divider to compare paper and transparent output](docs/screenshots/workspace.png)

## From paper to any background

The same transparent PNG is shown over a checkerboard and on blue. The checkerboard is never exported.

![Original paper, transparent output and a blue background](docs/screenshots/comparison.png)

## Choose a mode

| Mode | Best for | Tip |
| --- | --- | --- |
| Adaptive · 自适应去底 | Drawings, notes and paper photos | Adjust filtering to remove paper texture |
| Global · 全局阈值 | Scans or uniform white backgrounds | Tune threshold and transition width |
| Shadow · 强阴影校正 | Phone shadows and uneven light | Check filled shapes as you increase correction |
| Faint · 浅色笔迹 | Pencil, pale ink and light formulas | More detail may also reveal paper texture |

## Fine-tune one image or export a batch

| Live ink controls | Batch export |
| --- | --- |
| ![Adjusting ink density and thickness](docs/screenshots/adjust.png) | ![Export progress](docs/screenshots/batch.png) |
| Keep the original ink or choose black, gray or a custom color. Control opacity, width and edge softness. | Keep individual settings or apply the current settings to all. Monitor progress or cancel. |

Preview over a checkerboard, white or black. Zoom with the mouse wheel and drag to pan. Choose a light or dark theme.

![Dark theme](docs/screenshots/dark.png)

Previews above six megapixels are downsampled. Export uses the oriented original at full resolution. Inspect broad solid shapes and faint strokes after export. All demonstration images are synthetic.

<details>
<summary><strong>Developers · Run, test and build</strong></summary>

Windows x64, Python 3.12, PySide6, OpenCV, NumPy and Pillow. Tests use pytest and Ruff. Builds use PyInstaller.

```powershell
py -3.12 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements-dev-win64.txt -e ".[dev]"
& $py -m monkeyclean
& $py -m pytest -q
& $py -m tools.build_windows
```

[Architecture](docs/architecture.md) · [Build instructions](docs/BUILD.md) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

</details>

## License

© 2026 MONKEY1117. Original code and artwork are available under the [MIT License](LICENSE). Third-party software remains under its own licenses. See the [notices and corresponding source](THIRD_PARTY_NOTICES.md).

If Monkey Clean helped you prepare your drawings, consider starring the project.
