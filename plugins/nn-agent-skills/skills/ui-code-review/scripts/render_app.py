#!/usr/bin/env python3
"""
Render the ui-code-review review page as a single self-contained HTML file.

Usage:
    python render_app.py state.json -o review.html [--open]

Opened over `file://` the page fetches nothing and needs no server; replies are
local notes. Served by live_server.py, it also carries the live Claude discussion.
It is theme-aware (light / dark) and has two tabs:

- **Overview** — the whole-change story: what it does, scope, before/after
  architecture diagrams, verdict, advantages/disadvantages/risks, cross-cutting
  concerns, and the folded bookkeeping list.
- **Changes** — three panes: the change sidebar on the left, the diff in the
  center (only that change's hunks, with a whole-file toggle, split/unified,
  old-only / new-only, whitespace, full old/new file views, and a marker on every
  line carrying a finding), and the briefing, context, and findings on the right.

See references/web-presentation.md for the state.json model this consumes; it is a
superset of the review.json contract. Diagram, usage, and tradeoff specs are in
references/diagrams.md.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import webbrowser

# Severity vocabulary. The client re-declares it in JS (below); this copy documents
# the contract for any caller that validates state before rendering.
SEVERITY_ORDER = ["blocker", "high", "medium", "low", "nit", "question", "praise"]

# The thread message the page and live_server.py both use to record an accepted fix.
ACCEPT_TEXT = "Accepted the suggested fix."
# A chat message that is exactly this prefix plus a finding's suggested fix is an accept.
SUGGEST_PREFIX = "Apply the suggested fix: "

# The whole app: one placeholder for the title, one for the baked state.
# Substitution (not str.format) keeps the CSS/JS braces un-escaped.
TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
:root{
  --bg:#f6f7f9; --panel:#fff; --ink:#1f2328; --mut:#656d76; --line:#e3e6ea;
  --accent:#2563eb; --accent-soft:#e8efff; --r:10px;
  --shadow:0 1px 2px rgba(16,24,40,.06),0 1px 3px rgba(16,24,40,.08);
  --add-bg:#e6ffec; --add-gut:#cdfacd; --del-bg:#ffebe9; --del-gut:#ffc9c9;
  --hl:rgba(234,179,8,.16);
  --hunk:#f1f5ff; --mono:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
}
:root[data-theme="dark"]{
  --bg:#0d1014;--panel:#151a21;--ink:#e6e8eb;--mut:#9aa4b2;--line:#262c35;
  --accent:#6b9bff;--accent-soft:#1a2740;
  --shadow:0 1px 2px rgba(0,0,0,.4);
  --add-bg:#0f2f1c;--add-gut:#1f5133;--del-bg:#3a1a1c;--del-gut:#5a2427;--hunk:#1a2233;
}
@media (prefers-color-scheme:dark){
  :root:not([data-theme="light"]){
    --bg:#0d1014;--panel:#151a21;--ink:#e6e8eb;--mut:#9aa4b2;--line:#262c35;
    --accent:#6b9bff;--accent-soft:#1a2740;
    --shadow:0 1px 2px rgba(0,0,0,.4);
    --add-bg:#0f2f1c;--add-gut:#1f5133;--del-bg:#3a1a1c;--del-gut:#5a2427;--hunk:#1a2233;
  }
}
*{box-sizing:border-box}
html,body{height:100%}
body{margin:0;background:var(--bg);color:var(--ink);
  font:14px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Inter,sans-serif;
  -webkit-font-smoothing:antialiased}
button{font:inherit;cursor:pointer;transition:background .12s,color .12s,border-color .12s}
button:focus-visible,summary:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
::-webkit-scrollbar{width:10px;height:10px}
::-webkit-scrollbar-thumb{background:var(--line);border-radius:10px;border:2px solid transparent;
  background-clip:content-box}
::-webkit-scrollbar-thumb:hover{background:var(--mut);background-clip:content-box;
  border:2px solid transparent}
code{font-family:var(--mono);font-size:.92em;background:var(--hunk);
  padding:1px 4px;border-radius:4px}

/* ---- layout: top bar, a section nav, and one scrolling page ---- */
.app{display:grid;grid-template-columns:250px 1fr;grid-template-rows:auto 1fr;height:100vh}
.topbar{grid-column:1 / 3;display:flex;align-items:center;gap:12px;flex-wrap:wrap;
  padding:10px 18px;background:var(--panel);border-bottom:1px solid var(--line);
  box-shadow:var(--shadow);z-index:3}
.topbar h1{margin:0;font-size:15px;font-weight:650;letter-spacing:-.01em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.topbar .scope{color:var(--mut);font-size:12px;white-space:nowrap;overflow:hidden;
  text-overflow:ellipsis;flex:1;min-width:80px}
.topbar .gen{color:var(--mut);font-size:11px;white-space:nowrap}
.iconbtn{background:var(--panel);border:1px solid var(--line);color:var(--mut);
  border-radius:8px;padding:3px 10px}
.iconbtn:hover{color:var(--ink);border-color:var(--mut)}
.sidebar{grid-row:2;overflow-y:auto;background:var(--panel);
  border-right:1px solid var(--line);padding:10px}
.main{grid-row:2;overflow-y:auto;padding:0 0 80px}
.main>section{max-width:1200px;margin:0 auto;padding:26px 32px 0}
.main>section+section{border-top:1px solid var(--line);margin-top:26px}
.warn{margin:16px 32px 0;padding:10px 14px;border:1px solid #d97706;border-radius:var(--r);
  background:var(--del-bg)}
.ch-head h2{margin:0;font-size:18px;letter-spacing:-.01em}
.ch-meta{display:flex;align-items:center;gap:8px;margin:4px 0 12px;flex-wrap:wrap}
.ch-meta .fname{font-family:var(--mono);font-size:12px;color:var(--mut)}
.ch-meta .kind{font-size:11px;text-transform:uppercase;letter-spacing:.05em;
  background:var(--hunk);color:var(--mut);padding:1px 8px;border-radius:20px}
.ch-sub{font-size:12px;text-transform:uppercase;letter-spacing:.07em;color:var(--mut);
  font-weight:700;margin:18px 0 6px}
.diffbox{border:1px solid var(--line);border-radius:var(--r);overflow:hidden;
  background:var(--panel);margin:10px 0}
details.cb>summary{list-style:none;cursor:pointer;display:block}
details.cb>summary::-webkit-details-marker{display:none}
details.cb>summary h2::before{content:"▾";display:inline-block;width:1.1em;color:var(--mut);font-size:.8em}
details.cb:not([open])>summary h2::before{content:"▸"}
details.cb>summary:hover h2{color:var(--accent)}
.tag-bp{font-size:11px;text-transform:uppercase;letter-spacing:.05em;background:var(--hunk);
  color:var(--mut);padding:1px 8px;border-radius:20px;border:1px dashed var(--mut)}
.ch-counts{font-size:12px}
tr.fold-hidden{display:none}
tr.fold-head>td{padding:4px 12px;background:var(--hunk);color:var(--mut);font-size:12px;
  cursor:pointer;border-top:1px solid var(--line);border-bottom:1px solid var(--line);
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
tr.fold-head:hover>td{color:var(--ink)}
tr.fold-head .f-hide,tr.fold-head.open .f-show{display:none}
tr.fold-head.open .f-hide{display:inline}
tr.cm-row>td{padding:8px 12px 10px 24px;background:var(--bg);border-top:1px solid var(--line);
  border-bottom:1px solid var(--line);white-space:normal;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;font-size:13.5px}
tr.cm-row .finding{margin:0;max-width:900px}

/* ---- sidebar ---- */
.nav-item{display:block;width:100%;text-align:left;border:0;background:none;
  color:var(--ink);padding:8px 10px;border-radius:8px;margin-bottom:3px;line-height:1.35;
  border-left:3px solid transparent}
.nav-item:hover{background:var(--bg)}
.nav-item.sel{background:var(--accent-soft);border-left-color:var(--accent);font-weight:600}
.nav-item .n-file{display:block;font-family:var(--mono);font-size:11px;color:var(--mut);
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.nav-item .n-title{display:block;font-size:13px}
.nav-item .n-row{display:flex;align-items:center;gap:6px}
.nav-sec{font-size:10px;text-transform:uppercase;letter-spacing:.06em;color:var(--mut);
  padding:10px 9px 4px}
.mini-badges{display:inline-flex;gap:3px;margin-left:auto}

/* ---- center / diff ---- */
.seg{display:inline-flex;border:1px solid var(--line);border-radius:8px;overflow:hidden}
.seg button{border:0;background:var(--panel);color:var(--mut);padding:4px 11px;font-size:12px}
.seg button:not(.on):not(:disabled):hover{background:var(--bg);color:var(--ink)}
.seg button+button{border-left:1px solid var(--line)}
.seg button.on{background:var(--accent);color:#fff}
.seg button:disabled{opacity:.4;cursor:default}
.toggle{display:inline-flex;align-items:center;gap:5px;border:1px solid var(--line);
  border-radius:8px;padding:4px 10px;font-size:12px;color:var(--mut);background:var(--panel)}
.toggle.on{color:var(--ink);border-color:var(--accent);background:var(--accent-soft)}
.toggle input{margin:0}
.overview h2{font-size:12px;margin:26px 0 8px;text-transform:uppercase;font-weight:700;
  letter-spacing:.07em;color:var(--mut);padding-bottom:6px;border-bottom:1px solid var(--line)}
.overview .verdict{border-left:4px solid var(--accent);padding:12px 16px;
  background:var(--accent-soft);border-radius:0 var(--r) var(--r) 0;margin:8px 0;font-size:15px}
.overview ul.xcut{margin:6px 0 0;padding-left:20px} .overview ul.xcut li{margin:3px 0}
.stats{color:var(--mut);font-size:13px;margin:6px 0}
.add-t{color:#1a7f37;font-weight:600} .del-t{color:#cf222e;font-weight:600}
.routine{margin-top:18px} .routine summary{cursor:pointer;font-weight:600;color:var(--mut)}
.routine ul{margin:8px 0 0;padding-left:20px;color:var(--mut)} .routine li{margin:3px 0}

table.diff{width:100%;border-collapse:collapse;font-family:var(--mono);font-size:12.5px;
  line-height:1.5}
table.diff td{padding:1px 10px;white-space:pre-wrap;word-break:break-word;vertical-align:top}
table.diff td.gut{width:1px;min-width:4ch;text-align:right;color:var(--mut);
  user-select:none;border-right:1px solid var(--line);opacity:.7;
  white-space:nowrap;word-break:keep-all;overflow-wrap:normal}
td.code{width:auto}
tr.d-add{background:var(--add-bg)} tr.d-add .gut{background:var(--add-gut)}
tr.d-del{background:var(--del-bg)} tr.d-del .gut{background:var(--del-gut)}
tr.d-hunk .code{background:var(--hunk);color:var(--mut)}
tr.d-file td{background:var(--panel);color:var(--mut);font-weight:600;
  border-top:1px solid var(--line);padding:6px 8px}
tr.blank{background:repeating-linear-gradient(45deg,transparent,transparent 6px,var(--bg) 6px,var(--bg) 12px)}
tr.flash td{animation:flash 1.4s ease-out}
@keyframes flash{0%{background:#fff3bf}100%{background:transparent}}
.diff-empty{color:var(--mut);font-style:italic;padding:16px}
tr.has-mk .code{box-shadow:inset 3px 0 0 var(--accent);
  background-image:linear-gradient(var(--hl),var(--hl))}
tr[id] td.gut{cursor:copy}
tr[id] td.gut:hover{color:var(--accent);opacity:1}
.mk.own{background:var(--accent)}
.mk{font-family:var(--mono);font-size:10.5px;font-weight:700;color:#fff;border:0;
  border-radius:10px;padding:0 6px;margin-right:6px;vertical-align:1px}
.mk:hover{outline:1px solid var(--ink)}

/* ---- right pane: explanation + findings ---- */
.msg{margin-bottom:14px}
.msg .who{font-size:10px;text-transform:uppercase;letter-spacing:.06em;color:var(--mut);
  margin-bottom:3px}
.msg .bubble{background:var(--bg);border:1px solid var(--line);border-radius:var(--r);padding:11px 13px}
.beat{margin:5px 0} .beat b{color:var(--ink)}
.finding{border:1px solid var(--line);border-left:3px solid var(--line);padding:9px 12px;
  margin:10px 0;border-radius:var(--r);background:var(--panel);box-shadow:var(--shadow)}
.finding.flash{animation:flash 1.4s ease-out}
.finding .f-head{display:flex;align-items:center;gap:7px;flex-wrap:wrap}
.finding .f-title{font-weight:600;margin-top:2px}
.finding .f-body{margin-top:2px}
.src{font-size:11px;color:var(--mut);font-family:var(--mono)}
.sugg{border-top:1px dashed var(--line);margin-top:6px;padding-top:5px;font-size:13px}
.sugg b{color:var(--accent)}
.ctx{margin:10px 0;border:1px solid var(--line);border-radius:var(--r);background:var(--bg)}
.ctx>summary{cursor:pointer;padding:6px 9px;font-size:12px;font-weight:600}
.ctx .ctx-path{font-family:var(--mono);font-size:11px;color:var(--mut);font-weight:400}
.ctx pre{margin:0;padding:8px 9px;border-top:1px solid var(--line);overflow-x:auto;
  font-family:var(--mono);font-size:12px;line-height:1.45}
.no-findings{color:var(--mut);font-style:italic}
.thread{margin-top:8px}
.tmsg{margin:6px 0;padding:6px 10px;border-radius:8px;background:var(--bg);
  border:1px solid var(--line);font-size:13px}
.tmsg.claude{background:var(--accent-soft);border-color:transparent}
.tmsg .who{display:block;font-size:10px;text-transform:uppercase;letter-spacing:.06em;
  color:var(--mut);margin-bottom:1px}
.finding{position:relative}
.finding .x{position:absolute;top:6px;right:8px;border:0;background:none;color:var(--mut);
  font-size:15px;line-height:1;padding:2px 6px;border-radius:6px}
.finding .x:hover{background:var(--hunk);color:var(--ink)}
.finding.closed{display:none}
tr.cm-row:not(:has(.finding:not(.closed))){display:none}
.mk.draft{box-shadow:0 0 0 2px var(--accent)}
.accept{margin-top:6px;border:1px solid var(--accent);background:var(--accent-soft);
  color:var(--accent);border-radius:8px;padding:3px 12px;font-weight:600}
.accept:hover:not(:disabled){background:var(--accent);color:#fff}
.accept:disabled{opacity:.6;cursor:default}
.prop{margin-top:6px;padding:8px 10px;border:1px solid var(--accent);border-radius:8px;background:var(--panel)}
.prop.done{border-color:var(--line);color:var(--mut);font-size:12px}
button.confirm,button.cancel{margin-top:6px;border-radius:8px;padding:3px 14px;font-weight:600;border:1px solid var(--accent)}
button.confirm{background:var(--accent);color:#fff}
button.cancel{background:var(--panel);color:var(--accent)}
.tmsg.err{color:#cf222e;border-color:#cf222e;background:none}
.tmsg.think{color:var(--mut);font-style:italic;background:none;border-style:dashed}
input.ask{display:block;width:100%;margin-top:6px;font:inherit;font-size:13px;
  border:1px solid var(--line);border-radius:8px;padding:6px 10px;background:var(--bg);color:var(--ink)}
input.ask:focus{outline:2px solid var(--accent);border-color:transparent}
#live{font-size:12px;color:var(--mut);white-space:nowrap}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px;background:var(--mut)}
.dot.on{background:#1a7f37} .dot.busy{background:#d97706;animation:pulse 1s infinite}
@keyframes pulse{50%{opacity:.35}}
.finding.own{border-left-color:var(--accent)}
.own-hint{color:var(--mut);font-size:12px;margin:2px 0 8px}
.badge{font-size:11px;font-weight:700;padding:1px 9px;border-radius:20px;color:#fff;
  letter-spacing:.02em}
.badge.mini{padding:0 6px}
.sev-blocker{background:#8b0000} .sev-high{background:#cf222e}
.sev-medium{background:#d97706} .sev-low{background:#6b7280}
.sev-nit{background:#8b8b8b} .sev-question{background:#2563eb} .sev-praise{background:#1a7f37}
.jump{font-family:var(--mono);font-size:11px;border:1px solid var(--line);
  background:var(--panel);color:var(--mut);border-radius:5px;padding:0 6px}
.jump:hover{color:var(--ink)}

/* ---- tradeoffs: advantages / disadvantages / risks ---- */
.tro{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:6px 0}
@media (max-width:820px){.tro{grid-template-columns:1fr}}
.tro section{border:1px solid var(--line);border-radius:var(--r);background:var(--bg);
  padding:10px 13px}
.tro h3{margin:0 0 4px;font-size:11px;text-transform:uppercase;letter-spacing:.06em}
.tro h3.adv{color:#1a7f37} .tro h3.dis{color:#d97706} .tro h3.rsk{color:#cf222e}
.tro ul{margin:0;padding-left:17px} .tro li{margin:3px 0}
.notes .tro{grid-template-columns:1fr;gap:6px}

/* ---- diagrams: before/after box-and-arrow panels ---- */
.dg{margin:10px 0}
.dg-title{font-weight:600;font-size:13px}
.dg-cap{color:var(--mut);font-size:12px;margin:2px 0 6px}
.dg-pair{display:grid;grid-template-columns:1fr;gap:10px}
.dg-pair.two{grid-template-columns:1fr 1fr}
@media (max-width:900px){.dg-pair.two{grid-template-columns:1fr}}
.dg-panel{border:1px solid var(--line);border-radius:var(--r);background:var(--bg);
  padding:8px 11px 10px}
.dg-panel h4{margin:0 0 4px;font-size:11px;text-transform:uppercase;letter-spacing:.06em;
  color:var(--mut)}
svg.dg-svg{width:100%;height:auto;display:block;overflow:visible}
.dg-svg .nd rect{fill:var(--panel);stroke:var(--line);stroke-width:1.2}
.dg-svg .nd text{fill:var(--ink);font:600 12px -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
.dg-svg .nd text.sub{fill:var(--mut);font-weight:400;font-size:10.5px}
.dg-svg .nd.added rect{stroke:#1a7f37;fill:var(--add-bg)}
.dg-svg .nd.removed rect{stroke:#cf222e;fill:var(--del-bg);stroke-dasharray:4 3}
.dg-svg .nd.changed rect{stroke:#d97706}
.dg-svg .eg path{fill:none;stroke:var(--mut);stroke-width:1.3}
.dg-svg .eg.added path{stroke:#1a7f37}
.dg-svg .eg.removed path{stroke:#cf222e;stroke-dasharray:4 3}
.dg-svg .eg.changed path{stroke:#d97706}
.dg-svg .eg text{fill:var(--mut);font-size:10.5px;paint-order:stroke;stroke:var(--bg);
  stroke-width:3.5px;stroke-linejoin:round}
.dg-svg marker path{stroke:none}
.dg-svg marker.m-def path{fill:var(--mut)}
.dg-svg marker.m-added path{fill:#1a7f37}
.dg-svg marker.m-removed path{fill:#cf222e}
.dg-svg marker.m-changed path{fill:#d97706}
.dg-note{color:var(--mut);font-size:12px;margin-top:5px}

/* ---- usage: the old way vs. the new way, side by side ---- */
.usg{margin:12px 0;border:1px solid var(--line);border-radius:var(--r);background:var(--bg)}
.usg>summary{cursor:pointer;padding:7px 10px;font-weight:600;font-size:13px}
.usg-body{padding:0 10px 10px}
.usg-pair{display:grid;grid-template-columns:1fr 1fr;gap:10px;min-width:0}
@media (max-width:900px){.usg-pair{grid-template-columns:1fr}}
.usg-col{min-width:0;border:1px solid var(--line);border-radius:8px;background:var(--panel)}
.usg-col h4{margin:0;padding:5px 9px;font-size:11px;text-transform:uppercase;
  letter-spacing:.06em;color:var(--mut);border-bottom:1px solid var(--line)}
.usg-col.old h4{color:#cf222e} .usg-col.new h4{color:#1a7f37}
.usg-col .u-path{font-family:var(--mono);font-size:10.5px;font-weight:400;color:var(--mut)}
.usg-col pre{margin:0;padding:8px 9px;overflow-x:auto;font-family:var(--mono);
  font-size:12px;line-height:1.45}
.usg-note{color:var(--mut);font-size:12px;margin:6px 0 0}
</style></head>
<body>
<div class="app" id="app">
  <div class="topbar">
    <h1 id="title">Code review</h1>
    <span class="scope" id="scope"></span>
    <div class="seg" id="seg-split">
      <button data-split="0">Unified</button><button data-split="1">Split</button>
    </div>
    <label class="toggle" id="ws-t"><input type="checkbox" id="ws">Ignore whitespace</label>
    <label class="toggle" id="whole-t"><input type="checkbox" id="whole">Whole file</label>
    <span class="gen" id="gen"></span>
    <span id="live" hidden></span>
    <span class="seg" id="chat-nav"><button id="chat-prev" title="Previous chat box (Alt+↑, or [)">↑ Chat</button><button id="chat-next" title="Next chat box (Alt+↓, or ])">↓ Chat</button></span>
    <button class="iconbtn" id="copy-btn" title="Copy your replies and comments as markdown">Copy replies</button>
    <button class="iconbtn" id="theme-btn" title="Toggle light/dark">◐</button>
  </div>
  <nav class="sidebar" id="sidebar"></nav>
  <main class="main" id="main"></main>
</div>

<script>
const STATE = __STATE__;
// diff view options. mode: the diff or a whole old/new file; whole: this change's
// hunks vs. every hunk in the file.
const view = { split:false, ignoreWs:false, whole:false };

const SEV = {
  blocker:{label:"Blocker",cls:"sev-blocker",order:0},
  high:{label:"High",cls:"sev-high",order:1},
  medium:{label:"Medium",cls:"sev-medium",order:2},
  low:{label:"Low",cls:"sev-low",order:3},
  nit:{label:"Nit",cls:"sev-nit",order:4},
  question:{label:"Question",cls:"sev-question",order:5},
  praise:{label:"Praise",cls:"sev-praise",order:6},
};
const sev = n => SEV[(n||"").toLowerCase()] || {label:n||"Note",cls:"sev-low",order:3};
const SEVCOL = {"sev-blocker":"#8b0000","sev-high":"#cf222e","sev-medium":"#d97706",
  "sev-low":"#6b7280","sev-nit":"#8b8b8b","sev-question":"#2563eb","sev-praise":"#1a7f37"};

function esc(s){return (s==null?"":String(s)).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
// minimal inline markdown: escape, then `code`, **bold**, *italic*, newlines
function md(s){
  if(s==null) return "";
  let t = esc(s);
  t = t.replace(/`([^`]+)`/g,"<code>$1</code>");
  t = t.replace(/\*\*([^*]+)\*\*/g,"<strong>$1</strong>");
  t = t.replace(/(^|[^*])\*([^*]+)\*/g,"$1<em>$2</em>");
  t = t.replace(/\n/g,"<br>");
  return t;
}

/* Discussion threads: one per change, per finding, and per line the reviewer opens.
   Served by live_server.py (LIVE), a message goes to Claude and the answer comes back
   into the thread. Opened from a file, threads are notes kept in localStorage. */
const LIVE=location.protocol.startsWith("http");
const ACCEPT="__ACCEPT__", SUGGEST="__SUGGEST__";
const STORE_KEY="code-review:"+(STATE.title||"")+"|"+(STATE.scope||"");
let threads={};              // key -> [{who:"you"|"claude", text}]
let opened=new Set();        // line threads opened this session, before any message
let busy=false, listening=false, ver=null;
/* Unsent text per thread, kept in localStorage, so closing a card or re-rendering the
   page never loses it. */
const DRAFT_KEY=STORE_KEY+":drafts";
let drafts={};
try{ drafts=JSON.parse(localStorage.getItem(DRAFT_KEY)||"{}"); }catch(e){}
function setDraft(key,text){
  if(text) drafts[key]=text; else delete drafts[key];
  try{ localStorage.setItem(DRAFT_KEY,JSON.stringify(drafts)); }catch(e){}
  syncDraftMarks();
}
function reopenCard(k){
  const m=k.match(/^(.+):(F|L)(\d+)$/); if(!m) return;
  const id=m[2]==="F"?`${m[1]}-F${m[3]}`:`${m[1]}-O${m[3]}`;
  if(closedCards.delete(id)){ const el=document.getElementById(id); if(el) el.classList.remove("closed"); }
}
const seenLen={};
function syncDraftMarks(){
  document.querySelectorAll(".mk[data-key]").forEach(m=>m.classList.toggle("draft",!!drafts[m.dataset.key]));
}
const closedCards=new Set();   // ids of finding and line-discussion cards the reader closed
if(!LIVE){ try{ threads=JSON.parse(localStorage.getItem(STORE_KEY)||"{}"); }catch(e){} }
function updateCount(){
  const n=Object.values(threads).reduce((k,m)=>k+m.filter(x=>x.who==="you").length,0);
  const b=document.getElementById("copy-btn"); if(b) b.textContent=n?`Copy replies (${n})`:"Copy replies";
}
const sendErr=new Set();   // threads whose last send failed
function send(key,ctx,text){
  text=text.trim(); if(!text) return Promise.resolve();
  const msg={who:"you",text};
  (threads[key]=threads[key]||[]).push(msg);
  sendErr.delete(key);
  updateCount();
  if(!LIVE){
    try{ localStorage.setItem(STORE_KEY,JSON.stringify(threads)); }catch(e){}
    return Promise.resolve();
  }
  busy=true; renderStatus();
  return fetch("/say",{method:"POST",headers:{"Content-Type":"application/json"},
    body:JSON.stringify({key,ctx,text})})
    .then(r=>{ if(!r.ok) throw new Error(r.status); })
    .catch(()=>{
      // fetch resolves on a 4xx, so an unchecked refusal would look sent: take the message
      // back out of the thread and put its text back in the box
      threads[key]=threads[key].filter(m=>m!==msg);
      sendErr.add(key); busy=false; renderStatus(); updateCount();
      setDraft(key,text);
      document.querySelectorAll("input.ask").forEach(i=>{ if(i.dataset.key===key&&!i.value) i.value=text; });
      renderThreads();
    });
}
function accepted(key){ return (threads[key]||[]).some(m=>m.who==="you"&&m.text===ACCEPT); }
function acceptFix(key, btn){
  btn.disabled=true; btn.textContent="Fix requested";
  (threads[key]=threads[key]||[]).push({who:"you",text:ACCEPT});
  busy=true; renderStatus(); renderThreads();
  fetch("/accept",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({key})})
    .then(r=>{ if(!r.ok) throw new Error(r.status); })
    .catch(()=>{ btn.disabled=false; btn.textContent="Apply suggested fix";
      threads[key]=threads[key].filter(m=>m.text!==ACCEPT); busy=false; renderStatus(); renderThreads(); });
}
function lineKeys(cid){
  const pre=cid+":L", out=new Set();
  const line=k=>{ const n=k.slice(pre.length); return k.startsWith(pre)&&/^\d+$/.test(n)?+n:null; };
  Object.keys(threads).forEach(k=>{ const n=line(k); if(n!==null&&threads[k].length) out.add(n); });
  opened.forEach(k=>{ const n=line(k); if(n!==null) out.add(n); });
  return [...out].sort((a,b)=>a-b);
}
function threadMsgs(key){
  const m=threads[key]||[];
  let h=m.map(x=>`<div class="tmsg ${x.who}"><span class="who">${x.who==="claude"?"Claude":"You"}</span>${md(x.text)}`+
    proposalHtml(key,x.proposal)+`</div>`).join("");
  if(sendErr.has(key)) h+=`<div class="tmsg err">Not sent: the server refused the message. Your text is back in the box.</div>`;
  if(LIVE&&busy&&m.length&&m[m.length-1].who==="you") h+=`<div class="tmsg think">Claude is thinking…</div>`;
  return h;
}
/* Claude proposes an action (an edit, a GitHub comment, an approval) with a summary of what
   it will do; nothing happens until the reviewer confirms. */
function proposalHtml(key,p){
  if(!p) return "";
  if(p.status==="pending") return `<div class="prop"><b>Proposed: ${esc(p.action)}</b><div>`+
    `<button class="confirm" data-key="${esc(key)}" data-pid="${esc(p.id)}">Confirm</button> `+
    `<button class="cancel" data-key="${esc(key)}" data-pid="${esc(p.id)}">Cancel</button></div></div>`;
  return `<div class="prop done">${p.status==="confirmed"?"✓ Confirmed":"✗ Cancelled"}: ${esc(p.action)}</div>`;
}
function decide(btn,verb){
  const key=btn.dataset.key, pid=btn.dataset.pid;
  const p=(threads[key]||[]).map(m=>m.proposal).find(q=>q&&q.id===pid); if(!p) return;
  p.status=verb==="confirm"?"confirmed":"cancelled"; if(verb==="confirm") busy=true;
  renderStatus(); renderThreads();
  fetch("/"+verb,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({key,id:pid})})
    .then(r=>{ if(!r.ok) throw new Error(r.status); })
    .catch(()=>{ p.status="pending"; busy=false; renderStatus(); renderThreads(); });
}
document.addEventListener("click",ev=>{
  const b=ev.target.closest&&ev.target.closest("button.confirm,button.cancel");
  if(b) decide(b,b.classList.contains("confirm")?"confirm":"cancel");
});
function renderThreads(){
  document.querySelectorAll(".thr").forEach(e=>{ e.innerHTML=threadMsgs(e.dataset.key); });
}
function renderThread(key,ctx,placeholder,id,suggest){
  return `<div class="thread"${id?` id="${id}"`:""}><div class="thr" data-key="${esc(key)}">${threadMsgs(key)}</div>`+
    `<input class="ask" data-key="${esc(key)}" data-ctx="${esc(ctx)}" `+
    (suggest?`data-suggest="${esc(suggest)}" placeholder="${esc("⇥ "+suggest)}" `:`placeholder="${esc(placeholder)}" `)+
    `value="${esc(drafts[key]||"")}"></div>`;
}
function wireAccept(root){
  root.querySelectorAll("button.accept").forEach(b=>{
    b.onclick=()=>acceptFix(b.dataset.key,b);
  });
}
function wireAsks(root){
  root.querySelectorAll("input.ask").forEach(i=>{
    i.oninput=()=>setDraft(i.dataset.key,i.value);
    i.onkeydown=ev=>{
      if(ev.key==="Escape"){ i.blur(); return; }
      if(ev.key==="Tab"&&!ev.shiftKey&&!i.value&&i.dataset.suggest){
        ev.preventDefault(); i.value=i.dataset.suggest; setDraft(i.dataset.key,i.value); return;
      }
      if(ev.key!=="Enter"||ev.isComposing) return;
      const t=i.value; i.value=""; setDraft(i.dataset.key,"");
      send(i.dataset.key,i.dataset.ctx,t); renderThreads();
    };
  });
}
function renderStatus(){
  const el=document.getElementById("live"); if(!el) return;
  el.hidden=!LIVE; if(!LIVE) return;
  const t=busy?"Claude is thinking…":listening?"Claude is listening":"Claude is not listening";
  el.innerHTML=`<span class="dot ${busy?"busy":listening?"on":"off"}"></span>${t}`;
}
async function refresh(){
  try{
    const s=await (await fetch("/state")).json();
    busy=s.busy; listening=s.listening; renderStatus();
    if(s.version!==ver){
      const first=ver===null; ver=s.version;
      const before=JSON.stringify(Object.keys(threads).sort());
      threads=await (await fetch("/threads")).json();
      Object.keys(threads).forEach(k=>{
        const n=threads[k].length;
        if(n>(seenLen[k]||0)&&threads[k][n-1].who==="claude") reopenCard(k);
        seenLen[k]=n;
      });
      updateCount();
      if(first||JSON.stringify(Object.keys(threads).sort())!==before){
        if(!document.activeElement||document.activeElement.tagName!=="INPUT") renderMain();
      }
    }
    renderThreads();
  }catch(e){ listening=false; renderStatus(); }
}
function repliesMarkdown(){
  const out=[];
  (STATE.changes||[]).forEach(ch=>{
    const finds=sortedComments(ch), lines=[];
    Object.keys(threads).filter(k=>k===ch.id||k.startsWith(ch.id+":")&&threads[k].length).sort().forEach(k=>{
      const m=threads[k]; if(!m.length) return;
      const tag=k.slice(ch.id.length+1);
      const f=tag[0]==="F"?finds[+tag.slice(1)]:null;
      const label=tag===""?"This change":tag[0]==="L"?`Line ${tag.slice(1)}`:
        `[${sev(f&&f.severity).label}] ${(f&&(f.title||f.body)||"").slice(0,80)}`;
      lines.push(`- ${label}\n`+m.map(x=>`  **${x.who==="claude"?"Claude":"Me"}:** ${x.text.replace(/\n/g,"\n  ")}`).join("\n"));
    });
    if(lines.length) out.push(`## ${ch.title||ch.id} (${ch.id})\n${lines.join("\n")}`);
  });
  return out.join("\n\n");
}
function copyText(t){
  if(navigator.clipboard&&navigator.clipboard.writeText) return navigator.clipboard.writeText(t);
  const a=document.createElement("textarea"); a.value=t; document.body.appendChild(a);
  a.select(); document.execCommand("copy"); a.remove(); return Promise.resolve();
}

/* findings in render order; the index is the finding's anchor id, shared by the
   marker in the diff and the finding in the right pane. */
function sortedComments(ch){
  return (ch.comments||[]).map((c,i)=>Object.assign({_src:i},c))
    .sort((a,b)=>sev(a.severity).order-sev(b.severity).order || a._src-b._src);
}
function commentsByLine(ch){
  const m={};
  sortedComments(ch).forEach((c,fid)=>{
    if(c.line==null) return;
    (m[c.line]=m[c.line]||[]).push(Object.assign({_fid:fid,_key:`${ch.id}:F${fid}`},c));
    // a finding on a segment highlights every line of it; only the first carries the marker
    for(let l=c.line+1;l<=(c.end_line||0)&&l<c.line+500;l++) (m[l]=m[l]||[]).push({_cont:true});
  });
  lineKeys(ch.id).forEach(n=>(m[n]=m[n]||[]).push({_own:n,_key:`${ch.id}:L${n}`}));
  return m;
}

/* ---------- unified-diff parsing ----------
 Returns [{file, hunks:[{lines:[{type,old,new,text}]}]}]. type: ctx|add|del. */
function parseDiff(text){
  const files = [];
  let file=null, hunk=null, oldLn=0, newLn=0;
  const lines=(text||"").split("\n");
  if(lines.length && lines[lines.length-1]==="") lines.pop();  // drop the tail from a trailing newline
  lines.forEach(raw=>{
    if(raw.startsWith("diff ")){ file={name:null,hunks:[]}; files.push(file); hunk=null; return; }
    let m;
    if((m=raw.match(/^\+\+\+ (?:b\/)?(.*)$/))){ if(file) file.name=m[1]==="/dev/null"?(file.name):m[1]; return; }
    if((m=raw.match(/^--- (?:a\/)?(.*)$/))){ if(file&&!file.name&&m[1]!=="/dev/null") file.name=m[1]; return; }
    if(raw.startsWith("index ")||raw.startsWith("new file")||raw.startsWith("deleted file")
       ||raw.startsWith("old mode")||raw.startsWith("new mode")||raw.startsWith("similarity")
       ||raw.startsWith("rename ")||raw.startsWith("copy ")) return;
    if((m=raw.match(/^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@/))){
      if(!file){ file={name:null,hunks:[]}; files.push(file); }
      oldLn=+m[1]; newLn=+m[2]; hunk={header:raw,lines:[]}; file.hunks.push(hunk); return;
    }
    if(!hunk){ return; }  // preamble outside a hunk
    if(raw.startsWith("\\ ")) return;  // "\ No newline at end of file" — not a content line
    if(raw.startsWith("+")){ hunk.lines.push({type:"add",old:null,new:newLn++,text:raw.slice(1)}); }
    else if(raw.startsWith("-")){ hunk.lines.push({type:"del",old:oldLn++,new:null,text:raw.slice(1)}); }
    else { const t = raw.startsWith(" ")?raw.slice(1):raw;
           hunk.lines.push({type:"ctx",old:oldLn++,new:newLn++,text:t}); }
  });
  return files;
}

// the finding markers that sit on a new-file line
function markers(byLine, ln){
  const list = ln==null ? null : byLine[ln];
  if(!list) return "";
  return list.map(c=>{
    if(c._cont) return "";
    if(c._own!=null) return `<button class="mk own${drafts[c._key]?" draft":""}" data-own="${c._own}" data-key="${esc(c._key)}" title="Your discussion of this line">✎</button>`;
    const s=sev(c.severity);
    return `<button class="mk ${s.cls}${drafts[c._key]?" draft":""}" data-fid="${c._fid}" data-key="${esc(c._key)}" `+
           `title="${esc(s.label)}: ${esc(c.title||c.body||"")}">${s.label[0]}</button>`;
  }).join("");
}

function hasMk(byLine, ln){ return ln!=null && byLine[ln] ? " has-mk" : ""; }

/* Findings and line discussions sit in the diff, in a row under the last line they
   cover. `placed` records what the diff showed, so the rest can be listed apart. */
let placed={f:new Set(),o:new Set()};
function inlineCards(ch){
  const after={};
  sortedComments(ch).forEach((c,fid)=>{
    if(c.line==null) return;
    (after[Math.max(c.line,c.end_line||0)]=after[Math.max(c.line,c.end_line||0)]||[]).push({fid});
  });
  lineKeys(ch.id).forEach(n=>(after[n]=after[n]||[]).push({own:n}));
  return after;
}
function cardsRow(ch, after, ln, cols){
  const list=ln==null?null:after[ln];
  if(!list) return "";
  const html=list.map(x=>{
    if(x.own!=null){ placed.o.add(x.own); return renderOwn(ch,x.own); }
    placed.f.add(x.fid); return renderFinding(ch.id,sortedComments(ch)[x.fid],x.fid);
  }).join("");
  return `<tr class="cm-row"><td colspan="${cols}">${html}</td></tr>`;
}

/* Boilerplate folds. A run of lines that carries no judgment collapses to one row
   that says what is hidden and unfolds on a click. The lines stay on the page, and
   a run with a finding or a discussion on it never folds. */
const IMPORT_RE=/^\s*(import\s|from\s+\S+\s+import\s|#include\b|using\s|require[\s(]|use\s+[\w:]|export\s+\*\s+from|(const|let|var)\s+\w+\s*=\s*require\()/;
const GENERATED_RE=/(^|\/)(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|Cargo\.lock|poetry\.lock|uv\.lock|Manifest\.toml|go\.sum|Gemfile\.lock|composer\.lock)$|\.min\.(js|css)$|\.snap$|\.pb\.go$|_pb2\.py$|(^|\/)(generated|__generated__|vendor)\//;
const unfolded=new Set();
function segments(ch, fname, lines, after){
  const n=lines.length, reason=new Array(n).fill(null);
  if(GENERATED_RE.test(fname||"")) reason.fill("generated or lock file");
  else {
    const imp=l=>IMPORT_RE.test(l.text)||(l.type==="ctx"&&l.text.trim()==="");
    for(let i=0;i<n;){
      if(lines[i].type==="ctx"||!IMPORT_RE.test(lines[i].text)){ i++; continue; }
      let j=i, changed=0, last=i;
      while(j<n&&imp(lines[j])){ if(lines[j].type!=="ctx"){ changed++; last=j; } j++; }
      if(changed>=3) for(let k=i;k<=last;k++) reason[k]="import lines";
      i=j;
    }
  }
  (ch.collapse||[]).forEach(c=>{
    const hi=c.end_line||c.line;
    lines.forEach((l,k)=>{ if(l.new!=null&&l.new>=c.line&&l.new<=hi&&!reason[k]) reason[k]=c.reason||"boilerplate"; });
  });
  // deleted lines directly above a folded line fold with it
  for(let k=n-2;k>=0;k--) if(lines[k].type==="del"&&reason[k+1]&&!reason[k]) reason[k]=reason[k+1];
  const out=[];
  lines.forEach((l,k)=>{
    const last=out[out.length-1];
    if(last&&last.reason===reason[k]) last.lines.push(l); else out.push({reason:reason[k],lines:[l]});
  });
  out.forEach(sg=>{
    const talked=sg.lines.some(l=>l.new!=null&&after[l.new]);
    if(talked||sg.lines.every(l=>l.type==="ctx")) sg.reason=null;
  });
  return out;
}
/* A change is boilerplate when the author says so (`boilerplate`, true or a reason)
   or when every changed line of it would fold. It starts collapsed. */
function boilerplateReason(ch){
  if(ch.boilerplate) return ch.boilerplate===true?"boilerplate":String(ch.boilerplate);
  if(!ch.diff) return "";
  let reason="", any=false;
  for(const f of parseDiff(ch.diff)) for(const h of f.hunks) for(const sg of segments(ch,f.name,h.lines,{})){
    if(!sg.lines.some(l=>l.type!=="ctx")) continue;
    if(!sg.reason) return "";
    any=true; reason=reason||sg.reason;
  }
  return any?reason:"";
}
function diffCounts(ch){
  let ad=0, dl=0;
  parseDiff(ch.diff||"").forEach(f=>f.hunks.forEach(h=>h.lines.forEach(l=>{
    if(l.type==="add") ad++; else if(l.type==="del") dl++; })));
  return {ad,dl};
}
const chOpen=new Map();   // change id -> the reader's choice, when it differs from the default
function foldKey(ch, fname, sg){
  const l=sg.lines[0];
  return `${ch.id}|${fname||""}|${l.old??""}/${l.new??""}`;
}
function foldHead(fk, sg, cols){
  const ad=sg.lines.filter(l=>l.type==="add").length, dl=sg.lines.filter(l=>l.type==="del").length;
  const open=unfolded.has(fk);
  return `<tr class="fold-head${open?" open":""}" data-foldhead="${esc(fk)}"><td colspan="${cols}">`+
    `${ad+dl} changed lines folded · ${esc(sg.reason)} · +${ad} −${dl} `+
    `<span class="f-show">▸ show</span><span class="f-hide">▾ hide</span></td></tr>`;
}
const foldAttr=fk=>fk?` data-fold="${esc(fk)}"`:"";
const foldCls=fk=>fk?" fold-row"+(unfolded.has(fk)?"":" fold-hidden"):"";

function diffTableUnified(ch, files, byLine, after){
  const cid=ch.id;
  let rows="";
  files.forEach(f=>{
    if(f.name && files.length>1) rows+=`<tr class="d-file"><td colspan="3">${esc(f.name)}</td></tr>`;
    f.hunks.forEach(h=>{
      rows+=`<tr class="d-hunk"><td class="gut"></td><td class="gut"></td><td class="code">${esc(h.header)}</td></tr>`;
      segments(ch,f.name,h.lines,after).forEach(sg=>{
        const fk=sg.reason?foldKey(ch,f.name,sg):null;
        if(fk) rows+=foldHead(fk,sg,3);
        sg.lines.forEach(l=>{
          const cls = l.type==="add"?"d-add":l.type==="del"?"d-del":"d-ctx";
          const sign = l.type==="add"?"+":l.type==="del"?"-":" ";
          const mk = markers(byLine, l.new);
          const idAttr = l.new!=null ? ` id="${cid}-L${l.new}"` : "";
          rows+=`<tr class="${cls}${hasMk(byLine,l.new)}${foldCls(fk)}"${idAttr}${foldAttr(fk)}><td class="gut">${l.old??""}</td>`+
                `<td class="gut">${l.new??""}</td><td class="code">${mk}${esc(sign+l.text)}</td></tr>`;
          rows+=cardsRow(ch,after,l.new,3);
        });
      });
    });
  });
  return `<table class="diff">${rows}</table>`;
}

// pair consecutive del/add runs for side-by-side rendering
function diffTableSplit(ch, files, byLine, after){
  const cid=ch.id;
  let rows="", fk=null;
  const emit=(L,R)=>{
    const lc=L?(L.type==="del"?"d-del":"d-ctx"):"blank";
    const rc=R?(R.type==="add"?"d-add":"d-ctx"):"blank";
    const rid=R&&R.new!=null?` id="${cid}-L${R.new}"`:"";
    const mk=R?markers(byLine,R.new):"";
    rows+=`<tr class="${hasMk(byLine,R?R.new:null).trim()}${foldCls(fk)}"${rid}${foldAttr(fk)}>`+
      `<td class="gut ${lc}">${L?(L.old??""):""}</td><td class="code ${lc}">${L?esc(L.text):""}</td>`+
      `<td class="gut ${rc}">${R?(R.new??""):""}</td><td class="code ${rc}">${mk}${R?esc(R.text):""}</td></tr>`;
    rows+=cardsRow(ch,after,R?R.new:null,4);
  };
  files.forEach(f=>{
    if(f.name && files.length>1) rows+=`<tr class="d-file"><td colspan="4">${esc(f.name)}</td></tr>`;
    f.hunks.forEach(h=>{
      rows+=`<tr class="d-hunk"><td class="gut"></td><td class="code">${esc(h.header)}</td><td class="gut"></td><td class="code"></td></tr>`;
      segments(ch,f.name,h.lines,after).forEach(sg=>{
        fk=sg.reason?foldKey(ch,f.name,sg):null;
        if(fk) rows+=foldHead(fk,sg,4);
        let dels=[],adds=[];
        const flush=()=>{ const n=Math.max(dels.length,adds.length);
          for(let i=0;i<n;i++) emit(dels[i]||null,adds[i]||null); dels=[];adds=[]; };
        sg.lines.forEach(l=>{
          if(l.type==="del") dels.push(l);
          else if(l.type==="add") adds.push(l);
          else { flush(); emit(l,l); }
        });
        flush();
      });
      fk=null;
    });
  });
  return `<table class="diff diff-split">${rows}</table>`;
}

// A whole-file diff equal to the change's own diff shows nothing more.
function hasWhole(ch){ return !!ch.diff_all && ch.diff_all!==ch.diff; }
function diffSource(ch){
  const whole=view.whole && hasWhole(ch);
  if(whole) return (view.ignoreWs && ch.diff_all_nows) ? ch.diff_all_nows : ch.diff_all;
  return (view.ignoreWs && ch.diff_nows) ? ch.diff_nows : ch.diff;
}

function renderDiff(ch){
  const src = diffSource(ch);
  if(!src) return `<div class="diff-empty">No diff for this change.</div>`;
  const files = parseDiff(src), byLine = commentsByLine(ch), after = inlineCards(ch);
  return `<div class="diffbox">`+(view.split ? diffTableSplit(ch, files, byLine, after)
                                              : diffTableUnified(ch, files, byLine, after))+`</div>`;
}

/* ---------- diagrams ----------
 A diagram is {title, caption, note, before?, after?}; each side is a panel
 {label, nodes, edges}. Nodes carry an explicit `layer` and lay out strictly
 left-to-right, one column per layer; edges run forward only (layer -> higher
 layer). See references/diagrams.md. */
const DG = {NW_MIN:120, NW_MAX:230, GAPX:66, GAPY:18, PAD:10, LH:16, SLH:13};

// greedy wrap to `n` characters, at most `max` lines (last line gets an ellipsis).
// A word longer than the line budget is hard-broken so it cannot overflow its box.
function dgWrap(text, n, max){
  const words=[];
  String(text==null?"":text).split(/\s+/).filter(Boolean).forEach(w=>{
    while(w.length>n){ words.push(w.slice(0,n)); w=w.slice(n); }
    words.push(w);
  });
  const out=[]; let cur="";
  words.forEach(w=>{
    if(!cur) cur=w;
    else if((cur+" "+w).length<=n) cur+=" "+w;
    else { out.push(cur); cur=w; }
  });
  if(cur) out.push(cur);
  if(out.length>max){ const keep=out.slice(0,max); keep[max-1]=keep[max-1]+"…"; return keep; }
  return out.length?out:[""];
}

function dgLayout(panel){
  const nodes=(panel.nodes||[]).map(n=>Object.assign({},n));
  nodes.forEach(n=>{
    n._lines=dgWrap(n.label||n.id, 26, 3);
    n._sub=n.sub?dgWrap(n.sub, 30, 2):[];
    const wide=Math.max(8, ...n._lines.map(t=>t.length), ...n._sub.map(t=>t.length*0.88));
    n.w=Math.max(DG.NW_MIN, Math.min(DG.NW_MAX, Math.round(wide*7.1)+26));
    n.h=18+n._lines.length*DG.LH+(n._sub.length?n._sub.length*DG.SLH+3:0);
  });
  const cols={};
  nodes.forEach(n=>{ const L=Number.isFinite(+n.layer)?+n.layer:0; (cols[L]=cols[L]||[]).push(n); });
  const keys=Object.keys(cols).map(Number).sort((a,b)=>a-b);
  const colH=keys.map(k=>cols[k].reduce((t,n)=>t+n.h,0)+DG.GAPY*(cols[k].length-1));
  const H=Math.max(0,...colH);
  let x=DG.PAD;
  keys.forEach((k,i)=>{
    const cw=Math.max(...cols[k].map(n=>n.w));
    let y=DG.PAD+(H-colH[i])/2;
    cols[k].forEach(n=>{ n.x=x+(cw-n.w)/2; n.y=y; y+=n.h+DG.GAPY; });
    x+=cw+DG.GAPX;
  });
  return {nodes, w:Math.max(x-DG.GAPX+DG.PAD, 2*DG.PAD), h:H+2*DG.PAD};
}

function dgNodeSvg(n){
  const cx=n.x+n.w/2;
  const bodyH=n._lines.length*DG.LH+(n._sub.length?n._sub.length*DG.SLH+3:0);
  let ty=n.y+(n.h-bodyH)/2+12;
  let t="";
  n._lines.forEach(line=>{ t+=`<text x="${cx.toFixed(1)}" y="${ty.toFixed(1)}" text-anchor="middle">${esc(line)}</text>`; ty+=DG.LH; });
  if(n._sub.length){ ty+=1;
    n._sub.forEach(line=>{ t+=`<text class="sub" x="${cx.toFixed(1)}" y="${ty.toFixed(1)}" text-anchor="middle">${esc(line)}</text>`; ty+=DG.SLH; }); }
  const cls=["nd", (n.state||"same")].join(" ");
  return `<g class="${esc(cls)}"><rect x="${n.x.toFixed(1)}" y="${n.y.toFixed(1)}" `+
    `width="${n.w}" height="${n.h}" rx="8"></rect>${t}</g>`;
}

function dgEdgeSvg(e, byId, uid){
  const a=byId[e.from], b=byId[e.to];
  if(!a||!b) return "";
  const x1=a.x+a.w, y1=a.y+a.h/2, x2=b.x, y2=b.y+b.h/2;
  const dx=Math.max(28,(x2-x1)/2);
  const d=`M${x1.toFixed(1)},${y1.toFixed(1)} C${(x1+dx).toFixed(1)},${y1.toFixed(1)} `+
          `${(x2-dx).toFixed(1)},${y2.toFixed(1)} ${x2.toFixed(1)},${y2.toFixed(1)}`;
  const st=({added:"added",removed:"removed",changed:"changed"})[e.state]||"def";
  const lab=e.label
    ? `<text x="${((x1+x2)/2).toFixed(1)}" y="${((y1+y2)/2-5).toFixed(1)}" text-anchor="middle">${esc(e.label)}</text>`
    : "";
  return `<g class="eg ${esc(e.state||"")}"><path d="${d}" marker-end="url(#${uid}-${st})"></path>${lab}</g>`;
}

function dgPanelSvg(panel, uid){
  const L=dgLayout(panel);
  if(!L.nodes.length) return `<div class="dg-note">No nodes in this panel.</div>`;
  const byId={}; L.nodes.forEach(n=>byId[n.id]=n);
  const marks=["def","added","removed","changed"].map(k=>
    `<marker class="m-${k}" id="${uid}-${k}" viewBox="0 0 8 8" refX="7" refY="4" `+
    `markerWidth="7" markerHeight="7" orient="auto-start-reverse">`+
    `<path d="M0,0.5 L8,4 L0,7.5 z"></path></marker>`).join("");
  const edges=(panel.edges||[]).map(e=>dgEdgeSvg(e,byId,uid)).join("");
  return `<svg class="dg-svg" viewBox="0 0 ${Math.ceil(L.w)} ${Math.ceil(L.h)}" `+
    `role="img" preserveAspectRatio="xMidYMin meet"><defs>${marks}</defs>`+
    `${edges}${L.nodes.map(dgNodeSvg).join("")}</svg>`;
}

function renderDiagrams(diagrams, keyPrefix){
  return (diagrams||[]).map((d,i)=>{
    const sides=[];
    if(d.before) sides.push(["before", d.before.label||"Before", d.before]);
    if(d.after)  sides.push(["after",  d.after.label||"After",  d.after]);
    if(!sides.length) return "";
    const panels=sides.map(([k,label,p])=>
      `<div class="dg-panel"><h4>${esc(label)}</h4>`+
      dgPanelSvg(p, `dg-${keyPrefix}-${i}-${k}`)+`</div>`).join("");
    return `<div class="dg">`+
      (d.title?`<div class="dg-title">${md(d.title)}</div>`:"")+
      (d.caption?`<div class="dg-cap">${md(d.caption)}</div>`:"")+
      `<div class="dg-pair ${sides.length>1?"two":""}">${panels}</div>`+
      (d.note?`<div class="dg-note">${md(d.note)}</div>`:"")+`</div>`;
  }).join("");
}

/* ---------- tradeoffs ---------- */
function renderTradeoffs(t){
  if(!t) return "";
  const col=(cls,label,items)=>(items||[]).length
    ? `<section><h3 class="${cls}">${label}</h3><ul>`+
      items.map(i=>`<li>${md(i)}</li>`).join("")+`</ul></section>` : "";
  const body=col("adv","Advantages",t.advantages)+
             col("dis","Disadvantages",t.disadvantages)+
             col("rsk","Risks",t.risks);
  return body?`<div class="tro">${body}</div>`:"";
}

/* ---------- usage: old way vs. new way ---------- */
function renderUsage(usage){
  return (usage||[]).map(u=>{
    const col=(cls,fallback,side)=>side
      ? `<div class="usg-col ${cls}"><h4>${esc(side.label||fallback)} `+
        (side.path?`<span class="u-path">${esc(side.path)}</span>`:"")+`</h4>`+
        `<pre>${esc(side.code||"")}</pre></div>` : "";
    const cols=col("old","The old way",u.before)+col("new","The new way",u.after);
    if(!cols) return "";
    return `<details class="usg" open><summary>${md(u.title||"Old way vs. new way")}</summary>`+
      `<div class="usg-body"><div class="usg-pair">${cols}</div>`+
      (u.note?`<div class="usg-note">${md(u.note)}</div>`:"")+`</div></details>`;
  }).join("");
}

/* ---------- panes ---------- */
function miniBadges(comments){
  const counts={};
  (comments||[]).forEach(c=>{const s=sev(c.severity);counts[s.cls]=(counts[s.cls]||0)+1;});
  return Object.keys(counts).sort().map(cls=>`<span class="badge ${cls} mini">${counts[cls]}</span>`).join("");
}

function sectionNav(){
  const nav=[{id:"overview",title:"Overview",sub:""}];
  (STATE.changes||[]).forEach((ch,i)=>nav.push({id:ch.id,title:`${i+1}. ${ch.title||ch.id}`,
    sub:ch.file||"",badges:miniBadges(ch.comments)}));
  if(routineDiff()) nav.push({id:"routine",title:"Bookkeeping",sub:"skipped changes, shown in full"});
  return nav;
}
function renderSidebar(){
  const sb=document.getElementById("sidebar");
  sb.innerHTML=sectionNav().map(n=>
    `<button class="nav-item" data-id="${esc(n.id)}">`+
    (n.sub?`<span class="n-file">${esc(n.sub)}</span>`:"")+
    `<span class="n-row"><span class="n-title">${md(n.title)}</span>`+
    `<span class="mini-badges">${n.badges||""}</span></span></button>`).join("");
  sb.querySelectorAll(".nav-item").forEach(b=>b.onclick=()=>
    scrollToSection(document.getElementById("sec-"+b.dataset.id)));
}
/* Jump between chat boxes in page order. Boxes inside a closed card, a collapsed change,
   or a folded run are skipped; the focused one, if it is on screen, is where the jump starts; otherwise the
   jump starts from the middle of the view. Past the last or first box it wraps. */
function chatBoxes(){
  return [...document.querySelectorAll("#main input.ask")].filter(i=>i.getClientRects().length);
}
function jumpChat(dir){
  const boxes=chatBoxes(); if(!boxes.length) return;
  const mr=document.getElementById("main").getBoundingClientRect();
  const cur=document.activeElement, at=boxes.indexOf(cur);
  const onScreen=at>=0&&cur.getBoundingClientRect().bottom>mr.top&&cur.getBoundingClientRect().top<mr.bottom;
  const mid=mr.top+mr.height/2;
  let next;
  if(onScreen) next=boxes[(at+dir+boxes.length)%boxes.length];
  else if(dir>0) next=boxes.find(b=>b.getBoundingClientRect().top>mid+1)||boxes[0];
  else next=[...boxes].reverse().find(b=>b.getBoundingClientRect().top<mid-1)||boxes[boxes.length-1];
  next.focus({preventScroll:true});
  centerInMain(next);
}
document.getElementById("chat-prev").onclick=()=>jumpChat(-1);
document.getElementById("chat-next").onclick=()=>jumpChat(1);
document.addEventListener("keydown",ev=>{
  const typing=document.activeElement&&document.activeElement.tagName==="INPUT";
  if(ev.altKey&&(ev.key==="ArrowDown"||ev.key==="ArrowUp")){ ev.preventDefault(); jumpChat(ev.key==="ArrowDown"?1:-1); }
  else if(!typing&&!ev.altKey&&!ev.ctrlKey&&!ev.metaKey&&(ev.key==="]"||ev.key==="[")){
    ev.preventDefault(); jumpChat(ev.key==="]"?1:-1);
  }
});

/* Every jump (nav, next/previous chat box, finding to line) is one animation that speeds
   up, then slows to a stop on the target. It takes longer for a longer distance, but
   sub-linearly, so the speed rises with the distance: about 0.3s for a screen, capped
   at 0.6s however far the target is. */
let scrollAnim=0;
function scrollToSection(sec){
  const main=document.getElementById("main");
  scrollMainTo(sec.offsetTop-main.offsetTop);
}
function centerInMain(el){
  const main=document.getElementById("main");
  const off=el.getBoundingClientRect().top-main.getBoundingClientRect().top;
  scrollMainTo(main.scrollTop+off-(main.clientHeight-el.offsetHeight)/2);
}
function scrollMainTo(target){
  const main=document.getElementById("main");
  const from=main.scrollTop, dist0=main.scrollHeight-main.clientHeight;
  const to=Math.max(0,Math.min(dist0,target)), dist=Math.abs(to-from);
  cancelAnimationFrame(scrollAnim);
  const calm=matchMedia("(prefers-reduced-motion: reduce)").matches;
  const dur=calm?0:Math.min(600,120+80*Math.sqrt(dist/100));
  if(!dur){ main.scrollTop=to; return; }
  const t0=performance.now();
  const step=now=>{
    const k=Math.min(1,(now-t0)/dur), e=k<.5?8*k*k*k*k:1-Math.pow(-2*k+2,4)/2;   // ease in, ease out
    main.scrollTop=from+(to-from)*e;
    if(k<1) scrollAnim=requestAnimationFrame(step);
  };
  scrollAnim=requestAnimationFrame(step);
}
function spy(){
  const main=document.getElementById("main"), y=main.scrollTop+90;
  let cur=null;
  main.querySelectorAll(":scope>section").forEach(sec=>{ if(sec.offsetTop-main.offsetTop<=y) cur=sec.id.slice(4); });
  document.querySelectorAll(".nav-item").forEach(b=>b.classList.toggle("sel",b.dataset.id===cur));
}
function routineDiff(){ return (STATE.summary||{}).routine_diff||""; }

function renderOverview(){
  const o=STATE.overview||{}, s=STATE.summary||{};
  const stats=[];
  if(STATE.mode) stats.push(`<b>${esc(STATE.mode)}</b> review`);
  if(s.files_changed!=null) stats.push(`<b>${s.files_changed}</b> files`);
  if(s.additions!=null) stats.push(`<span class="add-t">+${s.additions}</span>`);
  if(s.deletions!=null) stats.push(`<span class="del-t">-${s.deletions}</span>`);
  let routine="";
  if((s.routine||[]).length){
    routine=`<details class="routine"><summary>Skipped as bookkeeping (${s.routine.length})</summary>`+
            `<ul>${s.routine.map(r=>`<li>${md(r)}</li>`).join("")}</ul></details>`;
  }
  const xcut=(o.cross_cutting||[]).length
    ? `<h2>Cross-cutting concerns</h2><ul class="xcut">`+
      o.cross_cutting.map(c=>`<li>${md(c)}</li>`).join("")+`</ul>`
    : "";
  const dg=renderDiagrams(o.diagrams,"ov");
  const tro=renderTradeoffs(o.tradeoffs);
  return `<section class="overview" id="sec-overview">`+
    (o.what?`<h2>What this change does</h2><div>${md(o.what)}</div>`:"")+
    (o.scope_line?`<h2>Scope</h2><div>${md(o.scope_line)}</div>`:"")+
    ((STATE.lenses_run||[]).length?`<div class="lenses">Lenses run: ${STATE.lenses_run.map(l=>md(l)).join(", ")}</div>`:"")+
    (stats.length?`<div class="stats">${stats.join(" · ")}</div>`:"")+
    (dg?`<h2>Architecture</h2>${dg}`:"")+
    (o.verdict?`<h2>Verdict</h2><div class="verdict">${md(o.verdict)}</div>`:"")+
    (tro?`<h2>Advantages, disadvantages, risks</h2>${tro}`:"")+
    xcut+routine+
    `<h2>${LIVE?"Discuss the review with Claude":"Your notes"}</h2>`+
    renderThread("overview","the whole review",LIVE?"Ask Claude about this review…":"Note on this review…")+
    `</section>`;
}

function renderChange(ch,i){
  const b=ch.briefing||{};
  const briefing=beat("What this is",b.what)+beat("Why it exists",b.why)+
                 beat("What uses it",b.uses)+beat("Who consumes it",b.consumes)+
                 beat("Tested",b.tested);
  placed={f:new Set(),o:new Set()};
  const diff=renderDiff(ch);
  const finds=sortedComments(ch);
  const loose=finds.map((c,fid)=>placed.f.has(fid)?"":renderFinding(ch.id,c,fid)).join("")+
    lineKeys(ch.id).filter(n=>!placed.o.has(n)).map(n=>renderOwn(ch,n)).join("");
  const tro=renderTradeoffs(ch.tradeoffs), ctx=renderContext(ch.context);
  const bp=boilerplateReason(ch), {ad,dl}=diffCounts(ch);
  const talked=finds.length>0||lineKeys(ch.id).length>0||(threads[ch.id]||[]).length>0;
  const def=!(bp&&!talked);
  const open=chOpen.has(ch.id)?chOpen.get(ch.id):def;
  return `<section class="change" id="sec-${esc(ch.id)}"><details class="cb" data-id="${esc(ch.id)}" `+
    `data-def="${def?1:0}"${open?" open":""}>`+
    `<summary class="ch-head"><h2>${i+1}. ${md(ch.title||ch.id)}</h2>`+
    `<div class="ch-meta"><span class="fname">${esc(ch.file||"")}</span>`+
    (ch.kind?`<span class="kind">${esc(ch.kind)}</span>`:"")+
    (bp?`<span class="tag-bp" title="${esc(bp)}">boilerplate · ${esc(bp)}</span>`:"")+
    `<span class="ch-counts"><span class="add-t">+${ad}</span> <span class="del-t">−${dl}</span></span>`+
    `${miniBadges(ch.comments)}</div></summary>`+
    (briefing?`<div class="msg"><div class="bubble">${briefing}</div></div>`:"")+
    renderDiagrams(ch.diagrams,ch.id)+renderUsage(ch.usage)+
    (tro?`<div class="ch-sub">Advantages, disadvantages, risks</div>${tro}`:"")+
    (finds.length?"":`<div class="no-findings">Nothing jumps out — looks correct.</div>`)+
    (loose?`<div class="ch-sub">Findings not on a diff line</div>${loose}`:"")+
    `<div class="ch-sub">Diff · click a line number to discuss that line</div>${diff}`+
    (ctx?`<div class="ch-sub">Context</div>${ctx}`:"")+
    `<div class="ch-sub">${LIVE?"Discuss this change with Claude":"Your notes on this change"}</div>`+
    renderThread(ch.id,`change ${ch.id} "${ch.title||""}"`,LIVE?"Ask Claude about this change…":"Note on this change…")+
    `</details></section>`;
}

function renderRoutine(){
  const d=routineDiff(); if(!d) return "";
  const files=parseDiff(d);
  return `<section id="sec-routine"><div class="ch-head"><h2>Bookkeeping</h2></div>`+
    `<div class="ch-meta">Skipped as routine; shown in full so every changed line is on the page.</div>`+
    `<div class="diffbox">`+diffTableUnified({id:"routine"},files,{},{})+`</div></section>`;
}

function renderMain(){
  const main=document.getElementById("main"), top=main.scrollTop;
  const un=STATE._uncovered||[];
  main.innerHTML=
    (un.length?`<div class="warn"><b>${un.length} changed line${un.length>1?"s":""} of the net diff `+
      `appear in no change.</b> ${un.slice(0,12).map(esc).join(", ")}${un.length>12?", …":""}</div>`:"")+
    renderOverview()+(STATE.changes||[]).map(renderChange).join("")+renderRoutine();
  wireAsks(main); wireAccept(main);
  main.querySelectorAll("button.x").forEach(b=>b.onclick=()=>{
    const id=b.dataset.close; closedCards.add(id);
    document.getElementById(id).classList.add("closed"); syncDraftMarks();
  });
  main.querySelectorAll("details.cb").forEach(d=>d.addEventListener("toggle",()=>{
    if((d.open?"1":"0")===d.dataset.def) chOpen.delete(d.dataset.id); else chOpen.set(d.dataset.id,d.open);
  }));
  main.querySelectorAll("tr.fold-head").forEach(h=>h.onclick=()=>{
    const k=h.dataset.foldhead, on=!unfolded.has(k);
    if(on) unfolded.add(k); else unfolded.delete(k);
    h.classList.toggle("open",on);
    main.querySelectorAll("tr[data-fold]").forEach(r=>{ if(r.dataset.fold===k) r.classList.toggle("fold-hidden",!on); });
  });
  main.querySelectorAll(".jump").forEach(btn=>btn.onclick=()=>flashTo(btn.dataset.target));
  main.querySelectorAll(".mk").forEach(b=>b.onclick=()=>{
    const cid=b.closest("section").id.slice(4);
    flashTo(b.dataset.own!=null?`${cid}-O${b.dataset.own}`:`${cid}-F${b.dataset.fid}`);
  });
  main.querySelectorAll("td.gut").forEach(td=>td.onclick=()=>{
    const m=(td.parentElement.id||"").match(/^(.+)-L(\d+)$/); if(!m||m[1]==="routine") return;
    opened.add(`${m[1]}:L${m[2]}`);
    renderMain();
    const ip=document.querySelector(`#${m[1]}-O${m[2]} input`);
    if(ip){ ip.focus({preventScroll:true}); centerInMain(ip); }
  });
  main.scrollTop=top;
  spy();
}

function beat(label,val){ return val?`<div class="beat"><b>${label}:</b> ${md(val)}</div>`:""; }

function renderFinding(cid,f,fid){
  const s=sev(f.severity);
  const jump=f.line!=null?`<button class="jump" data-target="${cid}-L${f.line}">L${f.line}</button>`
            :(f.symbol?`<span class="src">${esc(f.symbol)}</span>`:"");
  const src=f.source?`<span class="src">[${esc(f.source)}]</span>`:"";
  const acc=accepted(`${cid}:F${fid}`);
  const sugg=f.suggested_fix?`<div class="sugg"><b>Suggested fix:</b> ${md(f.suggested_fix)}`+
    (LIVE?`<div><button class="accept" data-key="${esc(`${cid}:F${fid}`)}"${acc?" disabled":""}>`+
      `${acc?"Fix requested":"Apply suggested fix"}</button></div>`:"")+`</div>`:"";
  const evid=f.evidence?`<div class="sugg"><b>Evidence:</b> ${md(f.evidence)}</div>`:"";
  return `<div class="finding${closedCards.has(`${cid}-F${fid}`)?" closed":""}" id="${cid}-F${fid}" style="border-left-color:${SEVCOL[s.cls]||"var(--line)"}">`+
    `<button class="x" data-close="${cid}-F${fid}" title="Close (keeps what you typed)">✕</button>`+
    `<div class="f-head"><span class="badge ${s.cls}">${s.label}</span>${jump}${src}</div>`+
    (f.title?`<div class="f-title">${md(f.title)}</div>`:"")+
    `<div class="f-body">${md(f.body)}</div>${evid}${sugg}`+
    renderThread(`${cid}:F${fid}`,`change ${cid}, finding "${f.title||(f.body||"").slice(0,60)}"`+
      (f.line!=null?`, line ${f.line}`:""),LIVE?"Ask Claude about this finding…":"Note on this finding…",
      null,f.suggested_fix?SUGGEST+f.suggested_fix.trim():null)+`</div>`;
}

function renderOwn(ch,n){
  return `<div class="finding own${closedCards.has(`${ch.id}-O${n}`)?" closed":""}" id="${ch.id}-O${n}">`+
    `<button class="x" data-close="${ch.id}-O${n}" title="Close (keeps what you typed)">✕</button><div class="f-head">`+
    `<span class="badge" style="background:var(--accent)">Line</span>`+
    `<button class="jump" data-target="${ch.id}-L${n}">L${n}</button></div>`+
    renderThread(`${ch.id}:L${n}`,`change ${ch.id}, ${ch.file||""} line ${n}`,
      LIVE?`Ask Claude about line ${n}…`:`Note on line ${n}…`)+`</div>`;
}

function renderContext(blocks){
  return (blocks||[]).map(b=>
    `<details class="ctx" ${b.collapsed?"":"open"}><summary>${md(b.label||"Context")} `+
    (b.path?`<span class="ctx-path">${esc(b.path)}</span>`:"")+`</summary>`+
    `<pre>${esc(b.code||"")}</pre></details>`).join("");
}

function flashTo(id){
  const el=document.getElementById(id); if(!el) return;
  const cb=el.closest("details.cb"); if(cb&&!cb.open) cb.open=true;
  if(closedCards.delete(id)) el.classList.remove("closed");
  centerInMain(el);
  el.classList.remove("flash"); void el.offsetWidth; el.classList.add("flash");
}

function renderTop(){
  document.getElementById("title").textContent=STATE.title||"Code review";
  document.getElementById("scope").textContent=STATE.scope||"";
  document.getElementById("gen").textContent=STATE.generated_at||"";
  const ch=STATE.changes||[];
  const canWs=ch.some(c=>c.diff_nows), canWhole=ch.some(hasWhole);
  document.querySelectorAll("#seg-split button").forEach(b=>{
    b.classList.toggle("on",(b.dataset.split==="1")===view.split);
    b.onclick=()=>{ view.split=b.dataset.split==="1"; renderTop(); renderMain(); };
  });
  const bind=(id,key,can)=>{
    const el=document.getElementById(id); el.checked=view[key]&&can; el.disabled=!can;
    el.parentElement.classList.toggle("on",el.checked);
    el.onchange=()=>{ view[key]=el.checked; renderTop(); renderMain(); };
  };
  bind("ws","ignoreWs",canWs); bind("whole","whole",canWhole);
}

// theme toggle (stamps data-theme, overriding the system preference)
document.getElementById("copy-btn").onclick=()=>{
  const b=document.getElementById("copy-btn"), t=repliesMarkdown();
  if(!t){ b.textContent="Nothing to copy"; setTimeout(updateCount,1500); return; }
  copyText(t).then(()=>{ b.textContent="Copied"; setTimeout(updateCount,1500); },
    ()=>{ b.textContent="Copy failed"; setTimeout(updateCount,1500); });
};
updateCount();
document.getElementById("theme-btn").onclick=()=>{
  const r=document.documentElement, cur=r.getAttribute("data-theme");
  r.setAttribute("data-theme", cur==="dark"?"light":"dark");
};

renderTop();
renderSidebar();
renderMain();
document.getElementById("main").onscroll=spy;
if(LIVE){ refresh(); setInterval(refresh,1500); }
renderStatus();
</script>
</body></html>"""


def changed_lines(diff):
    """The changed lines of a unified diff as {"path:+new" | "path:-old"}.

    Context lines and hunk headers are ignored, so the same line is found
    whatever context a change's diff was cut with.
    """
    out, path, old, new = set(), None, 0, 0
    for raw in (diff or "").split("\n"):
        if raw.startswith("+++ "):
            path = raw[4:].removeprefix("b/") if raw[4:] != "/dev/null" else path
        elif raw.startswith("--- "):
            path = raw[4:].removeprefix("a/") if raw[4:] != "/dev/null" else path
        elif raw.startswith("@@"):
            m = re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)", raw)
            if m:
                old, new = int(m.group(1)), int(m.group(2))
        elif raw.startswith("diff "):
            path = None
        elif path and raw.startswith("+"):
            out.add(f"{path}:+{new}")
            new += 1
        elif path and raw.startswith("-"):
            out.add(f"{path}:-{old}")
            old += 1
        elif path and raw.startswith(" "):
            old += 1
            new += 1
    return out


def uncovered(state):
    """Changed lines of `full_diff` that no change and no `summary.routine_diff` shows."""
    if not state.get("full_diff"):
        return []
    shown = changed_lines((state.get("summary") or {}).get("routine_diff"))
    for ch in state.get("changes") or []:
        shown |= changed_lines(ch.get("diff"))
    return sorted(changed_lines(state["full_diff"]) - shown)


def build_page(state):
    """Return the whole review as one self-contained HTML page."""
    title = state.get("title") or "Code review"
    state = {**state, "_uncovered": uncovered(state)}
    state.pop("full_diff", None)
    # The state is baked into a literal <script>, and reviewed diffs routinely
    # contain "</script>". Escaping the angle brackets keeps reviewed content
    # from terminating the block early; \uXXXX decodes back to the same text.
    baked = (json.dumps(state, ensure_ascii=False)
             .replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026"))
    # One pass, so a placeholder-like string inside the reviewed state is left alone.
    values = {"TITLE": title.replace("&", "&amp;").replace("<", "&lt;"),
              "STATE": baked, "ACCEPT": ACCEPT_TEXT, "SUGGEST": SUGGEST_PREFIX}
    return re.sub(r"__(TITLE|STATE|ACCEPT|SUGGEST)__", lambda m: values[m.group(1)], TEMPLATE)


def open_in_browser(path):
    """Open `path` in the reader's default browser. True if a viewer was launched.

    Prefers the platform launcher over `webbrowser`, which on macOS drives
    AppleScript and both fails and complains loudly where app launching is
    unavailable (a sandbox, a headless box, an SSH session).
    """
    try:
        if sys.platform == "darwin":
            return subprocess.run(["open", path], capture_output=True).returncode == 0
        if sys.platform == "win32":
            os.startfile(path)  # noqa: S606 - the only launcher Windows offers
            return True
        if subprocess.run(["xdg-open", path], capture_output=True).returncode == 0:
            return True
    except OSError:
        pass
    return webbrowser.open(f"file://{path}")


def main():
    ap = argparse.ArgumentParser(description="Render the ui-code-review review page.")
    ap.add_argument("input", nargs="?", help="Path to state JSON (default: stdin).")
    ap.add_argument("-o", "--output", default="review.html", help="Output HTML path.")
    ap.add_argument("--open", action="store_true", dest="open_browser",
                    help="Open the rendered page in the default browser.")
    args = ap.parse_args()

    raw = open(args.input, encoding="utf-8").read() if args.input else sys.stdin.read()
    state = json.loads(raw)
    gaps = uncovered(state)
    if gaps:
        print(f"WARNING: {len(gaps)} changed lines appear in no change: {', '.join(gaps[:10])}",
              file=sys.stderr)
    with open(args.output, "w", encoding="utf-8") as f:
        f.write(build_page(state))
    path = os.path.abspath(args.output)
    print(f"Wrote {args.output}", flush=True)
    if args.open_browser and not open_in_browser(path):
        # no browser this process can launch: the path is still the whole review
        print(f"Could not open a browser. Open it yourself: {path}", file=sys.stderr)


if __name__ == "__main__":
    main()
