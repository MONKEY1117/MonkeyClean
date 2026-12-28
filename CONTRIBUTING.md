# 参与开发 / Contributing

欢迎提交问题和改动。请先阅读[架构和参数](docs/architecture.md)以及[构建说明](docs/BUILD.md)。目标环境为 Windows x64、Python 3.12。使用 UTF-8，四空格缩进，按 Ruff 格式提交。

- 保持本地处理。新增运行时依赖请说明用途、平台支持、许可证和离线能力。
- 使用合成数组或可公开的测试图片。不要提交签名、私人手稿、访问密钥、本机路径、构建产物或用户配置。
- 默认模式需要与独立基准四通道逐像素一致。图像接口说明尺寸、通道、类型与所有权。使用临时目录测试导出，禁止覆盖原件。
- 在虚拟环境内运行 `python -m pytest -q`、`python -m ruff check .` 与 `python -m ruff format --check .`。修改 UI 时请附合成图截图及缩放比例。
- `python -m tools.demo` 与 `python -m tools.check_layout` 可在有楷体、Georgia、Segoe Print 的 Windows 机器重建示例和截图。不要把个人图片放进示例目录。

Please keep processing offline and changes focused. Include tests and reproduction steps. Only contribute material you can license under the project terms. Use synthetic images and remove personal data from reports and screenshots.
