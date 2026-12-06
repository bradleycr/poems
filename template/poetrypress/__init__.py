# -*- coding: utf-8 -*-
"""poetrypress — a folder of poems, a manifest, one self-contained reader.

    from poetrypress import build_volume
    build_volume("volumes/vol-1.yml", "docs/vol-1/index.html", fonts_dir="fonts")

The package is deliberately small and has one job per module:

    formats.py     the loader: frontmatter, stanzas, filename order
    typography.py  the trim, and every dimension derived from it
    leaves.py      pagination and the page CSS
    fonts.py       subset and inline the faces
    reader.py      the chrome, the JS, the one file that comes out

No PDF, no imposition, no cover, no browser.
"""

from .formats import (load_manifest, load_volume, parse_poem_file,
                      parse_stanzas, parse_yaml, slug, split_frontmatter)
from .typography import DEFAULTS, Geometry, geometry_from, parse_trim
from .leaves import plan_volume, render_leaf
from .reader import build_volume, render_html

__all__ = ["build_volume", "render_html", "load_volume", "load_manifest",
           "parse_poem_file", "parse_stanzas", "parse_yaml", "slug",
           "split_frontmatter", "Geometry", "geometry_from", "parse_trim",
           "DEFAULTS", "plan_volume", "render_leaf"]

__version__ = "1.0.0"
