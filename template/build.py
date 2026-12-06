#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the readers.

    python3 template/build.py --all
    python3 template/build.py --volume volumes/vol-1.yml -o /tmp/vol-1.html
    python3 template/build.py --volume test/fixtures/fake-vol-2/volume.yml \
        --content test/fixtures/fake-vol-2/content -o /tmp/fake.html

`--all` reads every manifest in volumes/, writes docs/<id>/index.html and then
docs/index.html, which is what GitHub Pages serves. One volume in, one
self-contained file out: no network, no browser, no PDF.
"""

from __future__ import annotations

import argparse
import glob
import html
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from poetrypress import build_volume  # noqa: E402
from poetrypress.typography import num  # noqa: E402

REPO = "bradleycr/poems"
BRANCH = "main"


def edit_base(manifest):
    repo = manifest.get("repo") or REPO
    branch = manifest.get("branch") or BRANCH
    return "https://github.com/%s/edit/%s/" % (repo, branch)


def rel(path):
    try:
        return os.path.relpath(path, ROOT)
    except ValueError:
        return path


def landing(reports, out_path, repo=REPO):
    rows = []
    for r in sorted(reports, key=lambda x: (x["status"] != "published",
                                            x["id"] == "drafts", x["id"])):
        status = "" if r["status"] == "published" else \
            '<span class="st">%s</span>' % html.escape(r["status"])
        rows.append(
            '<li><a href="%s/">'
            '<span class="t">%s</span>%s'
            '<span class="m">%d pieces &middot; %d leaves &middot; %s &times; %s mm'
            '</span></a></li>'
            % (html.escape(r["id"]), html.escape(r["title"]), status,
               r["pieces"], r["leaves"], num(r["geom"].W), num(r["geom"].H)))
    body = "\n".join(rows)
    doc = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>poems</title>
<meta name="generator" content="poetrypress">
<style>
:root{--room:#141110;--paper:#f4efe4;--dim:#a4977f;--rust:#9c4a2f}
html,body{margin:0;height:100%;background:var(--room);color:var(--paper);
font-family:'EB Garamond',Garamond,'Iowan Old Style',Palatino,Georgia,serif;
-webkit-font-smoothing:antialiased}
main{max-width:34rem;margin:0 auto;padding:14vh 1.5rem 12vh}
h1{font-weight:400;font-style:italic;font-size:clamp(1.6rem,6vw,2.4rem);
margin:0 0 .2em;letter-spacing:-.01em}
.sub{color:var(--dim);font-size:.85rem;letter-spacing:.18em;text-transform:uppercase;
margin-bottom:3.2rem}
ul{list-style:none;margin:0;padding:0}
li+li{border-top:1px solid #2a221b}
a{display:block;padding:1.5rem 0;text-decoration:none;color:inherit}
a:hover .t{color:var(--rust)}
.t{display:block;font-size:1.35rem;font-style:italic}
.m{display:block;margin-top:.35rem;color:var(--dim);font-size:.78rem;
letter-spacing:.09em;font-variant-numeric:oldstyle-nums}
.st{display:inline-block;margin-left:.6em;font-style:normal;font-size:.6rem;
letter-spacing:.16em;text-transform:uppercase;color:var(--dim);
border:1px solid #3a2f25;padding:.2em .5em;border-radius:2px;vertical-align:.25em}
footer{margin-top:4rem;color:var(--dim);font-size:.75rem;letter-spacing:.06em}
footer a{display:inline;padding:0;color:var(--dim);text-decoration:underline}
</style>
</head>
<body>
<main>
<h1>poems</h1>
<div class="sub">Bradley Royes</div>
<ul>
__ROWS__
</ul>
<footer>Built from the manuscript by <code>template/build.py</code>.
<a href="https://github.com/__REPO__/edit/__BRANCH__/content/">Edit the source</a>.</footer>
</main>
</body>
</html>
"""
    doc = (doc.replace("__ROWS__", body)
              .replace("__REPO__", html.escape(repo))
              .replace("__BRANCH__", html.escape(BRANCH)))
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(doc)
    return out_path


def summarise(r):
    g = r["geom"]
    return {
        "id": r["id"],
        "title": r["title"],
        "status": r.get("status", "published"),
        "out": rel(r["out"]),
        "bytes": r["bytes"],
        "pieces": r["pieces"],
        "leaves": r["leaves"],
        "blank_leaves": r["blank_leaves"],
        "two_leaf_poems": r["two_leaf_poems"],
        "fonts": r["fonts"],
        "trim": "%sx%s" % (num(g.W), num(g.H)),
        "body_pt": num(g.body),
        "lead_pt": num(g.lead),
        "measure": g.measure,
        "warnings": r["warnings"],
        "notes": r["notes"],
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build the readers.")
    ap.add_argument("--all", action="store_true",
                    help="build every volumes/*.yml into docs/")
    ap.add_argument("--volume", action="append", default=[],
                    help="one manifest (repeatable)")
    ap.add_argument("--content", default=None,
                    help="content folder, if not content/<id>/")
    ap.add_argument("-o", "--out", default=None,
                    help="output file (with a single --volume)")
    ap.add_argument("--fonts", default=os.path.join(ROOT, "fonts"))
    ap.add_argument("--no-subset", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    manifests = list(args.volume)
    if args.all:
        manifests += sorted(glob.glob(os.path.join(ROOT, "volumes", "*.yml")))
        manifests += sorted(glob.glob(os.path.join(ROOT, "volumes", "*.yaml")))
    if not manifests:
        ap.error("nothing to build: pass --all or --volume")

    if args.out and len(manifests) > 1:
        ap.error("-o takes one volume; use --all for the site")

    reports = []
    for path in manifests:
        path = path if os.path.isabs(path) else os.path.join(ROOT, path)
        if args.out:
            out = args.out
        else:
            from poetrypress.formats import load_manifest
            mid = load_manifest(path).get("id") or \
                os.path.splitext(os.path.basename(path))[0]
            out = os.path.join(ROOT, "docs", mid, "index.html")
        manifest = None
        try:
            from poetrypress.formats import load_manifest
            manifest = load_manifest(path)
        except Exception:
            manifest = {}
        report = build_volume(path, out, fonts_dir=args.fonts,
                              subset=not args.no_subset,
                              content_dir=args.content,
                              edit_base=edit_base(manifest))
        reports.append(report)

    if args.all and not args.out:
        index = os.path.join(ROOT, "docs", "index.html")
        landing(reports, index)
        reports.append({"landing": rel(index)})

    if args.json:
        print(json.dumps([summarise(r) if "geom" in r else r
                          for r in reports], indent=2, ensure_ascii=False))
        return 0

    for r in reports:
        if "landing" in r:
            print("landing  %s" % r["landing"])
            continue
        print("%-8s %-28s %2d pieces  %2d leaves  %2d blank  %s  %s"
              % (r["id"], r["title"], r["pieces"], r["leaves"],
                 r["blank_leaves"], r["trim"] if "trim" in r else
                 "%sx%s mm" % (num(r["geom"].W), num(r["geom"].H)),
                 "%.1f kB" % (r["bytes"] / 1024.0)))
        for w in r["notes"]:
            print("         note: %s" % w)
        for w in r["warnings"]:
            print("         warn: %s" % w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
