# Third-party notices · Monkey Clean 1.0.0

The MIT license applies to Monkey Clean's original code and artwork only. Third-party components retain their own copyrights, licenses and exceptions. License texts supplied by the installed distributions are included under `_internal/notices/` in the portable and MSI builds and embedded under `notices/` in the single executable. The same notices are available in the release's Notices ZIP.

## Qt and Qt for Python

**This application uses Qt 6.12.1, PySide6 Essentials 6.12.1 and Shiboken6 6.12.1 under the GNU Lesser General Public License, version 3.** Copyright The Qt Company Ltd. and contributors. See [LGPLv3](licenses/lgpl-3.0.txt), [GPLv3](licenses/gpl-3.0.txt) and the [Qt third-party attributions](licenses/Qt-third-party.txt). In binary packages these texts are in the notices folder. The modules include Core, Gui, Widgets, Network, SVG and supporting platform, image, style and TLS plugins. These libraries are unmodified.

The [v1.0.0 release](https://github.com/MONKEY1117/MonkeyClean/releases/tag/v1.0.0) provides the corresponding source alongside the binaries at no additional charge. Use the following files with the matching release. Checksums are listed in SHA256SUMS.txt.

- qtbase-everywhere-src-6.12.1.tar.xz
- qtimageformats-everywhere-src-6.12.1.tar.xz
- qtsvg-everywhere-src-6.12.1.tar.xz
- pyside-setup-everywhere-src-6.12.1.tar.xz (PySide6 and Shiboken)

Original archives are available from [Qt](https://download.qt.io/archive/qt/6.12/6.12.1/submodules/) and [Qt for Python](https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/). Upstream packages may include additional modules under separate terms. The presence of sources for other modules does not mean they are linked into this program.

You may modify, replace and relink the libraries and reverse engineer the application for debugging those modifications. No signature checks, activation, keys or device restrictions are imposed by Monkey Clean. For a portable or installed copy, close the program, back it up, then replace the corresponding DLLs, plugins or Python bindings under `_internal/PySide6/` and `_internal/shiboken6/` with compatible Windows x64 builds, retaining filenames and relative paths. Launch MonkeyClean.exe normally.

The [application source and build scripts](https://github.com/MONKEY1117/MonkeyClean/tree/v1.0.0) are supplied under MIT. To rebuild, including the single EXE, follow docs/BUILD.md and the instructions in the upstream source archives. Install your compatible libraries into the build environment instead of the stock PySide6 and Shiboken6 wheels, then run `python -m tools.build_windows`. Use the newly generated executable. A single-file executable extracts the libraries at startup, so use the portable version for direct replacement.

## Other software

| Component | Terms and included material |
| --- | --- |
| CPython 3.12.10 | Python Software Foundation License and historical notices in Python.txt. Bundled OpenSSL and libffi terms in OpenSSL.txt and libffi.txt. |
| opencv-python-headless 4.14.0.94 | MIT for the Python packaging, Apache-2.0 for OpenCV. See the wheel's LICENSE and LICENSE-3RD-PARTY. No OpenCV FFmpeg video plugin, OpenCV Qt 5 UI or Haar classifier data is shipped. |
| NumPy 2.5.5 | BSD-3-Clause and bundled notices including OpenBLAS, LAPACK, GCC runtime exception and other upstream terms. Windows packaging redirects the NumPy extensions' versioned MSVCP140 import to the system MSVCP140.dll. No computational code is changed. |
| Pillow 12.3.0 | MIT-CMU and the wheel's bundled codec notices, reproduced in the Pillow folder. |
| PyInstaller 6.22.3 | Bootloader under GPL with the [PyInstaller exception](https://pyinstaller.org/en/stable/license.html). See its COPYING and associated licenses. |
| pytest, Ruff, pefile and setuptools | Build/test tools only. Their respective upstream licenses apply. |
| Visual C++ runtime | Use the [Microsoft x64 Redistributable](https://aka.ms/vs/17/release/vc_redist.x64.exe) under Microsoft's terms if needed. System runtime files are not distributed here. |

Monkey Clean's monkey artwork and interface symbols are original vectors. Windows fonts are used through the operating system for the UI and for rasterizing synthetic sample pages. No font files are included.

## 中文说明

项目的 MIT 许可只覆盖有权授权的原创内容。Qt、PySide6、Shiboken 使用 LGPL v3，用户有权修改、替换兼容库并为调试修改而进行逆向工程。同版本 Release 附带对应源码与校验值。直接替换库时建议使用便携目录版，保留原文件名和目录层级。单文件版可按构建说明使用替换后的库重新生成。其他依赖及其内含组件按各自条款使用。
