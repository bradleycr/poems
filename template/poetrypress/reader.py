# -*- coding: utf-8 -*-
"""The reader: one self-contained HTML file per volume.

Chrome only. The leaves come from `leaves.py`, the numbers from `typography.py`,
the faces from `fonts.py`. Nothing here fetches anything: no external CSS, no
webfont URL, no image, no script tag with a src. The file is the book.

The page box is sized from container-query units of `#stage`, and everything
inside a leaf is a cqw of that leaf, so the same file fills a phone, a desktop
column, or an iframe on somebody else's site, and rescales while it does.
"""

from __future__ import annotations

import html
import os
import string

from .fonts import font_faces
from .formats import load_volume
from .leaves import (PAGE_CSS, audit, esc, folios_from, plan_volume,
                     render_leaf)
from .typography import geometry_from, num

__all__ = ["render_html", "build_volume", "glyph_text", "document"]

CHROME_CSS = """
:root{--room:#141110;--room-2:#241d18;--chrome:#eae3d6;--chrome-dim:#a4977f;
--rust:#9c4a2f}
html,body{margin:0;padding:0;height:100%;background:var(--room)}
body{overflow:hidden;font-family:var(--serif);color:var(--chrome)}
#stage{position:fixed;inset:0;container-type:size;display:grid;
grid-template-rows:auto 1fr auto;
background:radial-gradient(120% 90% at 50% 0%,#2b231c 0%,#1a1512 55%,#100d0b 100%)}
#bar{display:flex;align-items:baseline;gap:.9em;padding:2.6cqh 3.4cqw .4cqh;
font-size:clamp(9px,1.35cqw,15px);letter-spacing:.14em;text-transform:uppercase;
color:var(--chrome-dim)}
#bar .vt{color:var(--chrome)}
#bar .st{font-size:.82em;letter-spacing:.16em;color:var(--chrome-dim);
border:1px solid #453a2e;border-radius:2px;padding:.15em .45em}
#bar .sp{flex:1}
#bar button{background:none;border:1px solid #453a2e;color:var(--chrome-dim);
font:inherit;letter-spacing:.14em;text-transform:uppercase;padding:.35em .7em;
border-radius:2px;cursor:pointer}
#bar button:hover{color:var(--chrome);border-color:#6b5943}
#book{position:relative;place-self:center;perspective:2600px;
transform-style:preserve-3d;--cols:2;
height:min(84cqh,calc(86cqw * var(--ph) / (var(--pw) * var(--cols))));
aspect-ratio:calc(var(--pw) * var(--cols)) / var(--ph);
box-shadow:0 2.2cqh 5cqw -1.4cqh rgba(0,0,0,.62)}
body[data-mode="single"] #book{--cols:1}
.leaf{position:absolute;top:0;height:100%;width:calc(100% / var(--cols));
display:none;transform-origin:0 50%;backface-visibility:hidden}
.leaf.on{display:block}
/* the left page is the verso and the right is the recto, whether the reader
   shows one page or two: a lone recto stays where a recto belongs */
.leaf.pos-l{left:0;transform-origin:100% 50%}
.leaf.pos-r{left:calc(100% - 100% / var(--cols))}
.leaf.verso{box-shadow:inset -1.6cqw 0 2.4cqw -2cqw rgba(60,42,26,.22)}
.leaf.recto{box-shadow:inset 1.6cqw 0 2.4cqw -2cqw rgba(60,42,26,.22)}
body[data-dir="next"] .leaf.on.pos-r{animation:turn-in .46s cubic-bezier(.3,.05,.2,1) both}
body[data-dir="next"] .leaf.on.pos-l{animation:fade-in .34s ease both}
body[data-dir="prev"] .leaf.on.pos-l{animation:turn-back .46s cubic-bezier(.3,.05,.2,1) both}
body[data-dir="prev"] .leaf.on.pos-r{animation:fade-in .34s ease both}
@keyframes turn-in{from{transform:rotateY(-86deg);opacity:.35}to{transform:none;opacity:1}}
@keyframes turn-back{from{transform:rotateY(86deg);opacity:.35}to{transform:none;opacity:1}}
@keyframes fade-in{from{opacity:0}to{opacity:1}}
#nav button{position:absolute;top:50%;transform:translateY(-50%);z-index:5;
width:2.9em;height:2.9em;border-radius:50%;border:1px solid #453a2e;
background:rgba(20,17,16,.55);color:var(--chrome-dim);font-size:clamp(13px,2.1cqw,22px);
line-height:1;cursor:pointer;backdrop-filter:blur(2px)}
#nav button:hover:not(:disabled){color:var(--chrome);border-color:#6b5943}
#nav button:disabled{opacity:.28;cursor:default}
#prev{left:1.1cqw}#next{right:1.1cqw}
#toc{overflow-x:auto;overflow-y:hidden;padding:.9cqh 0 1.5cqh;
border-top:1px solid #2a221b;background:linear-gradient(#171310,#120f0d)}
#toc ol{display:flex;gap:1.5em;margin:0;padding:0 3.4cqw;list-style:none;
white-space:nowrap;scroll-behavior:smooth}
#toc button{display:flex;align-items:baseline;gap:.55em;background:none;border:0;
padding:.25em 0;color:var(--chrome-dim);font:inherit;
font-size:clamp(10px,1.32cqw,14px);cursor:pointer;
border-bottom:1px solid transparent}
#toc button:hover{color:var(--chrome)}
#toc button.on{color:var(--chrome);border-bottom-color:var(--rust)}
#toc .n{font-size:.8em;letter-spacing:.1em;color:#6f6250}
#toc .unt{font-style:italic}
#toc .f{font-size:.78em;color:#6f6250;font-variant-numeric:oldstyle-nums}
#toc::-webkit-scrollbar{height:6px}
#toc::-webkit-scrollbar-thumb{background:#332a22}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}
@media (prefers-reduced-motion:reduce){.leaf.on{animation:none!important}}
@media (max-width:520px){#bar .va{display:none}}
"""

CHROME_JS = """
(function(){
 var leaves=[].slice.call(document.querySelectorAll('#book .leaf'));
 var toc=[].slice.call(document.querySelectorAll('#toc button'));
 var N=leaves.length, groups=[], gi=0, dir='next';
 var body=document.body, prev=document.getElementById('prev'),
     next=document.getElementById('next'), pos=document.getElementById('pos'),
     modeBtn=document.getElementById('mode');
 function mode(){return body.getAttribute('data-mode')==='single'?'single':'spread';}
 function build(keep){
   var m=mode();
   if(m==='single'){groups=leaves.map(function(_,i){return [i];});}
   else{groups=[[0]];
     for(var i=1;i<N;i+=2){groups.push(i+1<N?[i,i+1]:[i]);}}
   if(!keep)gi=0;
   gi=Math.max(0,Math.min(gi,groups.length-1));
   render(keep);
 }
 function render(animate){
   var g=groups[gi]||[0], first=g[0];
   leaves.forEach(function(el,i){
     el.classList.toggle('on',g.indexOf(i)>=0);
     el.classList.toggle('pos-l',i%2===1);
     el.classList.toggle('pos-r',i%2===0);
   });
   if(animate)body.setAttribute('data-dir',dir);
   prev.disabled=gi<=0; next.disabled=gi>=groups.length-1;
   if(pos)pos.textContent=(mode()==='single'?'page ':'spread ')+
     (gi+1)+' / '+groups.length;
   var act=-1;
   toc.forEach(function(b){var l=+b.getAttribute('data-leaf');
     if(l<=first&&l>act)act=l;});
   toc.forEach(function(b){
     var on=+b.getAttribute('data-leaf')===act;
     b.classList.toggle('on',on);
     b.setAttribute('aria-current',on?'true':'false');
     if(on&&b.scrollIntoView)b.scrollIntoView({block:'nearest',inline:'nearest'});
   });
   var piece=null;
   for(var k=first;k>=0;k--){
     var p=leaves[k].getAttribute('data-piece');
     if(p){piece=p;break;}
   }
   try{if(piece)history.replaceState(null,'','#'+piece);}catch(e){}
 }
 function go(n,how){
   n=Math.max(0,Math.min(n,groups.length-1));
   if(n===gi)return;
   dir=how||(n>gi?'next':'prev'); gi=n; render(true);
 }
 function jump(leafIndex){
   for(var i=0;i<groups.length;i++){if(groups[i].indexOf(leafIndex)>=0){
     go(i,leafIndex>=groups[gi][0]?'next':'prev'); return;}}
 }
 prev.addEventListener('click',function(){go(gi-1,'prev');});
 next.addEventListener('click',function(){go(gi+1,'next');});
 toc.forEach(function(b){b.addEventListener('click',function(){
   jump(+b.getAttribute('data-leaf'));});});
 modeBtn.addEventListener('click',function(){
   setMode(mode()==='single'?'spread':'single');
 });
 document.addEventListener('keydown',function(e){
   if(e.metaKey||e.ctrlKey||e.altKey)return;
   var k=e.key;
   if(k==='ArrowRight'||k==='PageDown'||k===' '){e.preventDefault();go(gi+1,'next');}
   else if(k==='ArrowLeft'||k==='PageUp'){e.preventDefault();go(gi-1,'prev');}
   else if(k==='Home'){e.preventDefault();go(0,'prev');}
   else if(k==='End'){e.preventDefault();go(groups.length-1,'next');}
 });
 var x0=null;
 document.addEventListener('touchstart',function(e){
   if(e.touches.length===1)x0=e.touches[0].clientX;},{passive:true});
 document.addEventListener('touchend',function(e){
   if(x0===null)return;var dx=e.changedTouches[0].clientX-x0;x0=null;
   if(Math.abs(dx)>44)go(gi+(dx<0?1:-1),dx<0?'next':'prev');},{passive:true});
 function label(){
   modeBtn.textContent=mode()==='single'?'one page':'two pages';
   modeBtn.title=mode()==='single'?'Showing one page — tap for two'
                                 :'Showing two pages — tap for one';}
 function setMode(m){
   var cur=(groups[gi]||[0])[0];
   body.setAttribute('data-mode',m); build(false); jump(cur); label();}
 body.setAttribute('data-mode', window.innerWidth<700?'single':'spread');
 label(); build(false);
 var rz=null;
 window.addEventListener('resize',function(){
   clearTimeout(rz);
   rz=setTimeout(function(){
     var want=window.innerWidth<700?'single':'spread';
     if(want!==mode())setMode(want);
   },180);});
 var want=location.hash.replace('#','');
 function seek(h){if(!h)return;for(var i=0;i<leaves.length;i++){
   if(leaves[i].getAttribute('data-piece')===h){jump(i);break;}}}
 seek(want);
 window.addEventListener('hashchange',function(){seek(location.hash.replace('#',''));});
})();
"""


def glyph_text(manifest, pieces, folios):
    """Every character the volume can set. Subsetting is by text."""
    parts = ["".join(string.printable),
             "\u2018\u2019\u201c\u201d\u2013\u2014\u2026\u00d7\u00e9\u00e8\u00fc\u00f6\u00e4\u00df"]
    for key in ("title", "author", "year", "volume", "note"):
        val = manifest.get(key)
        if isinstance(val, str):
            parts.append(val)
    for piece in pieces:
        if piece.get("title"):
            parts.append(piece["title"])
        for stanza in piece["stanzas"]:
            parts.extend(stanza)
    parts.extend(["0123456789", "spreadpage", "volum eta", "contents"])
    return "\n".join(parts)


def toc_rows(pieces, folios, plan):
    """One row per piece: number, label, folio, the leaf it opens on."""
    first = {}
    for i, item in enumerate(plan):
        if item["kind"] == "poem" and item["part"][0] == 1:
            first[item["piece"]["id"]] = i
    rows = []
    for n, piece in enumerate(pieces, 1):
        i = first.get(piece["id"])
        folio = folios[i] if i is not None else ""
        label = piece.get("title") or piece["label"]
        if len(label) > 46:                       # a strip, not a line of verse
            label = label[:45].rstrip(" ,;:-") + "\u2026"
        rows.append(
            '<li><button type="button" data-leaf="%d">'
            '<span class="n">%02d</span>'
            '<span class="l%s">%s</span>'
            '<span class="f">%s</span></button></li>'
            % (i if i is not None else 0,
               n, "" if piece.get("title") else " unt",
               esc(label), folio))
    return "<ol>" + "".join(rows) + "</ol>"


def document(manifest, geom, leaves_html, toc_html, fonts_css, npieces, nleaves):
    title = manifest.get("title", "")
    author = manifest.get("author", "")
    status = manifest.get("status") or "published"
    head_title = "%s \u2014 %s" % (title, author) if author else title
    badge = ('<span class="st">%s</span>' % esc(status)) if status != "published" else ""
    doc = """<!doctype html>
<html lang="__LANG__">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>__HEAD_TITLE__</title>
<meta name="description" content="__DESC__">
<meta name="generator" content="poetrypress">
<style>
__FONTS__
:root{__VARS__}
__PAGE__
__CHROME__
</style>
</head>
<body data-mode="spread" data-status="__STATUS__">
<div id="stage">
<header id="bar">
<span class="vt">__TITLE__</span>
<span class="va">__AUTHOR__</span>
__BADGE__
<span class="sp"></span>
<span id="pos"></span>
<button type="button" id="mode" title="One page or two">spread</button>
</header>
<main id="book">
__LEAVES__
</main>
<nav id="nav"><button type="button" id="prev" aria-label="Previous page">\u2039</button><button type="button" id="next" aria-label="Next page">\u203a</button></nav>
<footer id="toc" aria-label="Contents">__TOC__</footer>
</div>
<script>__JS__</script>
</body>
</html>
"""
    swaps = {
        "__LANG__": esc(manifest.get("lang", "en")),
        "__HEAD_TITLE__": esc(head_title),
        "__DESC__": esc("%s, %s pieces, %s x %s mm"
                        % (title, npieces, num(geom.W), num(geom.H))),
        "__FONTS__": fonts_css,
        "__VARS__": geom.css_vars(),
        "__PAGE__": PAGE_CSS,
        "__CHROME__": CHROME_CSS,
        "__STATUS__": esc(status),
        "__TITLE__": esc(title),
        "__AUTHOR__": esc(author),
        "__BADGE__": badge,
        "__LEAVES__": leaves_html,
        "__TOC__": toc_html,
        "__JS__": CHROME_JS,
    }
    for token in sorted(swaps, key=len, reverse=True):
        doc = doc.replace(token, swaps[token])
    return doc


def render_html(manifest, pieces, geom, fonts_css="", warnings=None,
                plan=None):
    """Assemble the whole file from already-loaded pieces."""
    warnings = warnings if warnings is not None else []
    if plan is None:
        plan = plan_volume(pieces, geom)[0]
    folios = folios_from(plan)
    edit_base = manifest.get("edit_base")
    manifest = dict(manifest)
    manifest["_pieces"] = len(pieces)

    leaves_html = "\n".join(
        render_leaf(item, i, geom, manifest, folios[i], edit_base)
        for i, item in enumerate(plan))
    toc_html = toc_rows(pieces, folios, plan)
    problems = audit(plan, geom, pieces)
    if problems:
        warnings.extend(problems)
    return document(manifest, geom, leaves_html, toc_html, fonts_css,
                    len(pieces), len(plan))


def build_volume(manifest_path, out_path, fonts_dir=None, subset=True,
                 content_dir=None, edit_base=None):
    """Manifest + folder -> one HTML file. Returns a report dict."""
    manifest, pieces, warnings = load_volume(manifest_path, content_dir)
    geom = geometry_from(manifest, warnings)
    if edit_base:
        manifest["edit_base"] = edit_base

    plan, notes = plan_volume(pieces, geom)
    fonts_css, used = font_faces(fonts_dir, glyph_text(manifest, pieces,
                                                       folios_from(plan)),
                                 warnings, subset)
    text = render_html(manifest, pieces, geom, fonts_css, warnings, plan)

    out_dir = os.path.dirname(os.path.abspath(out_path))
    os.makedirs(out_dir, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(text)

    return {
        "id": manifest.get("id"),
        "title": manifest.get("title"),
        "status": manifest.get("status") or "published",
        "trim": "%sx%s" % (num(geom.W), num(geom.H)),
        "out": out_path,
        "bytes": len(text.encode("utf-8")),
        "pieces": len(pieces),
        "leaves": len(plan),
        "blank_leaves": sum(1 for i in plan if i["kind"] == "blank"),
        "two_leaf_poems": sum(1 for i in plan if i["kind"] == "poem"
                              and i["part"][1] > 1) // 2,
        "fonts": used,
        "geom": geom,
        "warnings": warnings,
        "notes": notes,
        "plan": plan,
        "pieces_data": pieces,
    }
