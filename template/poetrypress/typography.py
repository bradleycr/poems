# -*- coding: utf-8 -*-
"""All the page geometry, derived from the volume's trim.

Nothing here knows about A6. The manifest says `trim: 140x216` (or a mapping,
or `105x148mm`) and every margin, type size, leading and measure falls out of
that one number by ratio. The ratios are the ones the first book was set with,
so a 105 x 148 trim reproduces that setting exactly:

    inner .1619 W   outer .1238 W   top .1429 W   bottom .1619 W
    body  9.4 pt at H 148 (scales with sqrt of the trim height)
    lead  13.4 pt (1.426 body)      title 10.2 pt    title_gap 11.0 pt
    stanza gap 6.6 pt               folio 7.4 pt     folio 9.5 pt above the tail
    measure 46 characters at 105 mm of trim width and 9.4 pt of type

Any of them can be overridden per volume with a plain key in the manifest.

Everything is measured in millimetres here and turned into cqw by the
stylesheet, so the same HTML sets any trim and rescales inside an iframe.
"""

from __future__ import annotations

import math
import re

__all__ = ["UNIT_MM", "BASE", "DEFAULTS", "Geometry", "geometry_from", "num",
           "parse_trim", "available_height", "count_lines", "block_height",
           "fit_lead", "split_pages", "rendered"]

UNIT_MM = {"mm": 1.0, "cm": 10.0, "in": 25.4, "pt": 25.4 / 72.0, "px": 25.4 / 96.0}

BASE = {"W": 105.0, "H": 148.0, "body": 9.4, "lead": 13.4}

#: ratios of the trim width, kept as the record of how the first book was set
DEFAULTS = {
    "inner": 0.1619,
    "outer": 0.1238,
    "top": 0.1429,
    "bottom": 0.1619,
    "lead_ratio": 13.4 / 9.4,
    "title_ratio": 10.2 / 9.4,
    "title_gap_ratio": 11.0 / 13.4,
    "stanza_gap_ratio": 6.6 / 13.4,
    "folio_ratio": 7.4 / 9.4,
    "folio_baseline_ratio": 9.5 / 148.0,
    "measure_chars": 46.0,
    "measure_width": 75.0,      # text width in mm at the 105 mm trim
    "miniature_max": 4,
}

OVERRIOABLE = ("inner", "outer", "top", "bottom", "body", "lead", "title",
               "title_gap", "stanza_gap", "folio", "folio_baseline", "measure")


def num(x):
    """A dimension, trimmed of trailing zeros, never '-0'."""
    s = "%.4f" % float(x)
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


_TRIM = re.compile(r"^\s*([\d.]+)\s*(?:mm|cm|in|pt|px)?\s*[x\u00d7]\s*([\d.]+)"
                   r"\s*(mm|cm|in|pt|px)?\s*$", re.I)


def parse_trim(value):
    """'140x216' / '105x148mm' / {'width':140,'height':216,'unit':'mm'} -> (W, H, unit)."""
    if isinstance(value, dict):
        w = value.get("width", value.get("w"))
        h = value.get("height", value.get("h"))
        unit = str(value.get("unit", "mm")).lower()
        if w is None or h is None:
            raise ValueError("trim mapping needs width and height")
        k = UNIT_MM.get(unit)
        if k is None:
            raise ValueError("unknown unit in trim: %r" % unit)
        return float(w) * k, float(h) * k, "mm"
    m = _TRIM.match(str(value))
    if not m:
        raise ValueError("cannot read trim %r; write it as 140x216 (mm assumed)"
                         % (value,))
    unit = (m.group(3) or "mm").lower()
    k = UNIT_MM[unit]
    return float(m.group(1)) * k, float(m.group(2)) * k, "mm"


class Geometry(object):
    """Every dimension on a leaf, in millimetres (or pt for type)."""

    FIELDS = ("W", "H", "inner", "outer", "top", "bottom", "body", "lead",
              "title", "title_gap", "stanza_gap", "folio", "folio_baseline",
              "measure", "miniature_max")

    def __init__(self, **kw):
        for f in self.FIELDS:
            setattr(self, f, kw[f])
        self.unit = "mm"

    @property
    def text_width(self):
        return self.W - self.inner - self.outer

    @property
    def text_height(self):
        return self.H - self.top - self.bottom

    def css_vars(self):
        """The `:root` block. The trim is the aspect ratio; everything else is
        a percentage of the leaf width, so the page rescales with the iframe."""
        W = self.W
        mm = lambda x: num(x / W * 100.0)
        pt = lambda x: num(x * 25.4 / 72.0 / W * 100.0)
        v = [("--pw", num(W)), ("--ph", num(self.H)),
             ("--inner", mm(self.inner)), ("--outer", mm(self.outer)),
             ("--top", mm(self.top)), ("--bot", mm(self.bottom)),
             ("--body", pt(self.body)), ("--lead", pt(self.lead)),
             ("--title", pt(self.title)), ("--title-gap", pt(self.title_gap)),
             ("--stanza-gap", pt(self.stanza_gap)),
             ("--folio", pt(self.folio)),
             ("--folio-baseline", mm(self.folio_baseline)),
             ("--measure", num(self.measure))]
        return ";".join("%s:%s" % (k, x) for k, x in v)

    def ratios(self):
        return {f: getattr(self, f) for f in self.FIELDS}

    def __repr__(self):
        return ("Geometry(%.1fx%.1f mm, body %.2f/%.2f pt, measure %d)"
                % (self.W, self.H, self.body, self.lead, self.measure))


def _override(manifest, key, default):
    """A volume may override any dimension with a plain key, or a nested map."""
    for scope in ("type", "margins", "page"):
        sub = manifest.get(scope)
        if isinstance(sub, dict) and sub.get(key) is not None:
            try:
                return float(sub[key])
            except (TypeError, ValueError):
                pass
    val = manifest.get(key)
    if val is None:
        return default
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def geometry_from(manifest, warnings=None):
    """Build a Geometry from a volume manifest. Trim is the only input needed."""
    warnings = warnings if warnings is not None else []
    W, H, _unit = parse_trim(manifest.get("trim", "140x216"))

    body = _override(manifest, "body", None)
    if body is None or body <= 0:
        body = BASE["body"] * math.sqrt(H / BASE["H"])
    lead = _override(manifest, "lead", body * DEFAULTS["lead_ratio"])
    title = _override(manifest, "title", body * DEFAULTS["title_ratio"])
    title_gap = _override(manifest, "title_gap", lead * DEFAULTS["title_gap_ratio"])
    stanza_gap = _override(manifest, "stanza_gap", lead * DEFAULTS["stanza_gap_ratio"])
    folio = _override(manifest, "folio", body * DEFAULTS["folio_ratio"])
    folio_baseline = _override(manifest, "folio_baseline",
                               H * DEFAULTS["folio_baseline_ratio"])

    inner = _override(manifest, "inner", DEFAULTS["inner"] * W)
    outer = _override(manifest, "outer", DEFAULTS["outer"] * W)
    top = _override(manifest, "top", DEFAULTS["top"] * W)
    bottom = _override(manifest, "bottom", DEFAULTS["bottom"] * W)

    text_w = W - inner - outer
    chars_per_mm = DEFAULTS["measure_chars"] / DEFAULTS["measure_width"] * BASE["body"]
    measure = _override(manifest, "measure", None)
    if measure is None or measure <= 0:
        # characters that fit one line at this trim and this type size
        measure = int(round(chars_per_mm * text_w / body))
    measure = max(20, int(measure))

    mini = manifest.get("miniature_max", DEFAULTS["miniature_max"])
    try:
        mini = int(mini)
    except (TypeError, ValueError):
        mini = DEFAULTS["miniature_max"]

    geom = Geometry(W=W, H=H, inner=inner, outer=outer, top=top, bottom=bottom,
                    body=body, lead=lead, title=title, title_gap=title_gap,
                    stanza_gap=stanza_gap, folio=folio,
                    folio_baseline=folio_baseline, measure=measure,
                    miniature_max=mini)

    if geom.text_width <= 10 or geom.text_height <= 10:
        raise ValueError("margins leave no text block: %.1fx%.1f mm on a %.1fx%.1f "
                         "trim" % (geom.text_width, geom.text_height, W, H))
    return geom


def available_height(geom, reserved=0.0):
    return (geom.text_height - reserved) * 72.0 / 25.4


def count_lines(piece, geom):
    """Rendered lines, counting the wrap of over-long verse lines."""
    n = 0
    for i, stanza in enumerate(piece["stanzas"]):
        if i:
            n += 0
        for line in stanza:
            n += max(1, int(math.ceil(len(line) / float(geom.measure))))
    return n


def block_height(piece, geom, lead=None):
    """Height of a piece on a leaf, in points, heading included."""
    lead = geom.lead if lead is None else lead
    h = 0.0
    if piece.get("heading"):
        h += geom.title_gap
    for i, stanza in enumerate(piece["stanzas"]):
        if i:
            h += geom.stanza_gap
        for line in stanza:
            h += lead * max(1, int(math.ceil(len(line) / float(geom.measure))))
    return h


def fit_lead(piece, geom, lead=None, floor=0.86):
    """Tighten one piece's leading so it fits its leaf. Never below `floor`."""
    lead = geom.lead if lead is None else lead
    avail = available_height(geom)
    if block_height(piece, geom, lead) <= avail:
        return lead
    tight = lead * floor
    if block_height(piece, geom, tight) <= avail:
        lo, hi = tight, lead
        for _ in range(24):
            mid = (lo + hi) / 2
            if block_height(piece, geom, mid) <= avail:
                lo = mid
            else:
                hi = mid
        return round(lo, 3)
    return tight


def rendered(piece, geom, lead=None):
    """What a leaf needs to know about one piece."""
    lead = geom.lead if lead is None else lead
    return {
        "lead": lead,
        "height": block_height(piece, geom, lead),
        "lines": count_lines(piece, geom),
        "heading": bool(piece.get("heading")),
    }


def split_pages(piece, geom):
    """Balance a long piece over two leaves.

    Returns ``(chunks, how)`` where chunks are two halves, each a list of
    stanzas (a list of lines), and ``how`` says where the break fell
    ("stanza 5" or "line 24"). The split is the one whose two halves are
    closest in height — never "fill the first leaf and pour the rest over".
    Returns None when one leaf is enough, or when the piece will not sit in
    two leaves at all.
    """
    stanzas = piece["stanzas"]
    avail = available_height(geom)

    # a piece may name its own break — `break_after: 11` cuts after the
    # eleventh stanza — both when it is too tall and when it fits but the two
    # halves are wanted (a poem that runs across a spread)
    forced = piece.get("break_after")
    if isinstance(forced, int) and 0 < forced < len(stanzas):
        first = stanzas[:forced]
        second = stanzas[forced:]
        h1 = block_height({"heading": piece.get("heading"), "stanzas": first}, geom)
        h2 = block_height({"heading": False, "stanzas": second}, geom)
        if h1 <= avail and h2 <= avail:
            return [first, second], "stanza %d (set)" % forced

    if block_height(piece, geom) <= avail:
        return None

    best = None
    for cut in range(1, len(stanzas)):
        first = [stanzas[i] for i in range(cut)]
        second = [stanzas[i] for i in range(cut, len(stanzas))]
        h1 = block_height({"heading": piece.get("heading"), "stanzas": first}, geom)
        h2 = block_height({"heading": False, "stanzas": second}, geom)
        if h1 > avail * 1.001 or h2 > avail * 1.001:
            continue
        score = abs(h1 - h2)
        if best is None or score < best[0]:
            best = (score, first, second, "stanza %d" % cut)
    if best is not None:
        return [best[1], best[2]], best[3]

    # no stanza boundary leaves both halves fitting: one stanza holds the
    # whole poem, so break on a line, as near the middle as the leaf allows
    lines = [line for stanza in stanzas for line in stanza]
    for k in sorted(range(1, len(lines)), key=lambda n: abs(n - len(lines) / 2.0)):
        first, second = [lines[:k]], [lines[k:]]
        h1 = block_height({"heading": piece.get("heading"), "stanzas": first}, geom)
        h2 = block_height({"heading": False, "stanzas": second}, geom)
        if h1 <= avail and h2 <= avail:
            return [first, second], "line %d" % k
    return None
