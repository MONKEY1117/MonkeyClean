# 更新记录 / Changelog

## [1.1.0](https://github.com/MONKEY1117/MonkeyClean/releases/tag/v1.1.0) · 纸张净化与 PDF 导出 / Paper cleanup and PDF export

- 两种工作模式都支持无损单页和合并多页 PDF。纸张净化保留每页纸型，背景透明化保留透明通道。
- 可选自动透视矫正、拖动四角与实时预览，边界不可靠时保留整张照片。
- 支持 90° 旋转、八种标准纸张和自定义尺寸、横纵向、DPI 元数据、强制拉伸、等比例补白及裁剪预览。
- 新增可选文字清晰度增强，支持自然增强、印刷增强、高清黑白、逐张微调与批量导出。
- 新增纸张净化。在同一个窗口保留每张图片的两套调整，默认背景透明化算法不变。
- 估计局部光照并校正偏色，保护印刷图形和浅色横线。可调净化强度、文字浓度、细线保护和彩色保留。
- 新增白底 RGB PNG、高质量 JPG、批量文件夹和 ZIP 导出，文件名追加 `_cleaned`。
- 加入可复现的模拟文档、算法对照、双模式回归测试和 Windows 构建检查。

Both workflows support lossless single-page and merged PDF export. Optional four-corner correction, print sizes, DPI metadata and three page fitting modes are included. Paper cleanup now shares the image list and preview with background removal. Each file keeps separate adjustments. Export white RGB PNGs or high-quality JPEGs individually, in folders or as ZIP archives. The original transparency defaults are unchanged.

## [1.0.0](https://github.com/MONKEY1117/MonkeyClean/releases/tag/v1.0.0)

首个公开版本 · First public release

- 自适应、全局阈值、阴影校正、浅色笔迹四种离线算法。
- 原色与自定义颜色，支持浓度、线宽和边缘调整。
- 逐张设置、原图对比、滚轮缩放、平移与深色主题。
- 透明 PNG、ZIP、同名文件保护与批量任务取消。
- Windows x64 便携 ZIP、独立 EXE 和当前用户 MSI。

Four offline modes, per-image ink controls, split comparison, light and dark themes, and full-resolution PNG and ZIP exports. Windows x64 builds include portable, standalone and installer options.
