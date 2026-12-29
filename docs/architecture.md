# 架构设计

应用实现文件列表、预览、批量导出、后台调度与 Windows 构建。

## 依赖方向

| src/monkeyclean 下的模块 | 职责 | 可调用的项目模块 |
| --- | --- | --- |
| __main__.py、app.py | 启动 Qt、组装依赖、管理退出 | ui、services |
| ui | 文件列表、参数面板、预览画布、Qt 任务适配器 | services |
| services | 图片会话、任务编排、缓存、批量导出 | core、image_io |
| core | 纯数组处理、不可变参数、算法模式 | 无 |
| image_io | 本地路径、Pillow 编解码、PNG 与 ZIP 写入 | 无 |

公共名称和宣传语定义于根包。仅入口和 ui 依赖 Qt。core 不读写文件，不修改输入，不持有窗口状态。运行时不访问网络，不引入模型、遥测、登录、数据库或浏览器框架。

## 一张图的生命周期

1. 文件对话框和拖放共用导入服务。用 pathlib.Path 和 Pillow 处理中文、空格和特殊字符路径。验证实际格式，支持 PNG、JPEG/JPG、WEBP、BMP。先执行 EXIF 方向校正，再规范为 RGB 或 RGBA。损坏文件按项报错。
2. 每项拥有稳定 ID、来源路径、缩略图、状态和参数快照。会话维护顺序与当前 ID。切换复用缓存，删除和清空只移除会话项，释放缓存并取消相应任务。
3. image_io 将 RGB 转为连续 BGR uint8 数组，透明图转为 BGRA。服务层分离原有 Alpha，完全透明像素用白色填入估算用副本。后处理结束后两份 Alpha 归一化相乘并舍入，防止隐藏像素重新显现。
4. 以[基准实现](../src/monkeyclean/core/baseline.py)验证自适应模式，另有全局阈值、强阴影和浅色笔迹模式。默认保留原色，重置使用同一份默认参数定义。新增效果与基准分开测试。
5. 预览共用缩放和平移变换，支持对比、滚轮、拖动、适窗和 1∶1。棋盘格、白色和深色只在显示时合成。转成 Qt 图像时明确通道顺序和行跨度，复制或保留底层数组直到绘制结束。
6. 工作区使用两种不可变参数快照，独立存放在每个 Entry。透明化使用 Settings 和原有四种 Mode。纸张净化使用 PaperSettings，按 [纸张净化算法](paper.md) 从原始灰度、BGR 或 BGRA 生成三通道 BGR。带 Alpha 的输入先按不透明度与白色合成，避免隐藏的颜色透出。
7. 导出时固定参数快照与格式，逐张读取方向校正后的原尺寸数据。背景透明化写 RGBA PNG，追加 `_transparent`。纸张净化写 RGB PNG 或 JPG（质量 96，4:4:4），追加 `_cleaned`。文件和 ZIP 条目重名时追加序号。Windows 上同目录临时文件通过排他重命名发布，取消时保留已完成文件、丢弃未完成的 ZIP。单图失败继续并在结束时汇总。压缩包写入失败会丢弃整个未完成归档。

## 并发和资源

Qt 主线程只更新界面。使用 ThreadPoolExecutor 工作任务执行解码、算法和导出，通过信号返回结果。滑块变化合并短时间内的重复请求。预览请求携带源路径、不可变参数与递增令牌，返回时核对当前令牌，丢弃过期结果。清空后不复用旧令牌。

每项保留一份小缩略图，预览只缓存当前图片。限制并发原图数量，批处理在文件之间检查取消标志。退出时停止派发，等待活动写入安全结束。错误信息指向具体操作，默认不持久化图片、路径或日志。

### 双模式预览

PreviewCache 保存一个只读原图和一份当前模式快照。键包含路径、修改和创建时间、文件大小及文件标识。切换模式可复用已解码图，按快照类型重建估算。修改净化滑块只重算掩码、浓度及颜色。Jobs 的 60 ms 单次计时器合并输入，最多一个运行中的预览和一个待处理请求。切换图片或模式时立即清空旧结果，工作线程返回时检查 revision，窗口还要检查 token。导出和导入与预览分开调度，活动任务退出后才销毁 Qt 对象。

```python
from monkeyclean.core.paper import PaperSettings, clean_paper, prepare_paper
from monkeyclean.image_io.pixels import load_image, to_pillow

photo = load_image("artifacts/paper/photo.jpg")
rgb = to_pillow(clean_paper(photo))
snapshot = prepare_paper(photo)
gray = snapshot.render(PaperSettings(keep_color=False))
```

### 透视和打印尺寸

PaperSettings 的角点按 EXIF 定向后的像素中心归一化，左上、右上、右下、左下依次排列。手动角点优先。自动模式按源文件修订缓存检测结果（包括失败），从全分辨率原图开始检测，避免缩略预览和导出选到不同边界。几何信息随同当前令牌回传。切换角点重建净化快照，单改 DPI、旋转或纸张不重复估算光照。

[检测](detection.md) → 单次透视重采样 → 净化 → 无插值的整直角旋转 → [尺寸适配](sizes.md)。等比例裁剪先取居中的可见区域，避免在极端比例下建立巨大中间图。预览限制在约 600 万像素，导出重新读取原图，按毫米与 DPI 计算最终像素。PNG 用整数像素每米记录密度，JPG 写入 JFIF DPI。透明化分支不经过这条路径。

## 背景透明化计算接口

```python
from dataclasses import replace
from monkeyclean.core.settings import Mode, Settings
from monkeyclean.image_io.pixels import load_image, to_pillow
from monkeyclean.services.processing import prepare, process

original = load_image("samples/input/原图.jpg")
params = Settings(mode=Mode.ADAPTIVE)
full = process(original, params)
rgba = to_pillow(full)

snapshot = prepare(original, params)
darker = snapshot.render(replace(params, density=125))
defaults = params.reset()
```

- Pillow 入口先按 EXIF 定向，再从 RGB/RGBA 转成 BGR/BGRA。直接传 NumPy RGB/RGBA 时，调用方须先用 cv2.cvtColor 转序。process 接受非空 uint8 的 H×W、H×W×1 灰度或 H×W×3/4 BGR(A)。输出是自有的同尺寸 H×W×4 直通 BGRA，Alpha 0 全透明，255 不透明。to_pillow 转回 RGB(A)。中间计算不经过 JPEG。
- process 在调用期间只读借用，调用方须避免同时写原数组。prepare 复制原像素并冻结缓存，渲染结果互不共享。每个工作线程可用同一快照独立 render。预览缩放从原图派生，缓存键包含图片修订号、预览尺寸、模式和有效估算范围。切换键时重新 prepare，其余参数重新映射 Alpha 并后处理。全尺寸导出重新读取原始像素或对应快照。不可把上次输出传回算法。
- 计算模块不含 Qt。GUI 按 SLIDERS 读范围，用 Settings().active_fields() 或当前实例的 active_fields() 判断控件可用性。用 dataclasses.replace 生成新参数，reset() 回到完整默认值。滑块步进为整数，映射后可能因奇数核、8 位量化或饱和而出现相邻档结果一致。

### 四种模式

| Mode | 适用范围与实现 |
| --- | --- |
| ADAPTIVE | 手绘图、拍照文字。椭圆闭运算后高斯平滑，估计纸面亮度。局部亮度差扣除过滤值，按背景归一化后乘 1.25。默认逐像素匹配独立基准。 |
| GLOBAL | 光照均匀的电子图、扫描件。阈值减过滤值后作为透明端点，在过渡宽度内线性映射，保留半透明边缘。 |
| SHADOW | 光照突变、投影。小核未模糊闭运算跟踪阴影边缘，取与大核平滑背景较暗者。大、小闭运算差超过 32 时回退到大核闭运算与平滑背景的较暗者，保护较宽实心笔画。按强度与 Adaptive 背景线性混合。 |
| FAINT | 浅铅笔和低对比线稿。先以 3×3 高斯抑噪，再结合闭运算背景差和 7×7 邻域对比度，强响应保留。柔性抑制孤立噪声后按 255s/(s+16) 提升微弱信号。 |

灰度、形态学和输出为 uint8，差分归一化和软映射使用 float32，分母有下限。自适应、阴影和全局结果限制到 0–255 后截断。笔迹处理顺序为粗细、柔和、浓度及颜色。膨胀同步取最大 Alpha 对应的笔色，柔化时先预乘再还原，防止白边。最后与原 Alpha 合成。中性参数不锐化，不变色。

### Settings 参数

| 字段 | 类型及范围 | 默认值 | 用途 |
| --- | --- | --- | --- |
| mode | Mode 枚举 | ADAPTIVE | 选择提取器 |
| filter_level | int 0–100 | 30 | 全模式，越高过滤越强。普通模式乘 0.3，浅色乘 0.15，单位为灰度级 |
| radius_percent | int 50–250 | 100 | 除 Global 外，基准核直径的百分比，取整再置奇数 |
| shadow_percent | int 0–100 | 100 | 仅 Shadow，校正权重百分比，0 恢复自适应背景 |
| threshold | int 32–255 | 250 | 仅 Global，过滤前的亮度上限 |
| transition | int 1–255 | 180 | 仅 Global，透明到不透明的灰度跨度 |
| density | int 0–200 | 100 | Alpha 百分比，封顶 255 |
| thickness | int −3–3 | 0 | 椭圆核半径，单位为像素，负值腐蚀，正值膨胀 |
| softness | int 0–100 | 0 | 0 关闭，否则高斯标准差为 0.3 + 0.017 × 档位，单位为像素 |
| keep_color | bool | True | 保留原始笔色 |
| color | RGB 三元组，每项 int 0–255 | (0,0,0) | 仅关闭原色后启用，可选 BLACK、DARK_GRAY (64,64,64) 或自定义色 |
