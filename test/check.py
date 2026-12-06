#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Sanity-check a built reader. No BeautifulSoup, no browser: regex only.

    python3 test/check.py dist/vol-1.html          --manifest volumes/vol-1.yml
    python3 test/check.py dist/vol-2-fake.html \
        --manifest test/fixtures/fake-vol-2/volume.yml \
        --content test/fixtures/fake-vol-2/content

It re-reads the same sources with the same loader, so the check is on the
output file, not on the builder's own memory of what it did:

  * every leaf is present, numbered in order, and the count matches the plan
  * every line of every poem appears in the file, escaped the way the builder
    escapes it
  * no external request: no <link>, no <script src>, no url() that is not a
    data: URI, no http(s) reference outside the GitHub edit link
  * the house rules are in the CSS: container queries, no justify, no hyphens
"""

from __future__ import annotations

import argparse
import html
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "template"))

from poetrypress import load_volume, geometry_from, plan_volume  # noqa: E402

LEAF = re.compile(r'<section class="leaf ([a-z]+)([^"]*)"', re.I)
SECTION = re.compile(r"<section\b")
URL = re.compile(r"https?://[^\s\"'<>)]+")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("html")
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--content", default=None)
    ap.add_argument("--expect-leaves", type=int, default=None)
    args = ap.parse_args(argv)

    text = open(args.html, encoding="utf-8").read()
    manifest, pieces, _w = load_volume(args.manifest, args.content)
    geom = geometry_from(manifest)
    plan, _notes = plan_volume(pieces, geom)

    fails, notes = [], []

    # ---- leaves ---------------------------------------------------------
    n_sections = len(SECTION.findall(text))
    ids = re.findall(r'id="leaf-(\d+)"', text)
    blanks = len(re.findall(r'class="leaf [a-z]+ blank"', text))
    expects = args.expect_leaves if args.expect_leaves is not None else len(plan)
    notes.append("leaves: %d sections, %d planned, %d blank (planned %d)"
                 % (n_sections, expects, blanks,
                    sum(1 for i in plan if i["kind"] == "blank")))
    if n_sections != expects:
        fails.append("leaf count %d != planned %d" % (n_sections, expects))
    if ids != [str(i + 1) for i in range(expects)]:
        fails.append("leaf ids are not 1..%d in order" % expects)
    if blanks != sum(1 for i in plan if i["kind"] == "blank"):
        fails.append("blank leaf count differs from the plan")

    # ---- recto/verso, and the leaf that shows before the script runs ----
    sides = re.findall(r'class="leaf (recto|verso)', text)
    want = ["recto" if i % 2 == 0 else "verso" for i in range(expects)]
    if sides != want:
        fails.append("leaves do not alternate recto/verso from the first leaf")
    if text.count(" on pos-r") + text.count(" on pos-l") != 1:
        fails.append("exactly one leaf should be visible without javascript")
    if 'class="leaf recto front on pos-r"' not in text:
        fails.append("the title leaf is not the leaf shown at rest")
    if text.count('data-leaf="') != len(pieces):
        fails.append("contents strip has %d entries for %d pieces"
                     % (text.count('data-leaf="'), len(pieces)))

    # ---- miniatures: blank facing leaf, never two across the fold -------
    def mini(it):
        return it["kind"] == "poem" and sum(len(s) for s in it["stanzas"]) <= 4

    minis = [i for i, it in enumerate(plan) if mini(it)]
    # a spread is (verso, recto) = (odd index, the even one after it); a recto
    # faces the verso on its left, a verso the recto on its right
    for i in minis:
        partner = i - 1 if i % 2 == 0 else i + 1
        if 0 <= partner < len(plan) and plan[partner]["kind"] != "blank":
            fails.append("miniature %s has no blank facing leaf"
                         % plan[i]["piece"]["id"])
    for a in range(1, len(plan) - 1, 2):
        if mini(plan[a]) and mini(plan[a + 1]):
            fails.append("two miniatures face each other at leaves %d-%d"
                         % (a + 1, a + 2))
    notes.append("miniatures: %d, each facing a blank leaf" % len(minis))

    # ---- every poem's text ---------------------------------------------
    missing, lines_checked = [], 0
    for p in pieces:
        if 'data-piece="%s"' % html.escape(p["id"], quote=True) not in text:
            missing.append(p["id"] + " (no leaf)")
        for line in p["lines"]:
            needle = html.escape(line.strip())
            if not needle:
                continue
            lines_checked += 1
            if needle not in text:
                missing.append("%s: %r" % (p["id"], line[:60]))
    notes.append("text: %d poems, %d lines checked, %d missing"
                 % (len(pieces), lines_checked, len(missing)))
    if missing:
        fails.append("missing text: %s" % "; ".join(missing[:6]))

    # ---- self-contained ------------------------------------------------
    if re.search(r"<link\b", text, re.I):
        fails.append("<link> present: the file must carry its own CSS")
    if re.search(r"<script[^>]*\bsrc=", text, re.I):
        fails.append("<script src> present: the file must carry its own JS")
    if re.search(r"<img\b", text, re.I):
        fails.append("<img> present: no external images allowed")
    bad_urls = [u for u in URL.findall(text) if "github.com" not in u]
    if bad_urls:
        fails.append("external references: %s" % sorted(set(bad_urls))[:4])
    for m in re.finditer(r"url\(\s*(['\"]?)(.*?)\1\s*\)", text):
        if not m.group(2).startswith("data:"):
            fails.append("url(%s) is not inline" % m.group(2)[:40])
    faces = len(re.findall(r"@font-face", text))
    inline = len(re.findall(r"src:url\(data:font/[a-z0-9]+;base64,", text))
    notes.append("fonts: %d @font-face, %d inlined base64" % (faces, inline))
    if faces and inline != faces:
        fails.append("%d of %d faces are not inlined" % (faces - inline, faces))
    if not inline:
        notes.append("fonts: none inlined (no fonts/ dir supplied)")

    # ---- house rules ---------------------------------------------------
    rules = {
        "container-type:size": "leaves are sized by container queries",
        "hyphens:none": "no hyphenation",
        "text-align:left": "flush left",
        "data-mode": "single/spread switch",
        "id=\"toc\"": "contents strip",
        "id=\"prev\"": "prev button",
        "id=\"next\"": "next button",
    }
    for needle, why in rules.items():
        if needle not in text:
            fails.append("missing %s (%s)" % (needle, why))
    if re.search(r"text-align:\s*justify", text):
        fails.append("text-align:justify present: poems are ragged right")
    if re.search(r"\bhyphenate-character", text) is None:
        notes.append("no hyphenate-character override (harmless)")

    head = text[:text.find("<body")] if "<body" in text else text
    notes.append("title: %s" % (re.search(r"<title>(.*?)</title>", head, re.S)
                                and re.search(r"<title>(.*?)</title>", head, re.S).group(1)))
    notes.append("size: %.1f kB, %d chars" % (len(text) / 1024.0, len(text)))

    for n in notes:
        print("  %s" % n)
    if fails:
        print("FAIL")
        for f in fails:
            print("  - %s" % f)
        return 1
    print("PASS  %s" % args.html)
    return 0


if __name__ == "__main__":
    sys.exit(main())
