(function () {
  "use strict";
  var DICT = /*DICT*/{}/*END*/, ATTR = /*ATTR*/{}/*END*/;
  var LANGS = [["ko", "한국어"], ["en", "English"], ["zh", "中文"], ["ja", "日本語"], ["fr", "Français"]];
  var IDX = { en: 0, zh: 1, ja: 2, fr: 3 };
  var KO = /[가-힣]/, OK = { B: 1, EM: 1, SMALL: 1, CODE: 1, SPAN: 1, BR: 1, I: 1, A: 1 };
  var norm = function (s) { return s.replace(/\s+/g, " ").trim(); };

  function qual(el) {
    if (!KO.test(el.textContent) || el.querySelector(".v,svg")) return false;
    var hasA = false, all = el.querySelectorAll("*");
    for (var i = 0; i < all.length; i++) { if (!OK[all[i].tagName]) return false; if (all[i].tagName === "A") hasA = true; }
    if (hasA) { var t = ""; el.childNodes.forEach(function (n) { if (n.nodeType === 3) t += n.nodeValue; }); if (!KO.test(t)) return false; }
    return true;
  }
  function collect() {
    var out = [];
    (function walk(el) {
      var tn = el.tagName.toUpperCase();
      if (tn === "SCRIPT" || tn === "STYLE" || tn === "SVG" || tn === "SELECT") return;
      if (qual(el)) { out.push({ el: el, key: norm(el.textContent), orig: el.innerHTML }); return; }
      el.childNodes.forEach(function (n) {
        if (n.nodeType === 3 && KO.test(n.nodeValue)) out.push({ node: n, key: norm(n.nodeValue), orig: n.nodeValue });
        else if (n.nodeType === 1) walk(n);
      });
    })(document.body);
    return out;
  }

  var units = null, attrs = null, meta = null, title0 = document.title, desc0 = "";
  function init() {
    units = collect();
    attrs = [];
    ["aria-label", "placeholder"].forEach(function (an) {
      document.querySelectorAll("[" + an + "]").forEach(function (e) {
        var v = e.getAttribute(an); if (KO.test(v)) attrs.push({ el: e, an: an, orig: v });
      });
    });
    meta = document.querySelector('meta[name="description"]');
    desc0 = meta ? meta.getAttribute("content") : "";
  }
  function apply(lang) {
    if (!units) init();
    var i = IDX[lang];
    units.forEach(function (u) {
      var t = lang === "ko" ? null : DICT[u.key];
      if (u.el) {
        var v = t ? t[i] : u.orig;
        if (u.el.innerHTML !== v) u.el.innerHTML = v;
      } else {
        var m = /^(\s*)[\s\S]*?(\s*)$/.exec(u.orig);
        u.node.nodeValue = t ? m[1] + t[i] + m[2] : u.orig;
      }
    });
    attrs.forEach(function (a) { var t = lang === "ko" ? null : ATTR[a.orig]; a.el.setAttribute(a.an, t ? t[i] : a.orig); });
    var tt = lang === "ko" ? null : ATTR[title0]; document.title = tt ? tt[i] : title0;
    if (meta) { var d = lang === "ko" ? null : ATTR[desc0]; meta.setAttribute("content", d ? d[i] : desc0); }
    document.documentElement.lang = lang;
    if (lang === "ko" && window.__uiTexts) window.__uiTexts();
    var sel = document.getElementById("langsel"); if (sel) sel.value = lang;
  }
  function pick() {
    if (/[?&]editing/.test(location.search)) return "ko";
    var s = null; try { s = localStorage.getItem("whip-lang"); } catch (e) { }
    if (s && IDX[s] !== undefined || s === "ko") return s;
    var n = (navigator.language || "ko").toLowerCase().slice(0, 2);
    return n === "ko" ? "ko" : IDX[n] !== undefined ? n : "en";
  }
  function ui() {
    var css = document.createElement("style");
    css.textContent =
      "#langsel{appearance:none;-webkit-appearance:none;background:rgba(255,255,255,.04) url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='6'%3E%3Cpath d='M1 1l4 4 4-4' fill='none' stroke='%239aa0ad' stroke-width='1.5'/%3E%3C/svg%3E\") no-repeat right 10px center;" +
      "color:#c9ccd6;border:1px solid #2a2e38;border-radius:6px;padding:7px 28px 7px 12px;font:600 13px/1 inherit;font-family:inherit;cursor:pointer;margin-right:10px}" +
      "#langsel:hover,#langsel:focus{border-color:#ff4655;outline:none}#langsel option{background:#14161d;color:#ecedf4}" +
      ".langfix{position:fixed;top:14px;right:16px;z-index:50}.langfix #langsel{margin:0}" +
      "html[lang=zh] *,html[lang=ja] *{word-break:normal!important;line-break:strict}";
    document.head.appendChild(css);
    var s = document.createElement("select"); s.id = "langsel"; s.setAttribute("aria-label", "Language");
    LANGS.forEach(function (l) { var o = document.createElement("option"); o.value = l[0]; o.textContent = l[1]; s.appendChild(o); });
    s.addEventListener("change", function () { try { localStorage.setItem("whip-lang", s.value); } catch (e) { } apply(s.value); });
    var hb = document.querySelector(".hbtn");
    if (hb) hb.parentNode.insertBefore(s, hb);
    else { var w = document.createElement("div"); w.className = "langfix"; w.appendChild(s); document.body.appendChild(w); }
  }
  ui();
  var L = pick(); if (L !== "ko") apply(L); else { init(); document.getElementById("langsel").value = "ko"; }
  window.__setLang = apply; window.__missing = function () { return (units || []).filter(function (u) { return !DICT[u.key]; }).map(function (u) { return u.key; }); };
})();
