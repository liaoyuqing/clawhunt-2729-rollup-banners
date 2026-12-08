# 会员空间平台 · 易拉宝三款（S4-BRAND-027）

三款易拉宝（平台介绍 / 会员招募 / 活动通用），每款两种成品规格（800×2000 mm、850×2000 mm），
印刷用 CMYK PDF、可编辑 SVG 源文件、效果图与印前检查全部由同一份场景模型生成，改文案只需改 JSON。

物料使用虚构内容：品牌名写作占位「会员空间平台」，会员规模写作「约 N 家会员企业」（N 为变量），
二维码为占位图形，活动名称、时间、议程、嘉宾均为占位数据，不出现任何客户名称。

![平台介绍 800×2000](out/preview/intro__800x2000.png)

## 交付清单

| 目录 | 内容 | 数量 |
| --- | --- | --- |
| `out/pdf/` | 印刷 PDF（CMYK、3 mm 出血、含 TrimBox / BleedBox） | 10 |
| `out/svg/` | 可编辑矢量源文件（文字仍是活字，标注了 `data-token`） | 10 |
| `out/preview/` | 整版预览 PNG（1.15 倍） | 10 |
| `out/effects/` | 效果图 PNG（单张上墙 / 三张并排） | 4 |
| `out/preflight/` | 印前检查标注图（分区、字高、色彩）、`report.txt`、`report.json` | 9 |

十份 PDF 的命名是 `<variant>__<size>.pdf`，variant 取 `intro`、`recruit`、
`activity-public`、`activity-member`、`activity-closed`（活动款三种标签各一版）。

## 规格对照

| 项目 | 要求 | 实现 | 断言 |
| --- | --- | --- | --- |
| 成品尺寸 | 800×2000 mm、850×2000 mm | 两种规格各五版 | `sizes.trim` |
| 出血 | 3 mm | MediaBox 806×2006 / 856×2006 mm，TrimBox 内缩 3 mm | `pdf.trim.*`、`pdf.bleedbox.*` |
| 色彩 | CMYK | 全部为 DeviceCMYK 着色算子（无 rg/RG/g/G） | `pdf.cmyk.*` |
| 上端支架区 | 100 mm | 内容上边界 ≤ 1900 mm，顶部沙色条为纯装饰 | `zones_top.*` |
| 底部留白 | 200 mm | 正文、图标、二维码下边界 ≥ 200 mm | `zones_bottom.*` |
| 图片分辨率 | ≥ 150 dpi | 主视觉 200 dpi 位图，实测 200 dpi | `pdf.image_dpi.*` |
| 主视觉 | 占上部 1/3 | 主视觉带 666.8 mm，下缘落在 2/3 高度 | `hero.ratio.*`、`hero.bottom.*` |
| 正文字高 | ≥ 30 mm | 最小字号 38 mm em → 实测墨迹 32.4 mm；正文 40 mm em → 34.5 mm | `type_floor.*` |
| 主色 / 辅色 / 强调 | #1F2A44 / #E8DCC8 / #E4572E | 见 `content/brand.json` 的 CMYK 构建 | `brand.*` |
| 字体 | 可商用开源中文黑体 | Noto Sans SC（SIL OFL 1.1），三个字重子集嵌入 | `pdf.fonts.*` |
| 总墨量 | ≤ 300% | 最深背景 273%，主色 235% | `ink_limit.*` |

## 一键重建

```
python tools/build.py                      # 字体 → 主视觉 → PDF → SVG → 预览/效果图/标注 → 断言
python tools/build.py --quick              # 跳过 200 dpi 位图与 PNG 预览
python tools/build.py --member-count 120   # 把会员规模注入成「约 120 家会员企业」
python tools/build.py --member-count N     # 注入字面 N（旧版排版习惯）
python tools/verify.py                     # 只跑断言，写 out/preflight/report.txt
python -m unittest discover -s tests -v
```

依赖：Python 3.11、reportlab、Pillow、pypdf、PyMuPDF、fontTools、numpy（见 `requirements.txt`）。
不需要 Ghostscript、不需要 Docker、不联网。

## 目录结构

```
content/     brand.json（色值与字号）、sizes.json（尺寸与分区）、copy.json（全部文案）
tools/       spec 读配置 · model 出版式 · render_pdf / render_svg / raster 三个渲染器 · verify 断言
assets/      Noto Sans SC 子集字体（OFL）与许可证
art/         200 dpi CMYK 主视觉底图（按规格各一份）
out/         交付产物（PDF / SVG / 预览 / 效果图 / 印前检查）
tests/       验收测试
docs/        印前说明与文案替换手册
```

## 改文案 / 改数字

1. 编辑 `content/copy.json`（活动名称、时间、议程、嘉宾都在这个文件里）；
2. `python tools/build.py`。首次出现的汉字会自动并入字体子集（按文案哈希缓存，不需要手动处理缺字）；
3. 会员规模不是写死的数字：文案里是合并字段「约 {{member_count}} 家会员企业」，
   `python tools/build.py --member-count 120` 渲染成「约 120 家会员企业」，不传参数则保留合并字段本身
   （模板交接时就该看到占位符）。每次构建都会额外产出 `out/preview/member-scale-demo__800x2000.png`，
   用 120 演示注入效果，可用来核对替换是否生效。

详细步骤见 `docs/replacing-copy.md`。

## 印前检查

`out/preflight/report.txt` 是逐项断言结果（当前 261 项全过），`report.json` 是同一份数据的机器可读版本。
三张标注图分别说明：

- `plate-zones__*.png`：出血线、裁切线、支架区、底部留白、上部 1/3 分界；
- `plate-type__*.png`：正文字高实测值与 30 mm 下限的对比（橙色为实测墨迹，蓝色为下限）；
- `plate-assets__*.png`：11 个色值的 CMYK 构建与总墨量、图像像素与实测 dpi、字体嵌入情况。

![分区标注](out/preflight/plate-zones__intro__800x2000.png)

## 已知边界

- 印刷 PDF 不含 ICC 特性文件，走 DeviceCMYK；如印厂要求 ISO Coated v2 等特性文件，可在
  PDF 输出后统一附加，版面与分色不受影响。
- 二维码是占位图形（25×25 模块、三个定位角），上线前需替换为真实码图；版面已按 170 mm 方块预留。
- 会员规模、活动名称、时间、议程为占位内容；活动款按三种标签各出一版，实际只印需要的那版。
- 字体子集只覆盖当前文案用到的字符；若替换成大量新文本，`tools/build.py` 会按新文案重建子集。

## 许可

- 代码与版式：MIT（见 `LICENSE`）。
- 字体：Noto Sans SC，SIL Open Font License 1.1（见 `assets/fonts/OFL.txt`），允许商用与再分发。
- 文案与图形为本项目虚构示例，不含任何客户资料。
