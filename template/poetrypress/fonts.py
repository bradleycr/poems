# -*- coding: utf-8 -*-
"""Font embedding: subset to the glyphs the volume sets, then base64 inline.

The volume must not make a single network request, so every face is a data:
URI. Missing face files are not an error: the stylesheet simply falls back to
the serif stack, which keeps a fresh checkout buildable without licensed
binaries in the repository.

WOFF2 is used when brotli is installed (it is in the Actions workflow) because
the reader is an iframe on someone else's page and 50 kB is 50 kB; TTF is the
fallback so the build never depends on an optional codec.
"""

from __future__ import annotations

import base64
import io
import os

CUTS = [("EBG-Regular.ttf", "normal", 400),
        ("EBG-Italic.ttf", "italic", 400),
        ("EBG-SemiBold.ttf", "normal", 600)]

def _formats():
    """woff2 first, ttf when the brotli codec is not installed."""
    try:
        import brotli  # noqa: F401
    except Exception:
        return (("font/ttf", "truetype", None),)
    return (("font/woff2", "woff2", "woff2"), ("font/ttf", "truetype", None))


def _subset(path, text):
    """Return (bytes, mime, format) for a subset of `path`."""
    from fontTools import subset as ftsubset
    opts = ftsubset.Options()
    opts.layout_features = ["kern", "liga", "clig", "calt", "dlig", "smcp",
                            "c2sc", "onum", "lnum", "tnum", "pnum", "salt"]
    opts.name_IDs = ["*"]
    opts.notdef_outline = True
    opts.recalc_bounds = True
    font = ftsubset.load_font(path, opts)
    cut = ftsubset.Subsetter(options=opts)
    cut.populate(text=text)
    cut.subset(font)
    last = None
    for mime, fmt, flavor in _formats():
        try:
            font.flavor = flavor
            buf = io.BytesIO()
            font.save(buf)
            return buf.getvalue(), mime, fmt
        except Exception as exc:                  # no brotli, or an old fontTools
            last = exc
    raise RuntimeError("could not serialize the subset: %s" % last)


def embed(path, text=None, subset=True):
    """Return (base64, mime, format) for one face, subset when asked."""
    if subset and text:
        try:
            data, mime, fmt = _subset(path, text)
            return base64.b64encode(data).decode(), mime, fmt
        except Exception:
            pass                                  # fall through to the whole file
    return base64.b64encode(open(path, "rb").read()).decode(), "font/ttf", "truetype"


def b64(path, text=None):
    return embed(path, text)[0]


def font_faces(fonts_dir, glyphs, warnings=None, subset=True):
    """Return (css, used) for every face present in `fonts_dir`."""
    warnings = warnings if warnings is not None else []
    if not fonts_dir or not os.path.isdir(fonts_dir):
        warnings.append("no fonts directory: falling back to the system serif")
        return "", []
    out, used = [], []
    for filename, style, weight in CUTS:
        path = os.path.join(fonts_dir, filename)
        if not os.path.exists(path):
            continue
        try:
            data, mime, fmt = embed(path, glyphs, subset)
        except Exception as exc:                       # pragma: no cover
            warnings.append("could not embed %s: %s" % (filename, exc))
            continue
        out.append(
            "@font-face{font-family:'EB Garamond';font-style:%s;font-weight:%d;"
            "font-display:block;src:url(data:%s;base64,%s) format('%s')}"
            % (style, weight, mime, data, fmt))
        used.append(filename)
    if not used:
        warnings.append("no faces found in %s: falling back to the system serif"
                        % fonts_dir)
    return "\n".join(out), used
