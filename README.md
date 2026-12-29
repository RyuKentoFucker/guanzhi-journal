# 观止 · 每日审美期刊 (Guanzhi Journal)

像翻实体口袋画册一样，每天只看一期来自 **Victoria & Albert Museum (V&A)**、**Cleveland Museum of Art (CC0)** 与 **The Metropolitan Museum of Art (Open Access)** 的开放馆藏特刊。

- **在线地址**：`https://ryukentofucker.github.io/guanzhi-journal/`
- **零成本全自动**：每日东京时间 `09:05 JST` 由 GitHub Actions 自动筛选 10–12 件无 AI 馆藏作品，提取真实尺寸比例与五色主色板，追加一期新刊并部署至 GitHub Pages（**无需任何 API Key 或 Secrets**）。

## 特色
- **杂志长卷排版**：封面跨页 → 卷首导语 → 交替节奏的独照装裱 / 不对称双页对开 / 全宽留白停顿 / 三联展墙 → 看图练习与馆藏索引。
- **往期日历翻阅**：上线预置 14 期完整微专题，支持月历跳转与单期直链分享（`#/issue/YYYY-MM-DD`）。
- **极致纯净阅读**：无点赞、无评论、无登录墙，默认玄石暗房，一键切换宣纸暖白画廊。
- **构图透视与配色提取**：点击任意作品进入细看模式，可在作品真实画幅上叠加「三分 / 对角 / 中轴 / √2 动态对称」参考线，并点击复制预提取的五色 HEX 色值。

## 本地预览
```bash
python3 -m http.server 8080
```
访问 `http://localhost:8080/`。

## 手动新增今日期号
```bash
pip install Pillow
python3 scripts/curate_issues.py --daily
```
