# `tools/check-docs.py`

*Back to the [reference index](../README.md). Written from reading `tools/check-docs.py`.*

## What it is for

It checks the links of the documentation. The header of the script lists the four checks: every relative link points to a file that exists; every `#anchor` points to a heading of the target page; every file under `docs/` can be reached by following links from `README.md`; and `docs/dev/reference/README.md` links exactly the pages found under `docs/dev/reference/` and has no unchecked box.

## Why it exists

The file does not state a reason beyond its header. [`CLAUDE.md`](../../../../CLAUDE.md) asks for it to be run after any change under `docs/`.

## What it reads and what it produces

It reads every `*.md` file of the repository (except under `.git/`) and the directory listing of `docs/dev/reference/`; it writes nothing. Text inside fenced code blocks and inline code spans is removed before links are looked for, so examples of Markdown syntax are not reported. Anchors are compared with a slug of each heading (lower case, punctuation removed, spaces turned into `-`), computed with the text of code spans in headings kept.

It prints one line per problem, beginning with `MISSING`, `ANCHOR`, `UNREACHED`, `NOT INDEXED`, `INDEX DANGLING` or `INDEX has ... unchecked box(es)`, then a summary line, and exits with 1 if there was a problem and 0 otherwise. It resolves paths from the repository root, wherever it is started from.

## Who depends on it

Only the rule in `CLAUDE.md`. Nothing else in the repository calls it.

## How to change it safely

Run it before and after: the summary should report the same number of Markdown files and reference pages, unless the change was meant to add or remove some. A new kind of check goes in `main()`, and the list in the header of the script and this page change with it.

## Known traps

- It checks links between Markdown files in the repository only; links to web addresses are skipped.
- Files outside `docs/` are checked for broken links and anchors, but are not required to be reachable from `README.md`.
- It does not check what the pages say, only how they are linked.
