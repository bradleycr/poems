# editing

You do not need me for any of this. Every poem is a file; every file has a pencil.

## change a word

1. Open the reader: https://bradleycr.github.io/poems/vol-2/
2. Turn to the poem. There is a small pencil at the bottom of the page next to the page
   number — it opens that poem's file on GitHub, in the editor.
3. Change the word. Press **Commit changes**.
4. About forty seconds later the reader is rebuilt. Reload the page.

On a laptop you can press `.` on any GitHub page to open the whole repo in a web editor
that looks like VS Code, with the file tree on the left. On a phone the pencil is enough.

## move a poem to another volume

Rename the file so the path starts with the other folder. GitHub's rename field accepts a
path, so `content/drafts/sometimes.md` → `content/vol-2/14-sometimes.md` moves it in one
step and keeps its history.

## reorder a volume

The order is the filename order. To move the last poem to third, rename
`14-sometimes.md` to `03-sometimes.md` and renumber the two it jumped. Nothing else in the
file matters — the numbers are only for your eye and for sorting.

## take a poem out

Move it to `content/drafts/`. It disappears from the book and appears on the drafts shelf,
still readable, still yours. Nothing is ever deleted.

## add a new poem

New file in `content/drafts/` (or straight into a volume folder if you know where it goes):

```
---
title: the thing i wanted to say
slug: the-thing-i-wanted-to-say
---

first line
second line

a stanza break is one blank line
```

`title:` may be empty — write `title:` and the piece is set as untitled, on the optical
centre, with no heading. That is how `You're at a beautiful beach` works.

## add a new volume

1. Copy `volumes/vol-2.yml` to `volumes/vol-3.yml`, change `id: vol-3` and the title.
2. Make the folder `content/vol-3/` and put files in it.
3. Commit. The landing page lists it automatically.

A volume with `status: draft` is labelled draft on the landing page and in the reader. Set
`status: published` when it stops being one.

## the house style, so the build stays honest

- a capital is licensed by a closing mark — a full stop or a question mark. No mark, no
  capital, unless the poem is a titled one and you want the title's capital
- titles capitalised; bodies lowercase in a lowercase poem
- one stance per poem. A poem that punctuates, punctuates all the way through
- spelling stays as written. `meats`, `for ever`, `its a rush.`

The build does not correct you. It sets exactly what is in the file.

## if the build fails

The Actions tab on the repo shows the last run. A red cross means the site did not update;
the poem files are untouched, so nothing is lost. The usual cause is a `---` frontmatter
block that was not closed, or a `"` in a title that was not matched. Fix that, commit again.
