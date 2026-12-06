# -*- coding: utf-8 -*-
"""Leaves: pagination and the page CSS.

The rules, unchanged from the printed book:

* a titled poem hangs from the head margin;
* an untitled piece sits on the optical centre (a little above the true centre);
* poems are flush left and ragged right, never justified, never hyphenated;
* a piece of `miniature_max` lines or fewer is a miniature: it gets a blank
  facing leaf, and two miniatures never sit next to each other;
* a long poem may run over two leaves, split at a stanza boundary so that the
  two halves are as close in height as the choser can make them — never
  "fill the first leaf and pour the rest over".

Every measurement inside a leaf is a `cqw` of that leaf, so the same markup sets
a 105 mm page and a 216 mm page, and the same file rescales when the iframe
changes size. The trim itself only fixes the aspect ratio and the numbers in
`:root`.
"""

from __future__ import annotations

import html

from .typography import (available_height, block_height, fit_lead, num,
                         split_pages)

__all__ = ["PAGE_CSS", "CHROME_TYPE", "plan_volume", "render_leaf", "render_front",
           "render_colophon", "folios_from", "leaf_text", "audit", "esc"]

CHROME_TYPE = "EB Garamond"


def esc(text):
    return html.escape(str(text), quote=True)


# ----------------------------------------------------------------------- CSS

PAGE_CSS = """
*,*::before,*::after{box-sizing:border-box}
:root{--paper:#f4efe4;--ink:#1c1915;--ink-soft:#4a4238;--ink-faint:#9a8f7d;
--serif:'EB Garamond','EBGaramond',Garamond,'Iowan Old Style','Palatino Linotype',
Palatino,Georgia,'Times New Roman',serif}
.leaf{position:relative;overflow:hidden;background:var(--paper);color:var(--ink);
container-type:size;font-family:var(--serif);font-kerning:normal;
font-variant-ligatures:common-ligatures contextual;
-webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}
.leaf .block{position:absolute;
left:calc(var(--inner)*1cqw);right:calc(var(--outer)*1cqw);
top:calc((var(--top) + var(--shift,0))*1cqw)}
.leaf.verso .block{left:calc(var(--outer)*1cqw);right:calc(var(--inner)*1cqw)}
.leaf .ttl{margin:0;padding:0 0 calc((var(--title-gap) - var(--title))*1cqw);
font-style:italic;font-weight:400;font-size:calc(var(--title)*1cqw);
line-height:1;letter-spacing:.005em;color:var(--ink-soft)}
.leaf p{margin:0;font-size:calc(var(--body)*1cqw);
line-height:calc(var(--lead)*1cqw);text-align:left;text-align-last:left;
white-space:pre-wrap;tab-size:4;
-hyphens:none;-webkit-hyphens:none;hyphenate-character:"";
overflow-wrap:normal;word-break:normal;
text-indent:-1.35em;padding-left:1.35em}
.leaf p.stanza + p.stanza{margin-top:calc(var(--stanza-gap)*1cqw);text-indent:-1.35em}
.leaf .folio{position:absolute;left:0;right:0;
bottom:calc(var(--folio-baseline)*1cqw);text-align:center;
font-size:calc(var(--folio)*1cqw);line-height:1;color:var(--ink-faint);
font-variant-numeric:oldstyle-nums;letter-spacing:.06em}
.leaf .edit{position:absolute;bottom:calc((var(--folio-baseline) - .9)*1cqw);
right:calc(var(--outer)*1cqw);width:calc(1.7cqw);height:calc(1.7cqw);
color:var(--ink-faint);opacity:0;transition:opacity .18s ease}
.leaf.verso .edit{right:auto;left:calc(var(--outer)*1cqw)}
.leaf:hover .edit,.leaf .edit:focus-visible{opacity:.55}
.leaf .edit:hover{opacity:1;color:#9c4a2f}
.leaf .edit::after{content:"";position:absolute;inset:-1.2cqw}
.leaf .edit svg{display:block;width:100%;height:100%;fill:none;
stroke:currentColor;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round}
/* a phone has no hover: the pencil is always there, and the tap target is a thumb */
@media (hover:none){
.leaf .edit{opacity:.42;width:44px;height:44px;display:flex;align-items:center;
justify-content:center;bottom:calc((var(--folio-baseline) - 2.3)*1cqw)}
.leaf.verso .edit{left:calc(var(--outer)*1cqw - 16px)}
.leaf .edit::after{content:none}
.leaf .edit svg{width:17px;height:17px;flex:none}
.leaf .edit:active{opacity:1;color:#9c4a2f}
}
.leaf.front,.leaf.colophon{padding:0}
.leaf .titlepage{position:absolute;left:calc(var(--inner)*1cqw);
right:calc(var(--outer)*1cqw);top:26%;text-align:left}
.leaf .titlepage .series{font-size:calc(var(--folio)*1cqw);letter-spacing:.22em;
text-transform:uppercase;color:var(--ink-faint);margin-bottom:calc(var(--lead)*2*1cqw)}
.leaf .titlepage h1{margin:0;font-weight:400;font-style:italic;
font-size:calc(var(--title)*2.15*1cqw);line-height:1.06;letter-spacing:-.01em}
.leaf .titlepage .by{margin-top:calc(var(--lead)*2.4*1cqw);
font-size:calc(var(--body)*1.1*1cqw);line-height:calc(var(--lead)*1cqw);color:var(--ink-soft)}
.leaf .titlepage .yr{margin-top:calc(var(--lead)*.4*1cqw);
font-size:calc(var(--folio)*1cqw);letter-spacing:.14em;color:var(--ink-faint)}
.leaf .colo{position:absolute;left:calc(var(--inner)*1cqw);
right:calc(var(--outer)*1cqw);bottom:calc(var(--folio-baseline)*3.4*1cqw);
font-size:calc(var(--folio)*.95*1cqw);line-height:1.62;color:var(--ink-soft)}
.leaf .colo p{margin:0;text-indent:0;padding-left:0;font-size:inherit;line-height:inherit}
.leaf .colo p + p{margin-top:calc(var(--folio)*1.5*1cqw)}
"""

PENCIL = ('<svg viewBox="0 0 24 24" aria-hidden="true">'
          '<path d="M4 20h4L20 8l-4-4L4 16v4z"/><path d="M14 6l4 4"/></svg>')


# ------------------------------------------------------------------ planning

def plan_volume(pieces, geom):
    """Walk the pieces and decide the leaves. Returns (plan, notes).

    A miniature always faces a blank leaf, so two epigrams never square up
    across the fold; when the run would land a miniature on a recto with a
    poem already facing it, one blank buys it a spread of its own. A poem over
    two leaves opens on a verso, so both halves fall in one spread and the
    continuation never faces a different poem.
    """
    plan = [{"kind": "title"}, {"kind": "blank", "why": "verso of the title page"}]
    notes = []
    prev_mini = False

    for piece in pieces:
        nlines = len(piece["lines"])
        mini = nlines <= geom.miniature_max

        if mini:
            leaf = {"kind": "poem", "piece": piece, "part": [1, 1],
                    "stanzas": piece["stanzas"],
                    "centre": not piece.get("heading")}
            plan.append(leaf)
            i = len(plan) - 1
            partner = i + 1 if i % 2 else i - 1   # the leaf across the fold
            if partner < i and plan[partner]["kind"] != "blank":
                # a poem already faces this one; give the miniature a spread
                # of its own by opening it on the verso instead
                plan.pop()
                plan.append({"kind": "blank",
                             "why": "verso so a miniature opens its spread"})
                plan.append(leaf)
                i += 1
                partner = i + 1
            if partner >= len(plan):
                plan.append({"kind": "blank",
                             "why": "facing leaf of a miniature"})
            prev_mini = True
            continue

        split = split_pages(piece, geom)
        if split is None:
            prev_mini = False
            if block_height(piece, geom) > available_height(geom):
                lead = fit_lead(piece, geom)
                if block_height(piece, geom, lead) > available_height(geom) + 0.5:
                    notes.append("%s: %d lines do not fit one leaf even at %.2f pt "
                                 "leading; it will overrun"
                                 % (piece["id"], nlines, lead))
                else:
                    notes.append("%s: %d lines set tight at %.2f pt leading to stay "
                                 "on one leaf" % (piece["id"], nlines, lead))
                piece = dict(piece, lead=lead)
            plan.append({"kind": "poem", "piece": piece, "part": [1, 1],
                         "stanzas": piece["stanzas"],
                         "centre": not piece.get("heading")})
            continue

        prev_mini = False
        chunks, how = split
        lead = fit_lead({"stanzas": chunks[0],
                         "heading": piece.get("heading")}, geom)
        lead2 = fit_lead({"stanzas": chunks[1], "heading": False}, geom)
        lead = min(lead, lead2)
        if len(plan) % 2 == 0:
            plan.append({"kind": "blank", "why": "verso for a poem over two leaves"})
        for k, chunk in enumerate(chunks):
            plan.append({"kind": "poem", "piece": piece, "part": [k + 1, 2],
                         "stanzas": chunk, "centre": False, "lead": lead})
        notes.append("%s: %d lines over two leaves, split after %s"
                     % (piece["id"], nlines, how))

    if len(plan) % 2 == 1:            # the colophon is set on a recto
        plan.append({"kind": "blank", "why": "verso before the colophon"})
    plan.append({"kind": "colophon"})
    return plan, notes


def folios_from(plan):
    """Printed folio per leaf, or None. Blanks and the front matter are silent."""
    out, n = [], 0
    for item in plan:
        if item["kind"] == "title":
            n += 1
            out.append(1)
        elif item["kind"] == "blank":
            n += 1
            out.append(None)
        else:
            n += 1
            out.append(n)
    return out


def leaf_text(item, piece=None):
    if item["kind"] == "poem":
        p = item.get("piece") or piece
        st = item["stanzas"]
        return "\n".join("\n".join(s) for s in st)
    return ""


def audit(plan, geom, pieces):
    """Post-conditions worth failing a build over."""
    problems = []
    poems = [i for i, it in enumerate(plan) if it["kind"] == "poem"]
    for a, b in zip(poems, poems[1:]):
        A, B = plan[a], plan[b]
        if A["part"][1] > 1 or B["part"][0] > 1:
            continue
        if len(A["piece"]["lines"]) <= geom.miniature_max and \
                len(B["piece"]["lines"]) <= geom.miniature_max:
            # two leaves face each other only inside one spread, which pairs
            # an odd index with the even one after it
            if a % 2 and b == a + 1:
                problems.append("miniatures %s and %s face each other"
                                % (A["piece"]["id"], B["piece"]["id"]))
    for i, it in enumerate(plan):
        if it["kind"] == "poem" and it["part"][0] == 1:
            if len(it["piece"]["lines"]) <= geom.miniature_max:
                # the facing leaf is across the fold: i+1 for a verso (odd
                # index), i-1 for a recto, since spreads pair (odd, even)
                partner = i + 1 if i % 2 else i - 1
                if not (0 <= partner < len(plan)) or \
                        plan[partner]["kind"] != "blank":
                    problems.append("miniature %s has no blank facing leaf"
                                    % it["piece"]["id"])
    for it in plan:
        if it["kind"] == "poem":
            h = block_height(
                {"heading": it["piece"].get("heading") and it["part"][0] == 1,
                 "stanzas": it["stanzas"]},
                geom, it.get("lead"))
            if h > available_height(geom) + 0.5:
                problems.append("%s part %d overruns its leaf by %.1f pt"
                                % (it["piece"]["id"], it["part"][0],
                                   h - available_height(geom)))
    return problems


# ----------------------------------------------------------------- rendering

def _shift(geom, item):
    """How far below the head margin an untitled piece sits, in cqw."""
    if not item.get("centre"):
        return 0.0
    p = item["piece"]
    st = item["stanzas"]
    h = block_height({"heading": False, "stanzas": st}, geom, item.get("lead"))
    h_mm = h * 25.4 / 72.0
    room = geom.text_height - h_mm
    return max(0.0, room * 0.44) / geom.W * 100.0


def render_leaf(item, index, geom, manifest, folio, edit_base=None):
    kind = item["kind"]
    part = item.get("part", [1, 1])
    side = "recto" if index % 2 == 0 else "verso"

    if kind == "blank":
        return ('<section class="leaf %s blank" id="leaf-%d" aria-hidden="true">'
                '</section>' % (side, index + 1))

    if kind == "title":
        return render_front(manifest, geom, index)

    if kind == "colophon":
        return render_colophon(manifest, geom, index)

    piece = item["piece"]
    lead = item.get("lead")
    style = "--shift:%s" % num(_shift(geom, item))
    if lead:
        style += ";--lead:%s" % num(lead * 25.4 / 72.0 / geom.W * 100.0)

    head = ""
    if piece.get("heading") and part[0] == 1:
        head = '<h2 class="ttl">%s</h2>' % esc(piece["title"])

    body = []
    for stanza in item["stanzas"]:
        body.append('<p class="stanza">%s</p>' % "<br>".join(esc(l) for l in stanza))
    body = "".join(body)

    # the first leaf is shown before the reader's script runs, so a reader with
    # no javascript still opens on the title page instead of an empty room
    boot = " on pos-r" if index == 0 else ""
    attrs = ('class="leaf %s%s" id="leaf-%d" data-folio="%s" data-piece="%s" '
             'data-part="%d"' % (side, boot, index + 1, folio if folio else "",
                                 esc(piece["id"]), part[0]))
    pencil = ""
    if edit_base and part[0] == 1:
        pencil = ('<a class="edit" href="%s%s" target="_blank" rel="noopener" '
                  'title="Edit %s" aria-label="Edit this poem on GitHub">%s</a>'
                  % (esc(edit_base), esc(piece["relpath"]),
                     esc(piece.get("title") or piece["id"]), PENCIL))
    fol = '<div class="folio">%d</div>' % folio if folio else ""
    return ('<section %s><div class="block" style="%s">%s%s</div>%s%s</section>'
            % (attrs, style, head, body, pencil, fol))


def render_front(manifest, geom, index):
    vol = manifest.get("volume") or ""
    series = str(vol).strip()
    if series and not series.lower().startswith("volume"):
        series = "volume " + series
    author = manifest.get("author") or ""
    year = manifest.get("year") or ""
    return (
        '<section class="leaf recto front on pos-r" id="leaf-%d">'
        '<div class="titlepage">'
        '<div class="series">%s</div>'
        '<h1>%s</h1>'
        '<div class="by">%s</div>'
        '<div class="yr">%s</div>'
        '</div></section>'
        % (index + 1, esc(series),
           esc(manifest.get("title", "")).replace("\n", "<br>"),
           esc(author), esc(year)))


def render_colophon(manifest, geom, index, extra=None):
    note = manifest.get("note")
    paras = []
    if note:
        paras.append("<p>%s</p>" % esc(note))
    n = manifest.get("_pieces")
    line = []
    if n:
        line.append("%s pieces" % n)
    line.append("set in %s at %s on %s pt" % (CHROME_TYPE, num(geom.body),
                                              num(geom.lead)))
    line.append("trim %s \u00d7 %s mm" % (num(geom.W), num(geom.H)))
    paras.append("<p>%s.</p>" % ", ".join(line))
    side = "recto" if index % 2 == 0 else "verso"
    return ('<section class="leaf %s colophon" id="leaf-%d">'
            '<div class="colo">%s</div></section>'
            % (side, index + 1, "".join(paras)))
