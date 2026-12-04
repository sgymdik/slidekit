# 構成図（試作）

AI が書くのは「中身」だけ（`spec`）。見た目は `design.json`（デザインシステム）と `render.py` のルールで決まる。

```
python tools/archdiagram/render.py tools/archdiagram/sample-spec.json out.pptx
```

- `design.json` … 色・文字・大きさ・部品の形（システムの枠・機能・データ・VIEW・連携の種類・実線/破線）。AI は名前で選ぶだけ。
- `sample-spec.json` … サンプル資料の「システム概要」を書き起こしたもの。AI に作らせる形の見本。
- 位置は `zone` と `col`・`row` だけを指定し、座標は描き手が決める。間の箱をまたぐ矢印は上を回す。

今後: Office.js（taskpane.js）へ移して、パレットから「文章 → AI → spec → 描画」にする。
