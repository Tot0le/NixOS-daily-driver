#!/usr/bin/env python3
"""Documentation link checker.

What it checks, over every Markdown file of the repository:
  1. every relative link points to a file that exists;
  2. every #anchor points to a heading that exists in the target page (GitHub
     style slugs);
  3. every file under docs/ can be reached by following links from README.md;
  4. docs/dev/reference/README.md links exactly the pages found under
     docs/dev/reference/, and has no unchecked box.

Link-looking text inside fenced code blocks and inline code spans is ignored,
so examples of Markdown syntax in the pages are not reported.

Run it from anywhere, after any change under docs/:

    python3 -I tools/check-docs.py

It prints one line per problem and a summary, and exits with 1 if there was a
problem, 0 otherwise. It only reads files and needs nothing but Python 3.
"""

import glob
import os
import re
import sys

# Resolve paths from the repository root, wherever the script is started from
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(REPO)

FENCE = re.compile(r"(?ms)^(```|~~~).*?^\1[^\n]*$")
INLINE = re.compile(r"`[^`\n]*`")
LINK = re.compile(r"\]\(([^)#\s]+)(#[^)]*)?\)")
HEADING = re.compile(r"(?m)^#+ (.*)$")
REFERENCE = "docs/dev/reference"


def without_fences(text):
    return FENCE.sub("", text)


def without_code(text):
    return INLINE.sub("", without_fences(text))


def slug(heading):
    # GitHub keeps the text of a code span in a heading, so only fences are removed
    return re.sub(r"[^\w\- ]", "", heading.lower()).strip().replace(" ", "-")


def main():
    problems = 0
    pages = sorted(f for f in glob.glob("**/*.md", recursive=True) if not f.startswith(".git/"))
    graph = {}

    for page in pages:
        with open(page, encoding="utf-8") as handle:
            text = without_code(handle.read())
        targets = []
        for match in LINK.finditer(text):
            target, anchor = match.group(1), match.group(2)
            if re.match(r"[a-z]+:", target):
                continue
            path = os.path.normpath(os.path.join(os.path.dirname(page), target))
            if not os.path.exists(path):
                print("MISSING   %s -> %s" % (page, target))
                problems += 1
                continue
            targets.append(path)
            if anchor and path.endswith(".md"):
                with open(path, encoding="utf-8") as handle:
                    headings = [slug(h) for h in HEADING.findall(without_fences(handle.read()))]
                if anchor[1:] not in headings:
                    print("ANCHOR    %s -> %s%s" % (page, target, anchor))
                    problems += 1
        graph[page] = targets

    reached = set()
    todo = ["README.md"]
    while todo:
        page = todo.pop()
        if page not in reached and page in graph:
            reached.add(page)
            todo.extend(graph[page])
    for page in pages:
        if page.startswith("docs/") and page not in reached:
            print("UNREACHED %s" % page)
            problems += 1

    with open(REFERENCE + "/README.md", encoding="utf-8") as handle:
        index = handle.read()
    listed = set()
    for target in LINK.findall(without_code(index)):
        path = os.path.normpath(os.path.join(REFERENCE, target[0]))
        if path.startswith(REFERENCE + "/"):
            listed.add(path)
    found = set(glob.glob(REFERENCE + "/**/*.md", recursive=True)) - {REFERENCE + "/README.md"}
    for page in sorted(found - listed):
        print("NOT INDEXED %s" % page)
        problems += 1
    for page in sorted(listed - found):
        print("INDEX DANGLING %s" % page)
        problems += 1
    unchecked = index.count("- [ ]")
    if unchecked:
        print("INDEX has %d unchecked box(es)" % unchecked)
        problems += 1

    print("%d Markdown files, %d reached from README.md, %d reference pages indexed, %d problem(s)"
          % (len(pages), len(reached), len(listed), problems))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
