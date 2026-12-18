#!/usr/bin/env python3
"""Hold every served file to one reading per locus and one OCR run per page.

A served file may repeat a locus within one edition (fragment collections do), but no locus may name rows of two
editions: a reader resolves a locus to its first row, so the other edition's row at that locus is served and counted
without being citable. Proclus' In Timaeum served volumes 2 and 3 twice, as two OCR readings of the same scans, and
2,415 of its loci named rows of both. The duplicate-page detectors key a row by its page (the locus without its final
`.N`), so they saw the two readings of a page as one page and never caught it.

Two checks, over every file of data/corpus:

1. No locus names rows of two edition labels.
2. No page key holds OCR rows (`source` `ocr`) of two edition labels, unless a record declares the page composed
   from two runs: a page of In Timaeum vols. 2-3 whose rows come from both readings, as
   scripts/repair_proclus_timaeus_readings.py composes it (a running head or an apparatus that only the other
   reading has, beside the body of the kept one), or a page listed in COMPOSED with exactly its labels.

  python3 scripts/check_served_loci.py [--corpus DIR] [--root DIR]
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
# A row's page key: its locus without the final line number, as the duplicate-page detectors key it.
PAGE = re.compile(r"^(.*_\d{2,})\.\d+$")
# Pages composed from two OCR runs by a reviewed record that is not a reading choice: {(work, page key): the
# labels the page holds}.
COMPOSED = {
    # Bekker's Photius, vol. 2 p. 148: the body region the scan review found missing was recovered from new
    # readings of the page, served beside the page's reviewed rows.
    ("photius.bibliotheca", "helladius_chrestomathia_photius_bekker_v2_0148"):
        frozenset({"bekker1825-complete-source-reviewed", "bekker1825-reviewed-body-consensus"}),
}


def declared_composed(root=ROOT):
    """{(work, page key): the labels it may hold, or None for any} of pages records declare composed from two OCR
    runs."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import repair_proclus_timaeus_readings as proclus
    return {**COMPOSED, **{(proclus.WORK, page): None for page in proclus.composed_pages(root)}}


def file_problems(raw, work, declared=None):
    """The loci of one served file that name rows of two editions, and its pages with OCR rows of two editions that
    no record declares composed."""
    editions, pages = defaultdict(set), defaultdict(set)
    for line in raw.splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        locus, edition = str(row.get("locus")), row.get("edition")
        editions[locus].add(edition)
        match = PAGE.match(locus)
        if match and row.get("source") == "ocr":
            pages[match.group(1)].add(edition)
    loci = sorted(locus for locus, names in editions.items() if len(names) > 1)
    declared = COMPOSED if declared is None else declared
    mixed = sorted(page for page, names in pages.items() if len(names) > 1
                   and ((work, page) not in declared
                        or declared[(work, page)] is not None and names != declared[(work, page)]))
    return loci, mixed


def check(corpus, declared=None):
    """{work: {"loci": [...], "pages": [...]}} for every served file with a problem."""
    found = {}
    for path in sorted(Path(corpus).glob("*.jsonl")):
        loci, pages = file_problems(path.read_bytes(), path.stem, declared)
        if loci or pages:
            found[path.stem] = {"loci": loci, "pages": pages}
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--corpus", type=Path)
    args = parser.parse_args()
    corpus = args.corpus or args.root / "data/corpus"
    found = check(corpus, declared_composed(args.root))
    files = len(list(Path(corpus).glob("*.jsonl")))
    for work, problem in found.items():
        if problem["loci"]:
            print(f"{work}: {len(problem['loci'])} loci name rows of two editions, e.g. {problem['loci'][:3]}")
        if problem["pages"]:
            print(f"{work}: {len(problem['pages'])} pages hold OCR rows of two editions that no record declares "
                  f"composed, e.g. {problem['pages'][:3]}")
    if found:
        raise SystemExit(f"{len(found)} of {files} served files repeat a locus or a page across editions")
    print(f"{files} served files: no locus names rows of two editions, and no page mixes OCR runs undeclared")


if __name__ == "__main__":
    main()
