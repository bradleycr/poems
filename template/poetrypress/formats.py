# -*- coding: utf-8 -*-
"""The content loader: a folder of poem files plus one volume manifest.

A volume is a folder. One file per poem, plain markdown, nothing else:

    content/vol-1/07-rules-bend.md

        ---
        title: "rules bend"
        slug: rules-bend
        ---

        rules bend
        rulers break

The two formats in the corpus
-----------------------------
1. TITLED — `title: "..."` in the frontmatter. The title is set as a heading
   when it is not simply the poem's own opening line.
2. UNTITLED — `title:` empty, or no `title` key at all (often `untitled: true`
   with only a `slug`). Set on the optical centre, no heading, and listed in
   the contents by its opening line in italic.

Other frontmatter keys (`source`, `status`, `why`, `slug`) are kept but do not
change the setting, except `heading: true|false`, which overrides the rule
below.

A title that repeats the opening line is a filing title, not a heading
--------------------------------------------------------------------
`title: "rules bend"` over a body that also begins "rules bend" is one poem
whose first line happens to name it. Setting both would print the line twice,
so the heading is suppressed and the line is set as the poem's first line —
which is how these pieces were set before they were given titles. Write
`heading: true` in the frontmatter to force a heading anyway.

Line semantics
--------------
Blank line = stanza break. Consecutive non-blank lines are verse lines of one
stanza. Leading indentation is kept, trailing whitespace is not. No line is
re-wrapped, re-punctuated or re-cased; a long line wraps on the page, ragged
right, with a hanging indent, and is never hyphenated.

Order is the order of the filenames. `01-` before `02-`. Nothing else in a
filename matters.
"""

from __future__ import annotations

import glob
import json
import os
import re

__all__ = ["load_volume", "load_manifest", "parse_poem_file", "parse_stanzas",
           "parse_yaml", "split_frontmatter", "slug"]

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# --------------------------------------------------------------- small YAML

def _scalar(text):
    """A YAML-ish scalar: quoted string, bool, int/float, inline list, else str."""
    s = text.strip()
    if s == "":
        return None
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "'\"":
        body = s[1:-1]
        if s[0] == '"':
            body = (body.replace('\\"', '"').replace("\\n", "\n")
                        .replace("\\t", "\t").replace("\\\\", "\\"))
        else:
            body = body.replace("''", "'")
        return body
    low = s.lower()
    if low in ("true", "yes"):
        return True
    if low in ("false", "no"):
        return False
    if low in ("null", "~", "none"):
        return None
    if s.startswith("[") and s.endswith("]"):
        inner = s[1:-1].strip()
        return [_scalar(p) for p in inner.split(",")] if inner else []
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    if re.fullmatch(r"-?\d+\.\d+", s):
        return float(s)
    return s


FOLDED = (">", "|", ">-", "|-", ">+", "|+")


def _clean_lines(text):
    out = []
    for raw in text.splitlines():
        if not raw.strip():
            continue
        stripped = raw.strip()
        if stripped.startswith("#"):
            continue
        out.append((len(raw) - len(raw.lstrip(" ")), stripped))
    return out


_MAP_KEY = re.compile(r"^([A-Za-z_][\w.-]*)\s*:(?:\s+(.*))?$")


def _block(lines, i, indent):
    if i < len(lines) and lines[i][1].startswith("- "):
        return _list(lines, i, indent)
    return _map(lines, i, indent)


def _map(lines, i, indent):
    out = {}
    while i < len(lines) and lines[i][0] == indent and not lines[i][1].startswith("- "):
        m = _MAP_KEY.match(lines[i][1])
        if not m:
            raise ValueError("cannot parse manifest line: %r" % lines[i][1])
        key, rest = m.group(1), (m.group(2) or "").strip()
        i += 1
        if rest and rest in FOLDED:
            # folded (>) or literal (|) block: every deeper line belongs to it
            parts = []
            while i < len(lines) and lines[i][0] > indent:
                parts.append(lines[i][1])
                i += 1
            out[key] = (" " if rest.startswith(">") else "\n").join(parts)
        elif rest == "":
            if i < len(lines) and lines[i][0] > indent:
                out[key], i = _block(lines, i, lines[i][0])
            else:
                out[key] = None
        else:
            out[key] = _scalar(rest)
    return out, i


def _list(lines, i, indent):
    out = []
    while i < len(lines) and lines[i][0] == indent and lines[i][1].startswith("- "):
        rest = lines[i][1][2:].strip()
        i += 1
        m = _MAP_KEY.match(rest)
        if m:
            item = {m.group(1): _scalar(m.group(2) or "")}
            while i < len(lines) and lines[i][0] > indent:
                m2 = _MAP_KEY.match(lines[i][1])
                if not m2:
                    raise ValueError("cannot parse list item line: %r" % lines[i][1])
                item[m2.group(1)] = _scalar(m2.group(2) or "")
                i += 1
            out.append(item)
        else:
            out.append(_scalar(rest))
    return out, i


def parse_yaml(text):
    """Parse the YAML subset the manifests use. Returns dict/list/None."""
    lines = _clean_lines(text)
    if not lines:
        return {}
    value, i = _block(lines, 0, lines[0][0])
    if i != len(lines):
        raise ValueError("trailing manifest content at line %d: %r"
                         % (i, lines[i][1]))
    return value


# --------------------------------------------------------------- frontmatter

def split_frontmatter(text):
    """(metadata, body, had_frontmatter). A file must open with '---'."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if not text.startswith("---"):
        return {}, text, False
    lines = text.split("\n")
    if lines[0].strip() != "---":
        return {}, text, False
    for j in range(1, len(lines)):
        if lines[j].strip() == "---":
            raw = "\n".join(lines[1:j])
            try:
                meta = parse_yaml(raw) or {}
            except ValueError as exc:
                raise ValueError("unclosed or malformed frontmatter: %s" % exc)
            if not isinstance(meta, dict):
                raise ValueError("frontmatter is not a mapping")
            return meta, "\n".join(lines[j + 1:]), True
    raise ValueError("frontmatter opened with '---' but never closed")


# ------------------------------------------------------------------- stanzas

def parse_stanzas(lines):
    """Blank line = stanza break; everything else is a verse line, verbatim."""
    stanzas, cur = [], []
    for line in lines:
        if not line.strip():
            if cur:
                stanzas.append(cur)
                cur = []
            continue
        cur.append(line.rstrip())
    if cur:
        stanzas.append(cur)
    return stanzas


# --------------------------------------------------------------------- poems

def slug(text):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s or "piece"


_QUOTES = {"\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"'}


def _norm(text):
    for a, b in _QUOTES.items():
        text = text.replace(a, b)
    text = re.sub(r"\s+", " ", text).strip()
    return text.rstrip(".").strip().lower()


def _first_line(lines):
    for line in lines:
        if line.strip():
            return line
    return ""


def parse_poem_file(path, warnings=None):
    """Read one poem file. Returns a piece dict."""
    warnings = warnings if warnings is not None else []
    with open(path, encoding="utf-8-sig") as fh:
        text = fh.read()
    meta, body, had_fm = split_frontmatter(text)
    lines = body.split("\n")

    heading = None
    probe = next((k for k, l in enumerate(lines) if l.strip()), None)
    if probe is not None:
        m = re.match(r"^#{1,2}\s+(.+?)\s*$", lines[probe])
        if m:
            heading = m.group(1)
            lines = lines[:probe] + lines[probe + 1:]

    stanzas = parse_stanzas(lines)
    if not stanzas:
        raise ValueError("%s: no poem text found" % os.path.basename(path))

    raw_title = meta.get("title")
    title = str(raw_title).strip() if raw_title not in (None, "") else None
    if meta.get("untitled") is True:
        title = None
    if title is None and heading:
        title = heading.strip()

    opening = _first_line(stanzas[0])
    filing = bool(title) and _norm(title) == _norm(opening)
    show = bool(title) and not filing
    override = meta.get("heading")
    if override is True:
        show = bool(title) or bool(heading)
    elif override is False:
        show = False

    stem = os.path.splitext(os.path.basename(path))[0]
    pid = meta.get("slug") or stem
    pid = str(pid).strip() or stem
    pid = re.sub(r"^\d+[-_]", "", pid)      # the numeric prefix only sorts

    if not had_fm:
        warnings.append("%s: no frontmatter, set as untitled" % stem)

    return {
        "id": pid,
        "file": os.path.basename(path),
        "title": title,
        "heading": show,
        "filing_title": filing,
        "untitled": title is None,
        "label": title or opening,
        "stanzas": stanzas,
        "lines": [l for st in stanzas for l in st],
        "status": meta.get("status"),
        "source": meta.get("source"),
        "break_after": meta.get("break_after"),
        "dialect": "frontmatter" if had_fm else "bare",
    }


# ------------------------------------------------------------------- volumes

def load_manifest(path):
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    ext = os.path.splitext(path)[1].lower()
    if ext == ".json":
        data = json.loads(text)
    elif ext in (".yaml", ".yml"):
        try:
            import yaml  # type: ignore
            try:
                data = yaml.safe_load(text)
            except Exception:
                data = parse_yaml(text)
        except ImportError:
            data = parse_yaml(text)
    else:
        raise ValueError("manifest must be .json, .yaml or .yml: %s" % path)
    if not isinstance(data, dict):
        raise ValueError("%s: manifest is not a mapping" % path)
    return data


def load_volume(manifest_path, content_dir=None):
    """Manifest + folder -> (manifest, [pieces], warnings), in filename order."""
    manifest = load_manifest(manifest_path)
    if "id" not in manifest:
        manifest["id"] = os.path.splitext(os.path.basename(manifest_path))[0]
    if "title" not in manifest:
        raise ValueError("%s: manifest has no title" % manifest_path)

    folder = content_dir or os.path.join(ROOT, "content", str(manifest["id"]))
    if not os.path.isdir(folder):
        raise FileNotFoundError("no content folder for %s: %s"
                                % (manifest["id"], folder))
    files = sorted(glob.glob(os.path.join(folder, "*.md")))
    if not files:
        raise ValueError("%s: no .md files in %s" % (manifest["id"], folder))

    warnings = []
    pieces, seen = [], set()
    for path in files:
        piece = parse_poem_file(path, warnings)
        piece["relpath"] = os.path.relpath(path, ROOT).replace(os.sep, "/")
        if piece["id"] in seen:
            warnings.append("%s: duplicate slug, id made unique" % piece["id"])
            piece["id"] = "%s-%s" % (piece["id"], piece["file"][:2])
        seen.add(piece["id"])
        pieces.append(piece)

    manifest.setdefault("status", "published")
    manifest.setdefault("trim", "140x216")
    return manifest, pieces, warnings
