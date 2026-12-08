# 印前检查说明

全部检查由 `tools/verify.py` 执行，结果写入 `out/preflight/report.json` 与 `report.txt`，
任何一项失败时退出码为 1，可直接用于印厂或甲方复核。检查分两层：

## 1. 场景模型层（同一份数据喂给 PDF / SVG / PNG）

| 检查 | 判据 |
| --- | --- |
| 尺寸 | 裁切 800×2000 / 850×2000 mm，页面再各加 2×3 mm 出血 |
| 出血 | 四边 3 mm，`sizes.json` 与 PDF 双份核对 |
| 支架区 | 任何文字、图标、二维码的上边界 ≤ 1900 mm（上端 100 mm 只放装饰条） |
| 底部留白 | 任何正文、图标、二维码的下边界 ≥ 200 mm |
| 主视觉 | 主视觉带高度 666.8 mm ≥ 上部 1/3，下缘落在 2/3 高度 |
| 字号 | 最小 38 mm em，按汉字墨迹高度实测 ≥ 30 mm |
| 版心 | 文字不出左右留白（800 mm 为 56 mm，850 mm 为 59.5 mm），文字之间不重叠 |
| 文案 | 无电话号码；会员规模为占位变量；咨询统一为扫码；闭门会版无嘉宾 |
| 色值 | 品牌三色与 HEX 一致，任一色总墨量 ≤ 300% |
| 图像 | 位图放置分辨率 ≥ 150 dpi |

## 2. 印刷 PDF 层（pypdf + PyMuPDF 读回）

| 检查 | 判据 |
| --- | --- |
| 页面 | 单页，MediaBox 806×2006 / 856×2006 mm |
| 裁切 | TrimBox = [3, 3, 803, 2003] mm，BleedBox = MediaBox |
| 色彩 | 内容流只有 CMYK 着色算子（k/K，sc/scn 为四分量），无 rg/RG/g/G |
| 图像 | 图像 XObject 为 DeviceCMYK，实测 dpi ≥ 150 |
| 字体 | 每个字体资源都嵌入（FontFile2）且为子集 |

## 3. 标注图

| 文件 | 内容 |
| --- | --- |
| `plate-zones__<variant>__<size>.png` | 出血/裁切线、支架区与底部留白斜线、上部 1/3 分界、左侧尺寸箭头、右侧规格核对表 |
| `plate-type__<variant>__<size>.png` | 正文放大 2.2 倍，橙框为首字墨迹，右侧橙条为实测字高、蓝条为 30 mm 下限 |
| `plate-assets__<variant>__<size>.png` | 11 个色值的 CMYK 与总墨量、页面与色彩空间、图像像素与实测 dpi、字体清单 |

标注图用系统里的 Noto Sans SC 可变字体绘制（OFL），只用于说明，不进入印刷 PDF。

## 4. 与验收条款的对应

| 验收条款 | 断言 id | 证据 |
| --- | --- | --- |
| 三款各有两种规格 | `docs.count`、`docs.<variant>`、`pdf.count` | `out/pdf/` 十份 PDF |
| 底部 200 mm 无关键信息 + 正文字高 ≥ 30 mm | `zones_bottom.*`、`type_floor.*` | `plate-zones__*`、`plate-type__*` |
| 会员规模为变量、咨询为扫码且无电话 | `copy.intro_scale`、`copy.consult_scan`、`copy.no_phone.*` | `out/preview/intro__*`、`recruit__*` |
| CMYK、出血 3 mm、图片 ≥ 150 dpi | `pdf.cmyk.*`、`pdf.bleedbox.*`、`pdf.image_dpi.*` | `report.txt`、`plate-assets__*` |
