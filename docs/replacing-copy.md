# 换文案 / 换数字

所有可替换内容集中在 `content/copy.json`，改完重跑 `python tools/build.py` 即可，版式会自动重排并重新断言。

## 会员规模

```json
"scale": { "line": "约 N 家会员企业", "label": "会员规模", "token": "{{member_count}}" }
```

把 `N` 换成真实数字（例如「约 120 家会员企业」）即可；字数增加时字号不会自动缩小，
若超出沙色面板宽度，构建会因文字越界而失败，此时可把 `content/brand.json` 里的 `stat` 字号调小一档。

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
