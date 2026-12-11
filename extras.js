/* SlideKit extras (PowerPoint). Loaded after taskpane.js by taskpane.html.
 * Independent of the main bundle: talks only to Office.js, dialog.html and the
 * local AI relay. Each command is wired as ribbon action "R_<id>".
 * Ideas implemented (2026-12-04): table tidy, number units, CAGR arrow,
 * matrix layout, connect arrow, overflow check, title outline, source unify,
 * page/confidential check, select same type, selection info, system diagram.
 */
(function () {
  "use strict";
  var AI = "https://localhost:3871/ai";
  var PT = function (v) { return Math.round(v * 100) / 100; };

  // ---------- small helpers ----------
  function note(title, text) {
    return openDialog({ kind: "form", host: "ppt", title: title, note: text, fields: [], ok: "OK", width: 34, height: 40 });
  }
  function form(title, fields, opt) {
    opt = opt || {};
    return openDialog(Object.assign({ kind: "form", host: "ppt", title: title, fields: fields }, opt), opt.width || 40, opt.height || 56);
  }
  var dialogOpen = false;
  function openDialog(payload, w, h) {
    return new Promise(function (resolve) {
      if (dialogOpen) { resolve(null); return; }
      dialogOpen = true;
      var url = new URL("dialog.html", location.href);
      url.search = "?p=" + encodeURIComponent(JSON.stringify(payload));
      Office.context.ui.displayDialogAsync(url.toString(), { width: w || 34, height: h || 40, displayInIframe: true }, function (r) {
        if (r.status !== Office.AsyncResultStatus.Succeeded) { dialogOpen = false; resolve(null); return; }
        var d = r.value;
        var done = function (v) { dialogOpen = false; try { d.close(); } catch (e) {} resolve(v); };
        d.addEventHandler(Office.EventType.DialogMessageReceived, function (a) {
          var v = null; try { v = JSON.parse(a.message); } catch (e) {}
          done(!v || v.cancel ? null : (v.value !== undefined ? v.value : v));
        });
        d.addEventHandler(Office.EventType.DialogEventReceived, function () { done(null); });
      });
    });
  }
  async function ai(prompt, system, maxTokens) {
    var ctl = new AbortController(); var t = setTimeout(function () { ctl.abort(); }, 130000);
    try {
      var r = await fetch(AI, { method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ prompt: prompt, system: system, maxTokens: maxTokens || 3000, model: "claude-sonnet-5-5" }), signal: ctl.signal });
      var j = await r.json();
      if (!r.ok) throw new Error(j.error || ("AI " + r.status));
      return j.text;
    } finally { clearTimeout(t); }
  }
  function slideSize() {
    // PowerPoint JS has no slide size API before 1.10; 16:9 default (960x540pt)
    return { w: 960, h: 540 };
  }
  async function selected(ctx) {
    var sh = ctx.presentation.getSelectedShapes();
    sh.load("items/id,items/name,items/type,items/left,items/top,items/width,items/height");
    await ctx.sync();
    return sh.items;
  }
  async function currentSlide(ctx) {
    var s = ctx.presentation.getSelectedSlides();
    s.load("items/id");
    await ctx.sync();
    if (!s.items.length) throw new Error("スライドを選んでください");
    return s.items[0];
  }
  function fail(e) { return note("実行できませんでした", String((e && e.message) || e)); }
  function run(fn) { return function (ev) { try { ev && ev.completed && ev.completed(); } catch (e) {} PowerPoint.run(fn).catch(fail); }; }

  // ---------- 1. table tidy ----------
  async function tableTidy(ctx) {
    var items = await selected(ctx);
    var t = items.filter(function (s) { return s.type === "Table"; });
    if (!t.length) throw new Error("表を選んでください");
    for (var i = 0; i < t.length; i++) {
      var tbl = ctx.presentation.getSelectedShapes().getItem(t[i].id).getTable();
      tbl.load("rowCount,columnCount");
      await ctx.sync();
      var cw = t[i].width / tbl.columnCount;
      for (var c = 0; c < tbl.columnCount; c++) tbl.columns.getItemAt(c).width = cw;
      for (var r = 0; r < tbl.rowCount; r++) {
        for (var c2 = 0; c2 < tbl.columnCount; c2++) {
          var cell = tbl.getCellOrNullObject(r, c2);
          cell.textFrame.leftMargin = 4; cell.textFrame.rightMargin = 4; cell.textFrame.topMargin = 2; cell.textFrame.bottomMargin = 2;
          if (r === tbl.rowCount - 1) cell.font.bold = true;
        }
      }
    }
    await ctx.sync();
  }

  // ---------- 2. number units ----------
  async function numberUnits(ctx) {
    var v = await form("数値の単位をまとめて変える", [
      { name: "div", label: "割る数", type: "select", value: "1000", options: [{ value: "1000", label: "÷1,000（千円→百万円など）" }, { value: "1000000", label: "÷1,000,000" }, { value: "0.001", label: "×1,000" }] },
      { name: "dec", label: "小数の桁", type: "number", value: 1 },
      { name: "scope", label: "対象", type: "select", value: "sel", options: [{ value: "sel", label: "選択図形" }, { value: "slide", label: "表示中のスライド" }] }
    ]);
    if (!v) return;
    var div = Number(v.div), dec = Math.max(0, Math.min(4, Number(v.dec) || 0));
    var shapes;
    if (v.scope === "slide") { var sl = await currentSlide(ctx); shapes = sl.shapes; shapes.load("items/id"); await ctx.sync(); shapes = shapes.items; }
    else shapes = (await selected(ctx)).map(function (s) { return ctx.presentation.getSelectedShapes().getItem(s.id); });
    var tfs = shapes.map(function (s) { var tr = s.textFrame.textRange; tr.load("text"); return tr; });
    await ctx.sync().catch(function () {});
    var n = 0;
    tfs.forEach(function (tr) {
      var txt; try { txt = tr.text; } catch (e) { return; }
      if (!txt) return;
      var out = txt.replace(/-?\d{1,3}(,\d{3})+(\.\d+)?|-?\d+(\.\d+)?/g, function (m) {
        var x = Number(m.replace(/,/g, "")); if (!isFinite(x)) return m; n++;
        return (x / div).toLocaleString("ja-JP", { minimumFractionDigits: dec, maximumFractionDigits: dec });
      });
      if (out !== txt) tr.text = out;
    });
    await ctx.sync();
    await note("数値の単位", n + " 個の数値を変えました（単位の文字は手で直してください）");
  }

  // ---------- 3. CAGR / delta arrow ----------
  async function cagrArrow(ctx) {
    var items = await selected(ctx);
    if (items.length !== 2) throw new Error("比べる 2 本の棒（図形）を選んでください");
    var a = items[0].left <= items[1].left ? items[0] : items[1], b = a === items[0] ? items[1] : items[0];
    var v = await form("CAGR の矢印", [
      { name: "v0", label: "始まりの値", type: "number", value: Math.round(a.height) },
      { name: "v1", label: "終わりの値", type: "number", value: Math.round(b.height) },
      { name: "years", label: "年数", type: "number", value: 1 }
    ]);
    if (!v) return;
    var g = Math.pow(Number(v.v1) / Number(v.v0), 1 / Math.max(1, Number(v.years))) - 1;
    var txt = "CAGR " + (g >= 0 ? "+" : "") + (g * 100).toFixed(1) + "%";
    var sl = await currentSlide(ctx);
    var y = Math.min(a.top, b.top) - 24;
    var ln = sl.shapes.addLine(PowerPoint.ConnectorType.straight, { left: a.left + a.width / 2, top: y, width: (b.left + b.width / 2) - (a.left + a.width / 2), height: 0 });
    ln.lineFormat.color = "#404040"; ln.lineFormat.weight = 1.25; ln.lineFormat.endArrowheadStyle = "Triangle";
    var tb = sl.shapes.addTextBox(txt, { left: (a.left + b.left + b.width) / 2 - 50, top: y - 22, width: 100, height: 18 });
    tb.textFrame.textRange.font.size = 10; tb.textFrame.textRange.font.bold = true;
    tb.textFrame.textRange.paragraphFormat.horizontalAlignment = "Center";
    var el = sl.shapes.addGeometricShape(PowerPoint.GeometricShapeType.ellipse, { left: (a.left + b.left + b.width) / 2 - 52, top: y - 24, width: 104, height: 22 });
    el.fill.clear(); el.lineFormat.color = "#404040"; el.lineFormat.weight = 0.75;
    await ctx.sync();
  }

  // ---------- 4. matrix layout ----------
  async function matrixLayout(ctx) {
    var items = await selected(ctx);
    if (items.length < 2) throw new Error("並べる図形を 2 つ以上選んでください");
    var v = await form("図形を表のように並べる", [
      { name: "cols", label: "列の数", type: "number", value: Math.ceil(Math.sqrt(items.length)) },
      { name: "gap", label: "間隔（pt）", type: "number", value: 8 },
      { name: "size", label: "大きさ", type: "select", value: "max", options: [{ value: "max", label: "一番大きい図形に合わせる" }, { value: "keep", label: "そのまま" }] }
    ]);
    if (!v) return;
    var cols = Math.max(1, Number(v.cols) || 1), gap = Number(v.gap) || 0;
    var sorted = items.slice().sort(function (p, q) { return Math.abs(p.top - q.top) > 10 ? p.top - q.top : p.left - q.left; });
    var w = Math.max.apply(null, sorted.map(function (s) { return s.width; }));
    var h = Math.max.apply(null, sorted.map(function (s) { return s.height; }));
    var x0 = Math.min.apply(null, sorted.map(function (s) { return s.left; }));
    var y0 = Math.min.apply(null, sorted.map(function (s) { return s.top; }));
    var sel = ctx.presentation.getSelectedShapes();
    sorted.forEach(function (s, i) {
      var r = Math.floor(i / cols), c = i % cols, o = sel.getItem(s.id);
      if (v.size === "max") { o.width = w; o.height = h; }
      o.left = PT(x0 + c * (w + gap)); o.top = PT(y0 + r * (h + gap));
    });
    await ctx.sync();
  }

  // ---------- 5. connect two shapes with an arrow ----------
  async function connectArrow(ctx) {
    var items = await selected(ctx);
    if (items.length !== 2) throw new Error("つなぐ 2 つの図形を、元 → 先の順に選んでください");
    var a = items[0], b = items[1];
    var v = await form("矢印でつなぐ", [
      { name: "style", label: "線", type: "select", value: "elbow", options: [{ value: "elbow", label: "カギ型（縦横だけ）" }, { value: "straight", label: "まっすぐ" }] },
      { name: "dash", label: "種類", type: "select", value: "solid", options: [{ value: "solid", label: "実線（データ・応答）" }, { value: "dash", label: "破線（要求）" }] }
    ]);
    if (!v) return;
    var sl = await currentSlide(ctx);
    var pts = route(a, b, v.style === "elbow");
    for (var i = 0; i < pts.length - 1; i++) {
      var p = pts[i], q = pts[i + 1];
      var ln = sl.shapes.addLine(PowerPoint.ConnectorType.straight, { left: p[0], top: p[1], width: q[0] - p[0], height: q[1] - p[1] });
      ln.lineFormat.color = "#404040"; ln.lineFormat.weight = 1.25;
      if (v.dash === "dash") ln.lineFormat.dashStyle = "Dash";
      if (i === pts.length - 2) ln.lineFormat.endArrowheadStyle = "Triangle";
    }
    await ctx.sync();
  }
  function route(a, b, elbow) {
    var ac = [a.left + a.width / 2, a.top + a.height / 2], bc = [b.left + b.width / 2, b.top + b.height / 2];
    var horiz = a.left + a.width <= b.left || b.left + b.width <= a.left;
    if (horiz) {
      var x0 = ac[0] < bc[0] ? a.left + a.width : a.left, x1 = ac[0] < bc[0] ? b.left : b.left + b.width;
      if (!elbow || Math.abs(ac[1] - bc[1]) < 2) { var y = Math.abs(ac[1] - bc[1]) < 2 ? ac[1] : (ac[1] + bc[1]) / 2; return elbow ? [[x0, ac[1]], [x1, ac[1]]] : [[x0, ac[1]], [x1, bc[1]]]; }
      var xm = (x0 + x1) / 2; return [[x0, ac[1]], [xm, ac[1]], [xm, bc[1]], [x1, bc[1]]];
    }
    var y0 = ac[1] < bc[1] ? a.top + a.height : a.top, y1 = ac[1] < bc[1] ? b.top : b.top + b.height;
    if (!elbow || Math.abs(ac[0] - bc[0]) < 2) return [[ac[0], y0], [elbow ? ac[0] : bc[0], y1]];
    var ym = (y0 + y1) / 2; return [[ac[0], y0], [ac[0], ym], [bc[0], ym], [bc[0], y1]];
  }

  // ---------- 6. overflow check ----------
  async function overflowCheck(ctx) {
    var S = slideSize();
    var slides = ctx.presentation.slides; slides.load("items/id"); await ctx.sync();
    var hits = [];
    var all = slides.items.map(function (s) { var sh = s.shapes; sh.load("items/id,items/name,items/left,items/top,items/width,items/height"); return sh; });
    await ctx.sync();
    all.forEach(function (sh, i) {
      sh.items.forEach(function (s) {
        if (s.left < -1 || s.top < -1 || s.left + s.width > S.w + 1 || s.top + s.height > S.h + 1) hits.push((i + 1) + " 枚目: " + s.name + "（スライドの外）");
      });
    });
    await note("はみ出しの点検", hits.length ? hits.slice(0, 40).join("\n") + (hits.length > 40 ? "\n…ほか " + (hits.length - 40) + " 件" : "") : "スライドの外にはみ出した図形はありません");
  }

  // ---------- 7. title outline (+ AI check) ----------
  async function titleOutline(ctx) {
    var slides = ctx.presentation.slides; slides.load("items/id"); await ctx.sync();
    var lists = slides.items.map(function (s) { var sh = s.shapes; sh.load("items/name,items/top,items/type"); return sh; });
    await ctx.sync();
    var trs = lists.map(function (sh) {
      var c = sh.items.filter(function (x) { return /title|タイトル/i.test(x.name); });
      if (!c.length) c = sh.items.slice().sort(function (p, q) { return p.top - q.top; }).slice(0, 1);
      if (!c.length) return null; var tr = c[0].textFrame.textRange; tr.load("text"); return tr;
    });
    await ctx.sync().catch(function () {});
    var lines = trs.map(function (tr, i) { var t = ""; try { t = tr ? tr.text : ""; } catch (e) {} return (i + 1) + ". " + (t || "（タイトルなし）").replace(/\s+/g, " "); });
    var v = await form("タイトルの流れ", [{ name: "ai", label: "AI で流れを点検する", type: "select", value: "no", options: [{ value: "no", label: "しない" }, { value: "yes", label: "する" }] }], { note: lines.join("\n"), width: 50, height: 70 });
    if (!v || v.ai !== "yes") return;
    var res = await ai(lines.join("\n"), "あなたはコンサルタントの資料レビュアー。スライドタイトルの並びを読み、話の流れの飛び・重複・言い切りでないタイトルを日本語で箇条書き 5 個以内で指摘する。", 1200);
    await note("AI の点検", res);
  }

  // ---------- 8. unify source/footnote position ----------
  async function sourceUnify(ctx) {
    var slides = ctx.presentation.slides; slides.load("items/id"); await ctx.sync();
    var lists = slides.items.map(function (s) { var sh = s.shapes; sh.load("items/id,items/name,items/left,items/top,items/width,items/height"); return sh; });
    await ctx.sync();
    var trs = []; lists.forEach(function (sh, i) { sh.items.forEach(function (s) { var tr = s.textFrame.textRange; tr.load("text"); trs.push({ i: i, s: s, tr: tr }); }); });
    await ctx.sync().catch(function () {});
    var src = trs.filter(function (o) { try { return /^\s*(出典|出所|Source|注)[:：]/.test(o.tr.text); } catch (e) { return false; } });
    if (!src.length) throw new Error("「出典:」「注:」で始まる文字が見つかりません");
    var ref = src[0].s; var n = 0;
    src.slice(1).forEach(function (o) {
      var sh = lists[o.i].getItem(o.s.id);
      sh.left = ref.left; sh.top = ref.top; sh.width = ref.width; sh.textFrame.textRange.font.size = 8; n++;
    });
    var r0 = lists[src[0].i].getItem(ref.id); r0.textFrame.textRange.font.size = 8;
    await ctx.sync();
    await note("出典の位置", "1 枚目の出典に合わせて " + n + " か所をそろえました（文字は 8pt）");
  }

  // ---------- 9. page number / confidential check ----------
  async function pageMarkCheck(ctx) {
    var slides = ctx.presentation.slides; slides.load("items/id"); await ctx.sync();
    var lists = slides.items.map(function (s) { var sh = s.shapes; sh.load("items/name,items/id"); return sh; });
    await ctx.sync();
    var trs = []; lists.forEach(function (sh, i) { sh.items.forEach(function (s) { var tr = s.textFrame.textRange; tr.load("text"); trs.push({ i: i, n: s.name, tr: tr }); }); });
    await ctx.sync().catch(function () {});
    var noNum = [], noConf = [];
    lists.forEach(function (sh, i) {
      var mine = trs.filter(function (o) { return o.i === i; });
      var txt = function (o) { try { return o.tr.text || ""; } catch (e) { return ""; } };
      if (!mine.some(function (o) { return /slide number|スライド番号/i.test(o.n) || /^\s*\d{1,3}\s*$/.test(txt(o)); })) noNum.push(i + 1);
      if (!mine.some(function (o) { return /confidential|機密|社外秘/i.test(txt(o)); })) noConf.push(i + 1);
    });
    await note("ページ番号と機密の表示", "ページ番号が無い: " + (noNum.length ? noNum.join(", ") : "なし") + "\n機密の表示が無い: " + (noConf.length ? noConf.join(", ") : "なし") +
      "\n\nまとめて付けるときは、挿入 > ヘッダーとフッター で「スライド番号」「フッター」をオンにしてください。");
  }

  // ---------- 10. select same type ----------
  async function selectSameType(ctx) {
    var items = await selected(ctx);
    var v = await form("同じ種類の図形を選ぶ", [{ name: "t", label: "種類", type: "select", value: items[0] ? items[0].type : "TextBox",
      options: [{ value: "TextBox", label: "テキストボックス" }, { value: "Line", label: "線" }, { value: "Image", label: "画像" }, { value: "GeometricShape", label: "図形" }, { value: "Table", label: "表" }, { value: "Group", label: "グループ" }] }]);
    if (!v) return;
    var sl = await currentSlide(ctx);
    var sh = sl.shapes; sh.load("items/id,items/type"); await ctx.sync();
    var ids = sh.items.filter(function (s) { return s.type === v.t; }).map(function (s) { return s.id; });
    if (!ids.length) throw new Error("その種類の図形はこのスライドにありません");
    sl.setSelectedShapes(ids);
    await ctx.sync();
  }

  // ---------- 11. selection info ----------
  async function selectionInfo(ctx) {
    var items = await selected(ctx);
    if (!items.length) throw new Error("図形を選んでください");
    var f = function (x) { return (Math.round(x * 10) / 10).toFixed(1); };
    var lines = items.map(function (s, i) { return (i + 1) + ". " + s.name + "  x " + f(s.left) + "  y " + f(s.top) + "  幅 " + f(s.width) + "  高 " + f(s.height); });
    var uniq = function (k) { return new Set(items.map(function (s) { return Math.round(s[k] * 10); })).size; };
    var warn = [];
    ["left", "top", "width", "height"].forEach(function (k, i) {
      var vals = items.map(function (s) { return s[k]; }), mn = Math.min.apply(null, vals), mx = Math.max.apply(null, vals);
      if (mx - mn > 0 && mx - mn < 2) warn.push(["左端", "上端", "幅", "高さ"][i] + "が " + f(mx - mn) + "pt だけずれています");
    });
    await note(items.length + " 個を選択中", lines.join("\n") + (warn.length ? "\n\n⚠ " + warn.join("\n⚠ ") : ""));
  }

  // ---------- 12. system diagram from text (AI -> spec -> draw) ----------
  var DS = {
    font: "Meiryo UI",
    c: { header: "#632E62", accent: "#92278F", text: "#000000", sub: "#404040", border: "#404040", zone_internet: "#F3EAFB", zone_closed: "#F3F3F3", data: "#45A5ED", white: "#FFFFFF" },
    link: { mulesoft: "#5982DB", denodo: "#F47920", jdbc: "#92278F", api: "#1F1F47", mq: "#595959" },
    z: { header: 22, desc: 13, item: 22, gap: 6, pad: 8, colGap: 22, rowGap: 14, title: 11, body: 9, small: 8 }
  };
  var SPEC_SYSTEM = [
    "You convert a Japanese description of a system architecture into JSON for a diagram renderer. Output ONLY JSON.",
    "Schema: {\"zones\":[{\"id\":str,\"label\":str,\"kind\":\"internet\"|\"closed\",\"cols\":int}],",
    "\"systems\":[{\"id\":str,\"name\":str,\"status\":\"new\"|\"current\",\"zone\":zoneId,\"col\":int,\"row\":int,\"desc\":str,\"items\":[[kind,name]],\"item_cols\":1|2|3}],",
    "\"links\":[{\"from\":sysId,\"to\":sysId,\"via\":\"mulesoft\"|\"denodo\"|\"jdbc\"|\"api\"|\"mq\",\"line\":\"request\"|\"response\",\"label\":str,\"num\":[int]}]}",
    "Item kinds: func, data, view (virtual view such as Denodo), note.",
    "Rules: a data-virtualization layer such as Denodo is its own system, never an item inside another system.",
    "Systems that talk to each other go in adjacent columns; data flows left to right; max 3 rows per column; max 5 items per system;",
    "total cols 4-6; names <= 12 chars; no systems that the text does not imply."
  ].join("\n");

  async function systemDiagram(ctx) {
    var v = await form("構成図を作る（AI）", [
      { name: "text", label: "システムの説明（文章でよい）", type: "textarea", value: "" },
      { name: "json", label: "または spec の JSON（あれば AI を使わない）", type: "textarea", value: "" }
    ], { width: 60, height: 80, note: "AI は中身（システム・データ・連携）だけを書き、色・大きさ・配置は SlideKit のデザインで描きます。" });
    if (!v) return;
    var spec;
    if (v.json && v.json.trim()) spec = JSON.parse(v.json);
    else {
      if (!v.text || !v.text.trim()) throw new Error("説明を入れてください");
      var t = await ai(v.text, SPEC_SYSTEM, 3500);
      t = t.trim().replace(/^```(json)?/, "").replace(/```$/, "").trim();
      spec = JSON.parse(t);
    }
    var sl = await currentSlide(ctx);
    drawDiagram(sl, spec);
    await ctx.sync();
  }

  function layout(spec) {
    var z = DS.z, left = 30, top = 112, right = 930, bottom = 520;
    var zones = spec.zones, total = zones.reduce(function (a, b) { return a + b.cols; }, 0);
    var zoneGap = 12, usable = right - left - zoneGap * (zones.length - 1);
    var colW = (usable - z.colGap * (total - zones.length) - 2 * z.pad * zones.length) / total;
    var zr = {}, boxes = {}, x = left;
    zones.forEach(function (zn) { var w = zn.cols * colW + (zn.cols - 1) * z.colGap + 2 * z.pad; zr[zn.id] = [x, top, w, bottom - top]; x += w + zoneGap; });
    var cells = {};
    spec.systems.forEach(function (s) { var k = s.zone + "|" + s.col; (cells[k] = cells[k] || []).push(s); });
    Object.keys(cells).forEach(function (k) {
      var lst = cells[k].sort(function (a, b) { return a.row - b.row; }), zrr = zr[lst[0].zone];
      var cx = zrr[0] + z.pad + lst[0].col * (colW + z.colGap), cy = zrr[1] + 20;
      lst.forEach(function (s) {
        var cols = s.item_cols || 1, rows = Math.ceil((s.items || []).length / cols);
        var h = Math.max(z.header + z.desc + 2 * z.pad, z.header + z.desc + z.pad + rows * (z.item + z.gap) + z.pad - z.gap);
        boxes[s.id] = [cx, cy, colW, h]; cy += h + z.rowGap;
      });
    });
    return { zr: zr, boxes: boxes, colW: colW };
  }
  function txt(shape, s, size, color, bold, align) {
    var tr = shape.textFrame.textRange; tr.text = s; tr.font.size = size; tr.font.color = color; tr.font.bold = !!bold; tr.font.name = DS.font;
    tr.paragraphFormat.horizontalAlignment = align || "Center";
    shape.textFrame.verticalAlignment = "Middle";
    shape.textFrame.leftMargin = 2; shape.textFrame.rightMargin = 2; shape.textFrame.topMargin = 1; shape.textFrame.bottomMargin = 1;
    shape.textFrame.wordWrap = true;
  }
  function rect(sl, x, y, w, h, fill, line, kind, dash) {
    var s = sl.shapes.addGeometricShape(kind || PowerPoint.GeometricShapeType.rectangle, { left: x, top: y, width: w, height: h });
    if (fill) s.fill.setSolidColor(fill); else s.fill.clear();
    if (line) { s.lineFormat.color = line; s.lineFormat.weight = 0.75; if (dash) s.lineFormat.dashStyle = "Dash"; } else s.lineFormat.visible = false;
    return s;
  }
  function label(sl, x, y, w, h, s, size, color, bold, align) {
    var t = sl.shapes.addTextBox(s, { left: x, top: y, width: w, height: h }); txt(t, s, size, color, bold, align); return t;
  }
  function line(sl, x0, y0, x1, y1, color, dash, head) {
    var l = sl.shapes.addLine(PowerPoint.ConnectorType.straight, { left: x0, top: y0, width: x1 - x0, height: y1 - y0 });
    l.lineFormat.color = color; l.lineFormat.weight = 1.5; if (dash) l.lineFormat.dashStyle = "Dash"; if (head) l.lineFormat.endArrowheadStyle = "Triangle";
    return l;
  }
  function drawDiagram(sl, spec) {
    var z = DS.z, c = DS.c, L = layout(spec), G = PowerPoint.GeometricShapeType;
    spec.zones.forEach(function (zn) {
      var r = L.zr[zn.id]; rect(sl, r[0], r[1], r[2], r[3], c["zone_" + zn.kind] || c.zone_closed, null);
      label(sl, r[0] + 4, r[1] + 2, 140, 14, zn.label, z.small + 1, c.sub, true, "Left");
    });
    spec.systems.forEach(function (s) {
      var b = L.boxes[s.id], x = b[0], y = b[1], w = b[2];
      rect(sl, x, y, w, b[3], c.white, c.border);
      var bw = s.status === "current" ? 56 : 50;
      var hd = rect(sl, x, y, w, z.header, c.header, null);
      // fit the name in the space left of the status badge (CJK glyph ~= 1em wide)
      var room = w - bw - 14, ts = Math.max(7, Math.min(z.title, room / Math.max(1, s.name.length * 0.95)));
      txt(hd, " " + s.name, ts, c.white, true, "Left"); hd.textFrame.wordWrap = false;
      var bd = rect(sl, x + w - bw - 4, y + 5, bw, 12, c.white, null, G.roundRectangle); txt(bd, s.status === "current" ? "現行システム" : "新システム", z.small - 1, c.header, true);
      label(sl, x + 4, y + z.header + 1, w - 8, z.desc, s.desc || "", z.small, c.sub, false, "Left");
      var cols = s.item_cols || 1, iw = (w - 2 * z.pad - (cols - 1) * z.gap) / cols, iy0 = y + z.header + z.desc + z.pad;
      (s.items || []).forEach(function (it, i) {
        var r = Math.floor(i / cols), cc = i % cols, ix = x + z.pad + cc * (iw + z.gap), iy = iy0 + r * (z.item + z.gap);
        var k = it[0], name = it[1], sh;
        if (k === "data" || k === "view") { sh = rect(sl, ix, iy, iw, z.item, c.white, c.data, G.can, k === "view"); sh.lineFormat.weight = 1.25; txt(sh, name, z.body, c.text); }
        else if (k === "note") label(sl, ix, iy, iw, z.item, name, z.small, c.sub);
        else { sh = rect(sl, ix, iy, iw, z.item, c.white, c.text); txt(sh, "⚙ " + name, z.body, c.text); }
      });
    });
    var count = {}, seen = {};
    (spec.links || []).forEach(function (l) { var k = [l.from, l.to].sort().join("|"); count[k] = (count[k] || 0) + 1; });
    var lane = 0;
    (spec.links || []).forEach(function (l) {
      var a = L.boxes[l.from], b = L.boxes[l.to]; if (!a || !b) return;
      var color = DS.link[l.via] || DS.link.api, dash = l.line === "request";
      var k = [l.from, l.to].sort().join("|"), n = seen[k] = (seen[k] || 0) + 1, off = (n - 1 - (count[k] - 1) / 2) * 24;
      var p = route({ left: a[0], top: a[1], width: a[2], height: a[3] }, { left: b[0], top: b[1], width: b[2], height: b[3] }, false);
      var x0 = p[0][0], y0 = p[0][1], x1 = p[1][0], y1 = p[1][1];
      var horiz = Math.abs(x1 - x0) > Math.abs(y1 - y0);
      if (horiz) { y0 = y1 = (y0 + y1) / 2 + off; } else { x0 = x1 = (x0 + x1) / 2 + off; }
      var block = Object.keys(L.boxes).some(function (id) {
        if (id === l.from || id === l.to) return false; var r = L.boxes[id];
        return horiz ? (r[1] < y0 && y0 < r[1] + r[3] && Math.min(x0, x1) < r[0] + r[2] && Math.max(x0, x1) > r[0]) : (r[0] < x0 && x0 < r[0] + r[2] && Math.min(y0, y1) < r[1] + r[3] && Math.max(y0, y1) > r[1]);
      });
      if (block && horiz) {
        var ly = 112 + 14 - 8 * lane++; var sx = a[0] + a[2] * 0.7, tx = b[0] + b[2] * 0.3;
        line(sl, sx, a[1], sx, ly, color, dash, false); line(sl, sx, ly, tx, ly, color, dash, false); line(sl, tx, ly, tx, b[1], color, dash, true);
        if (l.label) label(sl, (sx + tx) / 2 - 80, ly - 13, 160, 11, l.label, z.small, c.sub);
        return;
      }
      line(sl, x0, y0, x1, y1, color, dash, true);
      var mx = (x0 + x1) / 2, my = (y0 + y1) / 2, nums = l.num || [];
      if (l.label) { if (horiz) label(sl, mx - 60, my - 13, 120, 11, l.label, z.small, c.sub); else label(sl, mx + 6 + nums.length * 15, my - 6, 80, 11, l.label, z.small, c.sub, false, "Left"); }
      nums.forEach(function (nn, i) {
        var nx = horiz ? mx - nums.length * 7.5 + i * 15 : mx + 4 + i * 15, ny = horiz ? my + 2 : my - 6.5;
        var cir = rect(sl, nx, ny, 13, 13, c.accent, null, G.ellipse); txt(cir, String(nn), z.small - 1, c.white, true);
      });
    });
  }


  // ---------- 13. master / layout check (+ auto fix of old years) ----------
  // What it looks at (masters, every layout, and every slide because footers are copied per slide):
  //   A. copyright years older than this year (© 2025 / Copyright 2024 / 2020-2025) -> fixed in place
  //   B. more than one slide master (usually left over from pasted slides)
  //   C. layouts with the same name / layouts no slide uses
  //   D. placeholders on the master or layouts that stick out of the slide
  //   E. fonts on the master/layouts other than the main font
  //   F. no confidentiality text on the master
  var YEAR_RE = /((?:©|\(c\)|\(C\)|copyright)\s*)((?:19|20)\d{2})(\s*[-–〜~]\s*)?((?:19|20)\d{2})?/gi;
  function yearFixes(text, now) {
    var out = [], m; YEAR_RE.lastIndex = 0;
    while ((m = YEAR_RE.exec(text))) {
      var y1 = Number(m[2]), y2 = m[4] ? Number(m[4]) : null;
      if (y2 !== null) { if (y2 < now) out.push({ at: m.index + m[1].length + m[2].length + m[3].length, len: 4, from: m[4], to: String(now) }); }
      else if (y1 < now) out.push({ at: m.index + m[1].length, len: 4, from: m[2], to: String(now) });
    }
    return out;
  }
  async function collectTexts(ctx) {
    var S = slideSize(), now = new Date().getFullYear();
    var masters = ctx.presentation.slideMasters; masters.load("items/id,items/name"); await ctx.sync();
    var groups = []; // {where, shapes}
    var layoutLists = masters.items.map(function (m) { var l = m.layouts; l.load("items/id,items/name"); return l; });
    masters.items.forEach(function (m, i) { groups.push({ where: "マスター「" + (m.name || i + 1) + "」", kind: "master", col: m.shapes }); });
    await ctx.sync();
    layoutLists.forEach(function (ll, i) { ll.items.forEach(function (l) { groups.push({ where: "レイアウト「" + l.name + "」", kind: "layout", col: l.shapes, layoutId: l.id }); }); });
    var slides = ctx.presentation.slides; slides.load("items/id,items/layout/id"); await ctx.sync().catch(function () { slides.load("items/id"); return ctx.sync(); });
    slides.items.forEach(function (sl, i) { groups.push({ where: (i + 1) + " 枚目", kind: "slide", col: sl.shapes }); });
    groups.forEach(function (g) { g.col.load("items/id,items/name,items/type,items/left,items/top,items/width,items/height"); });
    await ctx.sync();
    var trs = [];
    groups.forEach(function (g) { g.col.items.forEach(function (s) { if (!/^(GeometricShape|TextBox|Placeholder|Unsupported)$/.test(s.type)) return; var tr = s.textFrame.textRange; tr.load("text,font/name"); trs.push({ g: g, s: s, tr: tr }); }); });
    await ctx.sync().catch(function () {});
    trs.forEach(function (o) { try { o.text = o.tr.text || ""; } catch (e) { o.text = ""; } try { o.font = o.tr.font.name || ""; } catch (e) { o.font = ""; } });
    var usedLayouts = {};
    slides.items.forEach(function (sl) { try { usedLayouts[sl.layout.id] = 1; } catch (e) {} });
    return { S: S, now: now, masters: masters.items, layoutLists: layoutLists, groups: groups, trs: trs, usedLayouts: usedLayouts };
  }
  async function fixYears(ctx, D) {
    var done = [];
    D.trs.forEach(function (o) {
      var fx = yearFixes(o.text, D.now); if (!fx.length) return;
      // replace only the 4 digits so the font/colour of the run is kept
      fx.forEach(function (f) { o.tr.getSubstring(f.at, f.len).text = f.to; });
      done.push(o.g.where + ": " + fx.map(function (f) { return f.from; }).join("・") + " → " + D.now + "（" + o.text.replace(/\s+/g, " ").slice(0, 40) + "）");
    });
    if (done.length) await ctx.sync();
    return done;
  }
  function reviewMaster(D) {
    var warn = [];
    if (D.masters.length > 1) warn.push("マスターが " + D.masters.length + " 個あります（貼り付けで持ち込まれたもの）: " + D.masters.map(function (m) { return m.name; }).join("、"));
    D.layoutLists.forEach(function (ll, i) {
      var seen = {}, dup = [], unused = [];
      ll.items.forEach(function (l) { if (seen[l.name]) dup.push(l.name); seen[l.name] = 1; if (Object.keys(D.usedLayouts).length && !D.usedLayouts[l.id]) unused.push(l.name); });
      if (dup.length) warn.push("同じ名前のレイアウト: " + dup.join("、"));
      if (unused.length) warn.push("使われていないレイアウト " + unused.length + " 個（マスター " + (i + 1) + "）: " + unused.slice(0, 8).join("、") + (unused.length > 8 ? " …" : ""));
    });
    var fonts = {};
    D.groups.forEach(function (g) {
      if (g.kind === "slide") return;
      g.col.items.forEach(function (s) {
        if (s.left < -1 || s.top < -1 || s.left + s.width > D.S.w + 1 || s.top + s.height > D.S.h + 1) warn.push(g.where + " の「" + s.name + "」がスライドの外にはみ出しています");
      });
    });
    D.trs.forEach(function (o) { if (o.g.kind !== "slide" && o.font) fonts[o.font] = (fonts[o.font] || 0) + 1; });
    var fk = Object.keys(fonts).sort(function (a, b) { return fonts[b] - fonts[a]; });
    if (fk.length > 1) warn.push("マスター/レイアウトのフォントが混ざっています: " + fk.map(function (f) { return f + "×" + fonts[f]; }).join("、"));
    if (!D.trs.some(function (o) { return o.g.kind === "master" && /confidential|機密|社外秘/i.test(o.text); })) warn.push("マスターに機密の表示がありません");
    return warn;
  }
  async function masterCheck(ctx) {
    var D = await collectTexts(ctx);
    var done = await fixYears(ctx, D);
    var warn = reviewMaster(D);
    await note("マスターの点検", (done.length ? "■ 古い年を直しました（" + done.length + " か所）\n" + done.slice(0, 30).join("\n") + (done.length > 30 ? "\n…ほか " + (done.length - 30) + " 件" : "") : "■ 古い年: なし（" + D.now + " 年）") +
      "\n\n■ 気になる点\n" + (warn.length ? warn.map(function (w) { return "⚠ " + w; }).join("\n") : "なし"));
  }
  // Auto: when the file is opened (and every 10 min while it is open) fix old years silently and say what changed.
  var autoBusy = false;
  function autoYearFix() {
    var off = false; try { off = localStorage.getItem("sk.masterAutoFix") === "off"; } catch (e) {}
    if (off || autoBusy || dialogOpen) return;
    autoBusy = true;
    PowerPoint.run(async function (ctx) {
      var D = await collectTexts(ctx); var done = await fixYears(ctx, D);
      if (done.length) await note("古い年を自動で直しました", done.slice(0, 20).join("\n") + (done.length > 20 ? "\n…ほか " + (done.length - 20) + " 件" : "") +
        "\n\n（止めるときはコマンドパレットで「マスターの自動修正」）");
    }).catch(function () {}).then(function () { autoBusy = false; });
  }
  async function masterAutoToggle() {
    var on = true; try { on = localStorage.getItem("sk.masterAutoFix") !== "off"; } catch (e) {}
    var v = await form("マスターの自動修正", [{ name: "on", label: "開いたときに古い年（© 2025 など）を自動で直す", type: "select", value: on ? "on" : "off", options: [{ value: "on", label: "直す" }, { value: "off", label: "直さない" }] }]);
    if (!v) return;
    try { localStorage.setItem("sk.masterAutoFix", v.on); } catch (e) {}
    if (v.on === "on") autoYearFix();
  }

  // ---------- wire up ----------
  var CMDS = {
    TableTidy: tableTidy, NumberUnits: numberUnits, CagrArrow: cagrArrow, MatrixLayout: matrixLayout,
    ConnectArrow: connectArrow, OverflowCheck: overflowCheck, TitleOutline: titleOutline, SourceUnify: sourceUnify,
    PageMarkCheck: pageMarkCheck, SelectSameType: selectSameType, SelectionInfo: selectionInfo, SystemDiagram: systemDiagram,
    MasterCheck: masterCheck, MasterAutoToggle: function () { return masterAutoToggle(); }
  };
  window.SlideKitExtras = { commands: CMDS, yearFixes: yearFixes, route: route, layout: layout, drawDiagram: drawDiagram };
  Office.onReady(function (info) {
    if (info.host !== Office.HostType.PowerPoint) return;
    Object.keys(CMDS).forEach(function (id) { Office.actions.associate("R_" + id, run(CMDS[id])); });
    setTimeout(autoYearFix, 3000); setInterval(autoYearFix, 600000);
  });
})();
