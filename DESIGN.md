# DESIGN.md — 观止 · 每日审美期刊 (Guanzhi Journal)

## 1. Primary Archetype
**01 东方「间」暗房画廊** (Default) ↔ **05 欧洲美术馆宽边装裱** (Light Mode Toggle)
Influences: *MACK Books* photobook pacing, Yasujirō Ozu pillow pauses, Ma Yuan "one corner" negative space, Saul Leiter quiet voids, Andreas Gursky clean archive grids.

## 2. Color Tokens (OKLCH Lineage · Single-Temperature Neutrals)
- **Darkroom (`data-theme="dark"`, Default)**:
  - `--canvas`: `#0E0D0C` (warm basalt)
  - `--surface-1`: `#151412`
  - `--surface-2`: `#1D1B18`
  - `--border`: `#2C2926` (lighter than both canvas & surface-1)
  - `--ink`: `#EAE6DF`
  - `--muted`: `#A09B92`
  - `--subtle`: `#757068`
  - `--accent`: `#82A6AD` (汝窑青雾, ≤ 4% area)
  - `--mat`: `#EFECE6` (muted paper mount for select solo museum plates)
- **Gallery Paper (`data-theme="light"`)**:
  - `--canvas`: `#F5F3EE` (warm rice paper)
  - `--surface-1`: `#ECE8DF`
  - `--surface-2`: `#FFFFFF`
  - `--border`: `#D5CFC2` (darker than both canvas & surface-1)
  - `--ink`: `#1A1917`
  - `--muted`: `#58534B`
  - `--subtle`: `#787268`
  - `--accent`: `#2E5A63` (深青雾)
  - `--mat`: `#FFFFFF`

## 3. Typography
- Max 2 font families: System CJK Editorial Serif (`Songti SC`, `Hiragino Mincho ProN`, `Yu Mincho`, `Noto Serif SC`, `STSong`, `Iowan Old Style`, `Georgia`, serif) + System CJK UI Sans (`PingFang SC`, `Hiragino Sans GB`, `Noto Sans SC`, `Microsoft YaHei`, sans-serif). Monospace strictly for `tabular-nums` indices, dates & HEX codes.
- Zero external blocked font requests → 0ms render, zero CLS across JP & CN.
- `lang="zh-Hans"`, `font-synthesis: none`, Chinese essay line-height `1.9`, reading width `32–38ch`.
- Restrained title weights (`400–500`), zero trailing italic gimmick words.

## 4. Spread Rhythm & Pure Reading Rules
- **Ultra-pure UI**: NO save buttons, NO notes, NO uploads, NO login, NO ads, NO social noise.
- **Navigation**: `本期` / `往期` / `关于` + Dark/Light toggle (`0ms` zero-ripple).
- **Spreads (10–12 plates per issue)**: Cover Hero (asymmetric 7/5 or Sugimoto horizon) → Issue Essay + Palette DNA ribbon → Dynamic spread sequence (`solo-mat`, `diptych-asym`, `triptych`, `bleed-wide`, `offset-quiet`, Ozu silent spacing) → Closing Reflection + Plate Catalogue Table → `上一期 / 下一期`.
- **Plate Study Viewer (Lightbox)**: Click any plate to inspect with:
  - Toggleable composition grid overlays aligned tightly to the artwork's real bounding box (`无`, `三分线`, `对角线`, `中心轴`, `√2 对称`).
  - Pre-extracted 5-swatch dominant palette strip with click-to-copy HEX.
  - Original museum archive link.
