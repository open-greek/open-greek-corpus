#!/usr/bin/env python3
"""Serve again the twelve scan pages of Proclus, In Timaeum vols. 2-3 that the 13 July 2026 ingest dropped.

Until 13 July 2026, `data/corpus/proclus.in-platonis-timaeum-commentaria.jsonl` held 338 rows labelled
`qwen36-proclus_timaeus_v2` or `qwen36-proclus_timaeus_v3`. The ingest of that day
(data/corpus_changes/proclus.in-platonis-timaeum-commentaria.reocr-coverage.json) took them for stubs of vols. 2 and
3, which the two new readings replaced, and dropped all of them. 276 of them were the only reading of twelve scan
pages: vol. 2 p. 339 (Diehl's printed p. 331, in the Scholia) and eleven pages of the indexes of vol. 3 (scan pages
377, 393, 412, 436, 447, 466, 467, 473, 479, 485 and 527). No row has served those pages since. This record serves
those 276 rows again:

- Each row is the row of the file as it was before the ingest (sha256 PRE_INGEST, the `old.sha256` of the 13 July
  record), with its edition label alone changed: `qwen36-proclus_timaeus_v2-dpi400` on vol. 2's page and
  `qwen36-proclus_timaeus_v3-dpi400` on vol. 3's, by the volume of the page (every row carries `ocr_dpi: 400`; vol. 3
  index pages carried `_v2` too, so the old labels did not name the volume). The record keeps each row's old label
  (`label_before`) and the row as it was.
- The rows go in page order among the served pages of their volume, each page's rows in numeric line order (the old
  file held nine of the pages in string order: .1, .10, .11, ..., .2).
- No locus of these pages is served or aliased before, so none needs an alias. No row of the served file changes,
  moves within its volume or is removed: the file without the restored rows is the input byte for byte.
- The other 62 rows the ingest dropped are not restored: 22 are another reading of five pages that the single-column
  reading serves (vol. 2 pp. 179 and 234, vol. 3 pp. 18, 53 and 126), and 40 are the scan's second copies of two
  index pages (vol. 3 pp. 496 and 504), which the record of the two readings lists among its gaps.

The input is the served file as the record that serves each page of vols. 2-3 once
(scripts/repair_proclus_timaeus_readings.py) leaves it, pinned in INPUTS. That record pins its own outputs; this
record names its read adapter, `peel`, in scripts/proclus_timaeus_later_records.py, so that record, its consumers and
the records before it read the served file without the restored rows. `peel` returns, for the served file whose
bytes are this record's postimage, the input (the postimage without the restored rows); any other bytes as they are.
A record written after this one names its own adapter there, before this one, and this record reads the served file
through the adapters named before its own.

`apply --pre-ingest FILE` takes the file as it was before the 13 July ingest by path, checks its sha256, and copies
the rows of the twelve pages into changes.json; verify, undo and peel read only the public record, which holds every
restored row as it was. A record already written applies again from itself.

    python3 scripts/restore_proclus_timaeus_pages.py apply --pre-ingest FILE
    python3 scripts/restore_proclus_timaeus_pages.py verify|undo
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import datetime, timezone
from functools import lru_cache
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import repair_proclus_timaeus_readings as readings  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
WORK = readings.WORK
PRIMARY = readings.PRIMARY
AUDIT = "data/corpus_changes/proclus-in-timaeum-restored-pages"
CHANGES = AUDIT + "/changes.json"
# The served file as the record of the two readings leaves it (its output pin).
INPUTS = {PRIMARY: "5ad46c38a300ee26f8550969fc8e8834ce8abcfd056afcff24b721a5cd715237"}
PRE_INGEST = {
    "sha256": "c95024776a35c9774e76e84d4468cd36dcbf1ead516abfd52920d3a09113f815",
    "rows": 12896,
    "what": f"data/corpus/{WORK}.jsonl as it was served before the ingest of 13 July 2026: the `old.sha256` of "
            f"data/corpus_changes/{WORK}.reocr-coverage.json, which says that ingest replaced it.",
}
PAGES = {"v2": (339,), "v3": (377, 393, 412, 436, 447, 466, 467, 473, 479, 485, 527)}
LABELS_BEFORE = ("qwen36-proclus_timaeus_v2", "qwen36-proclus_timaeus_v3")
LABELS = {"v2": "qwen36-proclus_timaeus_v2-dpi400", "v3": "qwen36-proclus_timaeus_v3-dpi400"}
ROWS, TOKENS = 276, 2831
# The rows of the pre-ingest file the ingest dropped and this record leaves out, by page.
NOT_RESTORED = {
    "rows": 62,
    "pages": {"proclus_timaeus_v2_0179": 2, "proclus_timaeus_v2_0234": 6, "proclus_timaeus_v3_0018": 6,
              "proclus_timaeus_v3_0053": 3, "proclus_timaeus_v3_0126": 5, "proclus_timaeus_v3_0496": 20,
              "proclus_timaeus_v3_0504": 20},
    "note": "Rows labelled qwen36-proclus_timaeus_v2 or _v3 that the 13 July 2026 ingest dropped and this record does "
            "not restore. On vol. 2 pp. 179 and 234 and vol. 3 pp. 18, 53 and 126 they are another reading of a page "
            "that the single-column reading serves, which holds 79 to 90 per cent of their runs of five base tokens. "
            "Vol. 3 pp. 496 and 504 are the scan's second copies of the index pages 486 and 494; the record of the two "
            "readings lists them among its gaps (gaps.fixed.second_copies_deleted_on_13_july_2026).",
}
ISSUE = "https://github.com/open-greek/open-greek-corpus/issues/177"
SCHEMA = "proclus-in-timaeum-restored-pages-v1"
# The runs of base tokens the check for repeated text compares.
NGRAM = 8
# Runs of NGRAM base tokens that a restored page shares with rows of the work's secondary files: the numeral series of
# a diagram on vol. 2 p. 339 that the first reading's row of vol. 2 p. 184, now in its secondary file, also holds.
# No restored page shares a run with a served page.
SHARED_WITH_SECONDARY = {"proclus_timaeus_v2_0339": {
    f"data/corpus_secondary/{WORK}.first-reading.jsonl:proclus_timaeus_v2_0184": 7}}
SECONDARY = (readings.FIRST, readings.SINGLE, readings.AUGUST)
# This record's read adapter, as proclus_timaeus_later_records names it.
OWN = "restore_proclus_timaeus_pages:peel"
LOCUS = re.compile(r"proclus_timaeus_(v[123])_(\d{4})\.(\d+)\Z")
WHAT = ("Twelve scan pages of Proclus, In Timaeum vols. 2-3 that the ingest of 13 July 2026 dropped, served again: the "
        "rows of the file as it was before that ingest, each with its edition label changed and nothing else.")
SOURCE = {
    "scans": {volume: readings.SOURCE[volume] for volume in ("v2", "v3")},
    "scan_page": readings.SOURCE["scan_page"],
    "made": "An OCR pass of these pages that was served until 13 July 2026 under the labels qwen36-proclus_timaeus_v2 "
            "and qwen36-proclus_timaeus_v3; every row carries ocr_dpi 400. No record gives its model, render, layout "
            "or prompt. The rows are in the earliest version of the file on record, of 10 July 2026; before the ingest "
            "only the corpus's de-hyphenation of 11 July 2026 changed them, in 11 rows that it stamped.",
}
# What the corpus-wide repairs made after 13 July 2026 would do to these rows, as measured when the record was made
# (each repair's own rule on the restored rows). None is applied here; the one token a rule reaches is left to that
# record.
LATER_REPAIRS = {
    "note": "The restored rows were not served while the corpus-wide repairs of August to December 2026 ran. Measured "
            "on them with each repair's own rule: no spacing breathing before a capital (composition of 7 August); "
            "no form of the grave repairs of 10 and 11 August and their revivals, and no grave on a non-final "
            "syllable; no code-point notation (30 November); no breathing inside a word (the measure of the "
            "breathing record of 24 November). One token has Cyrillic letters (cyrillic_letters). The Cyrillic-letter "
            "and breathing records check the served file without this record's rows (through `peel`); the token is "
            "left as it is, for the Cyrillic-letter record to take up on the served file.",
    "cyrillic_letters": [{"locus": "proclus_timaeus_v3_0485.15", "token": "πимελή"}],
}
QUALIFICATION = ("The rows are served as the pass of these pages read them, with their old OCR errors; restoring them "
                 "changes no word. They certify no spelling.")
REVERSAL = ("python3 scripts/restore_proclus_timaeus_pages.py undo restores the exact input (the served file without "
            "the restored rows); it refuses while a later change sits on the file. Derived indexes, registries and "
            "reports are then rebuilt normally.")
EARLIER_RECORDS = {
    f"data/corpus_changes/{WORK}.reocr-coverage.json": (
        "The 13 July 2026 ingest. Its bytes stay as they are. Its note that the rows it dropped were near-empty stubs "
        "of vols. 2 and 3 is wrong for these pages: they held the only reading of them."),
    readings.AUDIT + "/changes.json": (
        "The record that serves each page of vols. 2-3 once. Its gaps name these twelve pages as served by no "
        "reading and to come back with a record of their own; this is that record. It reads the served file through "
        "this record's peel."),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode()


def line_of(row):
    return (json.dumps(row, ensure_ascii=False) + "\n").encode()


def local_path(root, name):
    path = Path(name)
    if path.is_absolute() or ".." in path.parts or not path.parts or path.parts[0] != "data":
        raise ValueError("Unsafe Proclus restored pages path: " + str(name))
    return Path(root) / path


def recipe_pins():
    return {"restore_proclus_timaeus_pages.py": sha(Path(__file__).read_bytes())}


def parts_of(locus):
    match = LOCUS.fullmatch(str(locus))
    if not match:
        raise ValueError("Not a Proclus In Timaeum locus: " + str(locus))
    return match.group(1), int(match.group(2)), int(match.group(3))


def page_of(locus):
    volume, page, _ = parts_of(locus)
    return f"proclus_timaeus_{volume}_{page:04d}"


def restored_pages():
    return [f"proclus_timaeus_{volume}_{page:04d}" for volume in ("v2", "v3") for page in PAGES[volume]]


# ---------------------------------------------------------------- the rows
def rows_from(pre_ingest):
    """The rows of the twelve pages in the pre-ingest file, as [(index in that file, row, its line)]."""
    if sha(pre_ingest) != PRE_INGEST["sha256"]:
        raise ValueError("The pre-ingest Proclus file is not the one the 13 July 2026 record names")
    lines = pre_ingest.splitlines(keepends=True)
    if len(lines) != PRE_INGEST["rows"]:
        raise ValueError("Pre-ingest Proclus row accounting changed")
    wanted, found = set(restored_pages()), []
    for index, line in enumerate(lines):
        row = json.loads(line)
        if page_of(row["locus"]) not in wanted:
            continue
        if line_of(row) != line:
            raise ValueError("A pre-ingest Proclus row does not re-serialize: " + row["locus"])
        if (row.get("urn") != WORK or row.get("source") != "ocr" or row.get("license") != "PD"
                or row.get("edition") not in LABELS_BEFORE):
            raise ValueError("A pre-ingest row of a restored Proclus page has another identity: " + row["locus"])
        found.append((index, row, line))
    return found


def row_of(entry):
    """The pre-ingest row of a record entry, from its exact line; the line must be the row as the corpus writes it."""
    row = json.loads(entry["original_line"])
    if line_of(row) != entry["original_line"].encode() + b"\n":
        raise ValueError("A restored Proclus row's line is not as the corpus writes it: " + entry["locus"])
    return row


def restored_line(row, label):
    return line_of({**row, "edition": label})


def order_key(locus):
    volume, page, line = parts_of(locus)
    return volume, page, line


# ---------------------------------------------------------------- the outputs
def build(raw, entries):
    """The served file with the restored rows (entries: the record's `rows`, each with `original_line` and
    `label_after`) inserted, and each restored row's index in it."""
    lines = raw.splitlines(keepends=True)
    keys = [order_key(json.loads(line)["locus"]) for line in lines]
    first = next(index for index, key in enumerate(keys) if key[0] != "v1")
    if any(key[0] == "v1" for key in keys[first:]) or keys[first:] != sorted(keys[first:], key=lambda k: k[:2]):
        raise ValueError("The served Proclus vols. 2-3 are not in page order")
    served_pages = {key[:2] for key in keys}
    by_page = defaultdict(list)
    for entry in entries:
        key = order_key(row_of(entry)["locus"])
        if key[:2] in served_pages:
            raise ValueError("A restored Proclus page is served: " + row_of(entry)["locus"])
        by_page[key[:2]].append((key[2], entry))
    out, new_index, position = [], {}, first
    out.extend(lines[:first])
    for page in sorted(by_page):
        while position < len(lines) and keys[position][:2] < page:
            out.append(lines[position])
            position += 1
        for _, entry in sorted(by_page[page], key=lambda item: item[0]):
            new_index[row_of(entry)["locus"]] = len(out)
            out.append(restored_line(row_of(entry), entry["label_after"]))
    out.extend(lines[position:])
    return b"".join(out), new_index


def strip(raw, entries):
    """The served file without the restored rows, which must stand at their recorded indexes."""
    lines = raw.splitlines(keepends=True)
    drop = {}
    for entry in entries:
        index = entry["new_index"]
        if index >= len(lines) or lines[index] != restored_line(row_of(entry), entry["label_after"]):
            raise ValueError("A restored Proclus row is not where the record put it: " + entry["locus"])
        drop[index] = entry
    return b"".join(line for index, line in enumerate(lines) if index not in drop)


def shared_runs(rows_by_page, restored, size=NGRAM):
    """{restored page: {other page: the number of runs of SIZE base tokens it shares with it}}, over the pages of
    ROWS_BY_PAGE (each page's rows in served order)."""
    grams = {}
    for page, rows in rows_by_page.items():
        tokens = [token for row in rows for token in readings.base_tokens(row["text"])]
        grams[page] = {tuple(tokens[i:i + size]) for i in range(len(tokens) - size + 1)}
    found = {}
    for page in restored:
        shared = {other: len(grams[page] & values) for other, values in grams.items()
                  if other != page and grams[page] & values}
        if shared:
            found[page] = dict(sorted(shared.items()))
    return found


def secondary_rows(root):
    """{path: rows} of the work's secondary files, each as the records that wrote them left it."""
    files = {}
    for name in SECONDARY:
        raw = readings._current(root, name)
        if raw is not None:
            files[name] = [json.loads(line) for line in raw.splitlines()]
    return files


def secondary_pages(root):
    """{"path:page": rows} of the work's secondary files, for the check of repeated text."""
    pages = defaultdict(list)
    for name, rows in secondary_rows(root).items():
        for row in rows:
            pages[f"{name}:{page_of(row['locus'])}"].append(row)
    return pages


def alias_sources(root):
    """The loci the work's passage aliases redirect (the record of the two readings), as that record left them."""
    raw = readings._current(root, readings.FRAGMENT) if readings.recorded(root) else None
    return set(json.loads(raw)["aliases"].get(WORK, {})) if raw else set()


def invariants(root, raw, output, entries):
    """Check the output against the input and the record's rows, independently of build; the counts checked.

    (a) The output without the restored rows is the input byte for byte. (b) Each restored row is its pre-ingest row
    with only its label changed, from an old label to the label of its page's volume. (c) The restored pages are the
    twelve, with ROWS rows and TOKENS tokens. (d) No restored locus was served, is in a secondary file of the work or
    is redirected by a passage alias. (e) No locus repeats in the output; vols. 2-3 run in page order, each page's
    rows together; each restored page's rows in numeric line order. (f) No restored page shares a run of NGRAM base
    tokens with another served page; with rows of the work's secondary files only as SHARED_WITH_SECONDARY says."""
    report = Counter()
    if strip(output, entries) != raw or sha(raw) != INPUTS[PRIMARY]:
        raise ValueError("The served Proclus file without the restored rows is not the input")
    report["input_rows_unchanged"] = len(raw.splitlines())
    lines = output.splitlines()
    for entry in entries:
        row = row_of(entry)
        volume, page, _ = parts_of(row["locus"])
        if (row["edition"] != entry["label_before"] or entry["label_before"] not in LABELS_BEFORE
                or entry["label_after"] != LABELS[volume] or page not in PAGES[volume]
                or json.loads(lines[entry["new_index"]]) != {**row, "edition": LABELS[volume]}
                or entry["locus"] != row["locus"]):
            raise ValueError("A restored Proclus row is not its pre-ingest row under its new label: " + row["locus"])
        report["rows_restored_with_label_only_changed"] += 1
    loci = [entry["locus"] for entry in entries]
    if (sorted({page_of(locus) for locus in loci}) != sorted(restored_pages()) or len(entries) != ROWS
            or sum(len(row_of(entry)["text"].split()) for entry in entries) != TOKENS
            or len(set(loci)) != len(loci)):
        raise ValueError("The restored Proclus pages, rows or tokens changed")
    before = {json.loads(line)["locus"] for line in raw.splitlines()}
    elsewhere = {row["locus"] for rows in secondary_rows(root).values() for row in rows}
    if set(loci) & (before | elsewhere | alias_sources(root)):
        raise ValueError("A restored Proclus locus was served, kept in a secondary file or aliased")
    report["loci_new"] = len(loci)
    rows = [json.loads(line) for line in lines]
    keys = [order_key(row["locus"]) for row in rows]
    if len({row["locus"] for row in rows}) != len(rows):
        raise ValueError("A Proclus locus repeats after the restore")
    rest = [key for key in keys if key[0] != "v1"]
    pages_seen = [key[:2] for index, key in enumerate(rest) if index == 0 or rest[index - 1][:2] != key[:2]]
    if pages_seen != sorted(set(pages_seen)) or any(key[0] == "v1" for key in keys[len(keys) - len(rest):]):
        raise ValueError("Proclus vols. 2-3 are not in page order after the restore")
    by_page = defaultdict(list)
    for row in rows:
        by_page[page_of(row["locus"])].append(row)
    for page in restored_pages():
        numbers = [parts_of(row["locus"])[2] for row in by_page[page]]
        if numbers != sorted(numbers):
            raise ValueError("A restored Proclus page is not in numeric line order: " + page)
    report["pages_in_order"] = len(pages_seen)
    served = shared_runs(by_page, restored_pages())
    witnesses = {**{page: by_page[page] for page in restored_pages()}, **secondary_pages(root)}
    secondary = shared_runs(witnesses, restored_pages())
    secondary = {page: {other: n for other, n in values.items() if other not in by_page}
                 for page, values in secondary.items()}
    secondary = {page: values for page, values in secondary.items() if values}
    if served or secondary != SHARED_WITH_SECONDARY:
        raise ValueError(f"A restored Proclus page repeats text the work holds: {served or secondary}")
    report["pages_checked_for_repeated_text"] = len(restored_pages())
    return dict(sorted(report.items()))


def counts_of(entries):
    counts = Counter()
    for entry in entries:
        volume = parts_of(entry["locus"])[0]
        counts[f"rows_{volume}"] += 1
        counts[f"tokens_{volume}"] += len(row_of(entry)["text"].split())
        counts[f"label_before {entry['label_before']}"] += 1
        counts["rows_stamped"] += "corrections" in row_of(entry)
    pages = Counter(page_of(entry["locus"]) for entry in entries)
    return {**dict(sorted(counts.items())), "rows": len(entries),
            "tokens": sum(len(row_of(entry)["text"].split()) for entry in entries),
            "pages": dict(sorted(pages.items(), key=lambda item: parts_of(item[0] + ".1")))}


# ---------------------------------------------------------------- the record's state
def recorded(root=ROOT):
    return (Path(root) / CHANGES).is_file()


def _stat_key(path):
    if not path.is_file():
        return None
    status = path.stat()
    return (status.st_size, status.st_mtime_ns, status.st_ctime_ns, status.st_ino)


@lru_cache(maxsize=4)
def _audit(root_name, signature):
    audit = json.loads((Path(root_name) / CHANGES).read_bytes())
    if audit.get("schema") != SCHEMA or set(audit.get("outputs", {})) != {PRIMARY}:
        raise ValueError("Proclus restored pages record changed")
    return audit


def _record(root):
    root = Path(root).absolute()
    return _audit(str(root), _stat_key(root / CHANGES))


def _raw(root, name):
    path = local_path(root, name)
    return path.read_bytes() if path.is_file() else None


def later_peels():
    """The read adapters of the records written after this one on the served file, the latest first: those named
    before this record's own adapter in LATER of scripts/proclus_timaeus_later_records.py. This record's own adapter
    must be named there."""
    names = [str(name) for name in readings._later_module().LATER]
    if OWN not in names:
        raise ValueError("The Proclus restored pages record is not named in proclus_timaeus_later_records")
    peels = []
    for name in names[:names.index(OWN)]:
        module, _, function = name.partition(":")
        peels.append(getattr(importlib.import_module(module), function))
    return peels


def _current(root, name=PRIMARY):
    """The bytes of the served file as this record left it: as it is, read through the later records' peels."""
    raw = _raw(root, name)
    for later in later_peels():
        raw = later(Path(root), name, raw)
    return raw


def state(root=ROOT):
    """'unrecorded', 'active' (the served file is the record's postimage), 'undone' (its preimage), or 'changed'."""
    if not recorded(root):
        return "unrecorded"
    audit = _record(root)
    current = _current(root)
    digest = sha(current) if current is not None else None
    if digest == audit["outputs"][PRIMARY]:
        return "active"
    return "undone" if digest == audit["inputs"][PRIMARY] else "changed"


def active(root=ROOT):
    current = state(root)
    if current == "changed":
        raise ValueError("The Proclus restored pages record is neither in effect nor exactly undone (changed)")
    return current == "active"


def _audit_fields(audit):
    # The published copy of the record has no recipe_sha256 (the export drops recipe pins); where the record has
    # one, it is this script's.
    return (audit.get("schema") == SCHEMA and audit.get("inputs") == INPUTS and audit.get("pre_ingest") == PRE_INGEST
            and audit.get("issue") == ISSUE and audit.get("what") == WHAT and audit.get("source") == SOURCE
            and audit.get("labels") == LABELS and audit.get("labels_before") == list(LABELS_BEFORE)
            and audit.get("not_restored") == NOT_RESTORED and audit.get("later_repairs") == LATER_REPAIRS
            and audit.get("shared_with_secondary") == SHARED_WITH_SECONDARY
            and audit.get("qualification") == QUALIFICATION and audit.get("reversal") == REVERSAL
            and audit.get("earlier_records") == EARLIER_RECORDS
            and audit.get("recipe_sha256", recipe_pins()) == recipe_pins())


def verify(root=ROOT, *, active_only=True, replay=True):
    root = Path(root)
    audit = json.loads((root / CHANGES).read_bytes())
    if not _audit_fields(audit) or readings.leaks({key: audit[key] for key in ("rows", "counts")}):
        raise ValueError("Proclus restored pages recipe, rows or source qualification changed")
    entries = audit["rows"]
    current = _current(root)
    digest = sha(current) if current is not None else None
    if active_only and digest == INPUTS[PRIMARY]:
        raise ValueError("The Proclus restored pages record is undone; apply serves its rows again")
    if active_only and digest != audit["outputs"][PRIMARY]:
        raise ValueError("The served Proclus file changed after the restored pages record")
    if digest == audit["outputs"][PRIMARY]:
        raw = strip(current, entries)
    elif digest == INPUTS[PRIMARY]:
        raw = current
    else:
        raise ValueError("The served Proclus file is neither the restored pages record's input nor its output")
    if replay:
        output, new_index = build(raw, entries)
        if (sha(output) != audit["outputs"][PRIMARY] or sha(raw) != INPUTS[PRIMARY]
                or any(new_index[entry["locus"]] != entry["new_index"] for entry in entries)
                or [entry["locus"] for entry in entries] != sorted(new_index, key=new_index.get)
                or counts_of(entries) != audit["counts"]
                or sha(b"".join(entry["original_line"].encode() + b"\n" for entry in sorted(
                    entries, key=lambda entry: entry["original_index"]))) != audit["rows_sha256"]):
            raise ValueError("Proclus restored pages do not reproduce")
        if invariants(root, raw, output, entries) != audit["invariants"]:
            raise ValueError("Proclus restored pages invariants do not hold")
    return audit, raw


def _signature(root):
    names = sorted({PRIMARY, CHANGES, *SECONDARY, readings.AUDIT + "/changes.json", readings.FRAGMENT})
    return (tuple((name, _stat_key(root / name)) for name in names) + (("recipe", _stat_key(Path(__file__))),)
            + readings._later_signature())


@lru_cache(maxsize=4)
def _checked(root_name, signature):
    return verify(Path(root_name), replay=True)


def checked_state(root=ROOT):
    root = Path(root).absolute()
    audit, raw = _checked(str(root), _signature(root))
    return deepcopy(audit), raw


def peel(root, name, raw):
    """For the served file whose bytes are this record's postimage, the bytes it had before (the input: the
    postimage without the restored rows); any other file or bytes as they are. Named in
    scripts/proclus_timaeus_later_records.py, where the records before this one read it, after the adapters of the
    records written after it."""
    root = Path(root).absolute()
    if Path(name).as_posix() != PRIMARY or raw is None or not recorded(root):
        return raw
    audit = _record(root)
    if sha(raw) != audit["outputs"][PRIMARY]:
        return raw
    before = strip(raw, audit["rows"])
    if sha(before) != audit["inputs"][PRIMARY]:
        raise ValueError("The Proclus restored pages record does not peel to its input")
    return before


def ledger_metadata(root=ROOT):
    """The OCR ledger's run provenance for the work: the record of the two readings', and while this record stands,
    a scope note that names the restored pages too."""
    root = Path(root)
    metadata = readings.ledger_metadata(root)
    if WORK not in metadata or not recorded(root) or not active(root):
        return metadata
    checked_state(root)
    return {WORK: {**metadata[WORK], "scope_note": (
        "Diehl's Teubner edition (1903-1906) from four OCR runs: volume 1 from one; volumes 2 and 3 were read twice, "
        "and each scan page serves one reading, the other kept in data/corpus_secondary/; twelve pages of vols. 2-3 "
        "that neither reading holds serve the earlier pass that the 13 July 2026 ingest dropped. The choice and the "
        f"preserved original rows are recorded in {readings.AUDIT}/changes.json, the restored pages in "
        f"{AUDIT}/changes.json.")}}


def register_editions(registry, root=ROOT):
    """Mint the labels of the restored rows in the source registry while the record stands; the default stays
    volume 1's label. {work: metadata} for the registry's drift check, or {}."""
    root = Path(root)
    if not recorded(root) or not active(root):
        return {}
    checked_state(root)
    if WORK not in registry.works:
        raise ValueError("The Proclus restored pages record lacks its canonical registry work")
    work = registry.works[WORK]
    previous = work.default_edition
    for volume, label in LABELS.items():
        key = registry.mint_edition(WORK, label, f"cog OCR ({label})", provider="ocr", scheme="scan-page.line",
                                    servable=True, license="PD")
        work.editions[key].note = (f"Diehl vol. {volume[1]}, rows of pages served until the 13 July 2026 ingest "
                                   f"(400 dpi) and served again; see {AUDIT}/changes.json.")
    work.default_edition = previous
    return {WORK: {"authority": {"path": CHANGES, "sha256": sha((root / CHANGES).read_bytes())},
                   "editions": sorted(LABELS.values())}}


def _publish(root, name, raw):
    """Write one file whole through a temporary file and a rename, with its previous mode (0644 for a new one)."""
    path = local_path(root, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        handle.write(raw)
        staged = Path(handle.name)
    try:
        os.chmod(staged, path.stat().st_mode & 0o777 if path.is_file() else 0o644)
        os.replace(staged, path)
    finally:
        staged.unlink(missing_ok=True)


def apply(root=ROOT, *, pre_ingest=None, recorded_at=None):
    """Write the record, then the served file. An interrupted run leaves the served file as it was, and apply
    finishes from the record. A first apply takes the pre-ingest file's bytes; a record already written applies
    again from itself."""
    root = Path(root)
    if recorded(root):
        current = state(root)
        if current == "active":
            raise ValueError("The Proclus restored pages record is already in effect")
        if current == "changed":
            raise ValueError("The served Proclus file changed outside the restored pages record; restore it first")
        audit, raw = verify(root, active_only=False, replay=True)
        if recorded_at is not None and recorded_at != audit["recorded_at"]:
            raise ValueError("Reapplying the frozen Proclus restored pages record cannot change its timestamp")
        if _raw(root, PRIMARY) != raw:
            raise ValueError("A later record sits on the served Proclus file; undo it first")
        output, _ = build(raw, audit["rows"])
        _publish(root, PRIMARY, output)
        return verify(root)[0]
    if not isinstance(pre_ingest, bytes):
        raise ValueError("The first apply needs the pre-ingest Proclus file")
    later_peels()  # this record's adapter must be named before anything is written
    raw = _raw(root, PRIMARY)
    if raw is None or sha(raw) != INPUTS[PRIMARY]:
        raise ValueError("The served Proclus file is not the restored pages record's input")
    found = rows_from(pre_ingest)
    entries = [{"locus": row["locus"], "original_index": index, "original_line": line.decode().removesuffix("\n"),
                "label_before": row["edition"], "label_after": LABELS[parts_of(row["locus"])[0]]}
               for index, row, line in found]
    output, new_index = build(raw, entries)
    for entry in entries:
        entry["new_index"] = new_index[entry["locus"]]
    entries.sort(key=lambda entry: entry["new_index"])
    report = invariants(root, raw, output, entries)
    stamp = recorded_at or datetime.now(timezone.utc).isoformat()
    audit = {"schema": SCHEMA, "recorded_at": stamp, "issue": ISSUE, "what": WHAT, "source": SOURCE,
             "pre_ingest": PRE_INGEST, "labels": LABELS, "labels_before": list(LABELS_BEFORE),
             "rows": entries, "rows_sha256": sha(b"".join(line for _, _, line in found)),
             "not_restored": NOT_RESTORED, "later_repairs": LATER_REPAIRS,
             "shared_with_secondary": SHARED_WITH_SECONDARY, "earlier_records": EARLIER_RECORDS,
             "counts": counts_of(entries), "invariants": report, "inputs": INPUTS,
             "outputs": {PRIMARY: sha(output)}, "recipe_sha256": recipe_pins(),
             "qualification": QUALIFICATION, "reversal": REVERSAL}
    _publish(root, CHANGES, encoded(audit))
    _publish(root, PRIMARY, output)
    return verify(root)[0]


def undo(root=ROOT):
    root = Path(root)
    audit = json.loads((root / CHANGES).read_bytes())
    current = _raw(root, PRIMARY)
    if current != _current(root):
        raise ValueError("Undo later changes before the Proclus restored pages record: " + PRIMARY)
    now = state(root)
    if now == "changed":
        raise ValueError("Undo later changes before the Proclus restored pages record: " + PRIMARY)
    if now == "active":
        _publish(root, PRIMARY, strip(current, audit["rows"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=["apply", "verify", "undo"])
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--pre-ingest", type=Path, help="the served file before the 13 July 2026 ingest (a first "
                                                         "apply only)")
    parser.add_argument("--recorded-at")
    args = parser.parse_args()
    if args.mode == "apply":
        result = apply(args.root, pre_ingest=args.pre_ingest.read_bytes() if args.pre_ingest else None,
                       recorded_at=args.recorded_at)
    elif args.mode == "verify":
        if not recorded(args.root):
            raise SystemExit("The Proclus restored pages record is not applied: nothing to verify")
        result = verify(args.root)[0]
    else:
        result = undo(args.root)
    if result:
        print(json.dumps({"counts": result["counts"], "invariants": result["invariants"]}, ensure_ascii=False,
                         indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
