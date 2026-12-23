# poems

Bradley Royes — the editions, as text, with a build that turns them into readers.

Each volume is a folder of poems. One file per poem, plain markdown, nothing else. The
build turns a folder into a turning-page reader you can read on a phone; the same files are
the manuscript, so there is only ever one copy of a poem.

```
content/
  vol-1/     21 files   a poetics of sex
  vol-2/     14 files   do i want to be a poet?      <- draft
  drafts/     3 files   the ones not settled, or not mine to publish
volumes/
  vol-1.yml            the title, the year, the trim
  vol-2.yml
template/
  build.py             the only program here
docs/                  built output, served by GitHub Pages
```

**Read it:** https://bradleycr.github.io/poems/

**Edit it:** [EDITING.md](EDITING.md) — you change a word on your phone and the book
rebuilds itself. You do not need me, or a terminal, or a laptop.

## what the loader reads

`content/<id>/NN-slug.md`, sorted by filename. The frontmatter block is optional and only
these keys mean anything:

- `title` — absent or empty means untitled: no heading, set on the optical centre
- `slug` — defaults to the filename with its number stripped
- `status`, `source` — carried through, `status` shows as a badge
- `heading: true|false` — force the heading on, or off, when the title repeats line one

No frontmatter at all is read as untitled, and the build says so. A blank line is a stanza
break, and that is the whole format.

`volumes/<id>.yml` needs `id` and `title`; `volume`, `author`, `year`, `status`, `trim`,
`repo`, `branch` and `note` are optional. `trim: 140x216` is the only geometry there is —
the margins, the measure, the leading and the folio position all come off that one pair of
numbers by ratio, so a 105x148 manifest sets the old a6 book exactly.

Any of those derived numbers can be pinned by name in the manifest instead — `inner`,
`outer`, `top`, `bottom` (mm), `body`, `lead`, `title`, `title_gap`, `stanza_gap`, `folio`
(pt), `folio_baseline` (mm), `measure` (characters). The three volumes here pin the setting
the large edition was actually designed at (23/21/21/25 mm, 10.2/16 pt, 62 characters), which
is not what the ratio table alone would give.

```
python3 template/build.py --all              # every volume, into docs/
python3 template/build.py --volume volumes/vol-1.yml -o dist/vol-1.html
python3 test/check.py dist/vol-1.html --manifest volumes/vol-1.yml
```

## The rules the build keeps

- titled poems hang from the head margin; untitled pieces sit on the optical centre
- flush left, ragged right, never justified, never hyphenated
- a piece of four lines or fewer is a miniature and gets a blank facing leaf
- long poems may run over two leaves, balanced at a stanza break, not by filling the first
- the order is the order of the filenames. `01-` before `02-`

## House style

A capital is licensed by a closing mark. In a lowercase poem a line-initial capital is only
defensible when a full stop or question mark closes that sentence. Titles stay capitalised
even when the body runs lowercase. One stance per poem, never a stance per line — and the
range across a book is the variety.

Spelling as he spells it. `meats`, `for ever`, `its a rush.` — not errors, not to be fixed.

## License

The build tooling is MIT-licensed — see [LICENSE](LICENSE). The poems and editions remain © Bradley Royes, all rights reserved — see [POEMS-COPYRIGHT.md](POEMS-COPYRIGHT.md).
