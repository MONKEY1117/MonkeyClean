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

Monkey Clean is a free, open-source Windows app that turns notes, signatures, sketches and circuit diagrams into transparent PNGs. It uses traditional computer vision to remove paper color, shadows and uneven lighting while preserving ink color and fine lines.

No account, network connection or upload is required. Your images stay on your computer. The current interface is in Simplified Chinese.

![Slide the divider to compare paper and transparent output](docs/screenshots/workspace.png)

## Quick start

**Download the [Windows x64 portable ZIP](https://github.com/MONKEY1117/MonkeyClean/releases/download/v1.0.0/MonkeyClean-v1.0.0-Windows-x64-Portable.zip)**, extract the whole folder and open `MonkeyClean.exe`. Keep the adjacent `_internal` directory. No Python installation is required.

Choose the [MSI installer](https://github.com/MONKEY1117/MonkeyClean/releases/download/v1.0.0/MonkeyClean-v1.0.0-Windows-x64-Setup.msi) for a Start menu entry or the [standalone EXE](https://github.com/MONKEY1117/MonkeyClean/releases/download/v1.0.0/MonkeyClean-v1.0.0-Windows-x64.exe) for a single file. The standalone build extracts itself at startup and may take longer to open.

Use Windows 10 or 11 x64. The builds are unsigned. Download from [Releases](https://github.com/MONKEY1117/MonkeyClean/releases/latest) and compare the SHA-256 checksums. If MSVCP or VCRUNTIME is missing, install the [Microsoft x64 runtime](https://aka.ms/vs/17/release/vc_redist.x64.exe).

1. **Import** files or folders by dragging them into the workspace, or paste with `Ctrl+V`. PNG, JPEG, WebP and BMP are supported.
2. **Adjust** the default Adaptive result. Choose 对比 and drag the divider to compare. Hold Space for the original. Reduce filtering or increase ink density if faint strokes disappear.
3. **Export** a full-resolution transparent PNG with `Ctrl+S`. Use `Ctrl+Shift+S` for a folder of PNGs or a ZIP. Existing filenames receive a numbered suffix.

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
