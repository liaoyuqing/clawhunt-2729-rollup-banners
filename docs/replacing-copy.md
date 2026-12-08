# 换文案 / 换数字

所有可替换内容集中在 `content/copy.json`，改完重跑 `python tools/build.py` 即可，版式会自动重排并重新断言。

## 会员规模（合并字段，构建期注入）

会员数量不是写死的数字，而是一个合并字段：

```json
"scale": { "line": "约 {{member_count}} 家会员企业", "label": "会员规模", "token": "{{member_count}}" }
```

- 直接 `python tools/build.py`：画面里保留 `{{member_count}}` 本身，表示"这里等一个数字"，适合作为模板交接；
- `python tools/build.py --member-count 120`：渲染成「约 120 家会员企业」；
- `--member-count N`：渲染成字面 `N`（旧版排版习惯）；
- 任何一次构建都会额外写出 `out/preview/member-scale-demo__800x2000.png`（用 120 渲染），
  用来核对注入是否生效。

字号不是固定值：`tools/model.py` 会在 76/66/56/48/44/40/38 mm 里挑一个最合适、
且能让整行落在沙色面板内的字号，所以占位符和真实数字都能排进版心；下限仍是 38 mm em（≥30 mm 字高）。

其它文案（活动名称、时间、议程、嘉宾）直接改 `content/copy.json` 再重跑构建即可。

## 活动信息

| 字段 | 说明 |
| --- | --- |
| `activity.event_name_lines` | 活动名称，一行；不超过 8 个汉字最稳 |
| `activity.event_series` | 期次，例如「第 12 期」 |
| `activity.event_time_lines` | 两行：日期、时段 |
| `activity.venue` | 地点 |
| `activity.agenda` | 四行，每行 `[时间, 议题]` |
| `activity.guests` | 嘉宾三行，闭门会版不使用 |

三种标签（公开活动 / 会员专享 / 闭门会）由 `activity.tags` 决定，生成时各出一版，
闭门会版自动隐藏嘉宾并换成「参会方式」提示框。

## 二维码

现在版面里是占位二维码（25×25 模块）。替换真实码图有两种方式：

1. 保持矢量：在 `model.py` 里把 `_qr_block(...)` 换成图片元素，放入 300 dpi 以上的位图；
2. 保持占位：直接把二维码区域当作留白，由印厂或设计师后期贴码（版面已预留 170 mm 方块与四周留白）。

## 字体

`assets/fonts/` 里是 Noto Sans SC 的三个字重子集（OFL 1.1）。新增文案若包含子集外的汉字，
`tools/fonts.py` 会依据 `content/` 与 `tools/` 里的全部字符重建子集，不需要手工操作；
请保留 `OFL.txt` 与 `assets/fonts/manifest.json`，OFL 要求随字体一同分发许可证。
