#!/usr/bin/env python3
"""Write on the served file of Proclus, In Timaeum the forms two earlier records settled on rows that have left it.

Two records changed tokens of `data/corpus/proclus.in-platonis-timaeum-commentaria.jsonl` while it served both OCR
readings of vols. 2-3: a medial-breathing record put the form the page prints where two independent readings of the
page image agreed on it (two blind readings, or the first blind reading and a machine reading), or, where the print
differs from the form meant only in a mark, the form its checks of the page mean; and a Cyrillic-letter record put
Greek letters in the place of Cyrillic ones. The
record that serves each page of vols. 2-3 once (scripts/repair_proclus_timaeus_readings.py) then moved one reading's
rows of each page to a secondary file, with their text as those records left it, and the record of the restored pages
(scripts/restore_proclus_timaeus_pages.py) served twelve pages again. This record makes the two earlier records' work
true of the served file once more:

- `breathing` edits. Where a form the medial-breathing record settled stands in a row that is now in a secondary
  file, the served row that carries the same printed line holds the other reading's token for it. Where that token is
  aligned one for one with the place in the base-token alignment of the page, the two base tokens on each side of it
  are the same in both rows, and its base letters are the settled form's, but it is not the settled form, the settled
  form's marks take the place of its marks. Each word of the served token takes the marks of the settled form's word
  of the same rank, letter by letter; its letters stay, and so do an OCR hyphen inside it and the spaces, quotation
  marks and punctuation around and between the words. The edit names where the settled form stands in the secondary
  file (`source`) and the base tokens beside it (`context`). The settled form is the one two readings of the page
  image agreed on; the readings and the scan boxes they rest on are kept with the medial-breathing record, which is
  not published. Each row with such an edit carries the stamp STAMP in `corrections`.
- `meant` edits, the same but for the evidence: every reading of the page image gives the served token as it stands
  (`read`), and the record's two checks of the page call the printed word a misprint and mean the settled form,
  which differs from it only in a mark. As the medial-breathing record does there, the form meant stands and no
  printed form is claimed; the edit names the page image and the box read on it (`page`).
- `cyrillic` edits. A Greek token of the restored rows with Cyrillic letters takes the Greek letters the
  Cyrillic-letter record's rule gives it (`class` and `reason`).

Nothing else changes: no row is added, removed or moved, and no other field or token of a row is touched. The
places of the two records whose row is served keep their text and are re-keyed by those records; those that no
served token carries one for one, and those on rows that left, stay with their rows in the secondary files.

The input is the served file as the record of the restored pages leaves it, pinned in INPUTS. The records before
this one pin their outputs; this record names its read adapter, `peel`, in scripts/proclus_timaeus_later_records.py,
before theirs, so they and their consumers read the served file without these edits. A record written after this one
names its own adapter there, before this one, and this record reads the served file through the adapters named
before its own.

`apply --places FILE` takes the places file by path, checks its sha256 against PLACES_SHA256, and copies its edits
into changes.json; verify, undo and peel read only the public record, which holds each edited row as it was. A record
already written applies again from itself.

    python3 scripts/reanchor_proclus_timaeus_places.py apply --places FILE
    python3 scripts/reanchor_proclus_timaeus_places.py verify|undo
"""
from __future__ import annotations

import argparse
from collections import Counter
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
import unicodedata

sys.path.insert(0, str(Path(__file__).resolve().parent))
import repair_proclus_timaeus_readings as readings  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
WORK = readings.WORK
PRIMARY = readings.PRIMARY
AUDIT = "data/corpus_changes/proclus-in-timaeum-reanchored-places"
CHANGES = AUDIT + "/changes.json"
# The served file as the record of the restored pages leaves it (its output pin).
INPUTS = {PRIMARY: "1a8dfb119ae29525035cdf6598012d8cba97d02dd421cd91bdf905f968f96734"}
PLACES_SHA256 = "f59027dc86336e31f999cb4dd9b471eeff3fddb581107e9db97acf2a1ba31cc8"
STAMP = "scan-reading-review"
ISSUE = "https://github.com/open-greek/open-greek-corpus/issues/177"
SCHEMA = "proclus-in-timaeum-reanchored-places-v1"
OWN = "reanchor_proclus_timaeus_places:peel"
SOURCES = (readings.FIRST, readings.SINGLE)
KINDS = ("breathing", "meant", "cyrillic")
# The kinds that write a form the medial-breathing record settled (the marks of its words), with the stamp.
SETTLED = ("breathing", "meant")
EDIT_FIELDS = {"breathing": {"kind", "row", "locus", "at", "before", "after", "settled", "source", "context"},
               "meant": {"kind", "row", "locus", "at", "before", "after", "settled", "source", "context", "read",
                         "page"},
               "cyrillic": {"kind", "row", "locus", "at", "before", "after", "class", "reason"}}
CYRILLIC = re.compile(r"[Ѐ-ԯᲀ-᲏ⷠ-ⷿꙀ-ꚟ]")
GREEK = re.compile(r"[Ͱ-Ͽἀ-῿]")
APOSTROPHES = ("’", "'", "ʼ", "᾽", "᾿")
WHAT = ("Forms that two earlier records settled on rows of Proclus, In Timaeum vols. 2-3 that have left the served "
        "file, written on the served row that carries the same printed words, and the Greek letters of the one "
        "token with Cyrillic letters in the restored pages.")
BASIS = {
    "breathing": "Two independent readings of the page image agreed on the form at this printed place (two blind "
                 "readings, or the first blind reading and a machine reading, as the medial-breathing record counts "
                 "them), on the row of the other reading that now stands in a secondary file of the work (`source`); "
                 "the served token is aligned one for one with it, has the same two base tokens on each side "
                 "(`context`) and the same base letters. The readings and the scan boxes are kept with the "
                 "medial-breathing record, which is not published.",
    "meant": "Every reading of the page image gives the served token as it stands (`read`); the medial-breathing "
             "record's two checks of the page call the printed word a misprint and mean the form settled on the row "
             "of the other reading that now stands in a secondary file of the work (`source`), which differs from it "
             "only in a mark. Where the print differs from the form meant only in a mark, that record lets the form "
             "meant stand and claims no printed form, and so does this one; `page` gives the page image and the box "
             "read on it. The served token is aligned with the place as for a breathing edit (`context`, the same "
             "base letters).",
    "cyrillic": "The Cyrillic-letter record's rule: each Cyrillic letter stands for the Greek letter it transliterates "
                "or resembles, and where it may stand for more than one, the one word of the lemma table its letters "
                "allow decides (`class`, `reason`).",
}
QUALIFICATION = ("The breathing and meant edits change only the marks of the words they name (breathings, accents, "
                 "diaeresis, iota subscript): their letters, an OCR hyphen inside a word, and the punctuation and "
                 "quotation marks around them stay. The Cyrillic edit changes only its Cyrillic letters. The breathing "
                 "edits follow two agreeing readings of the page image and the meant edits the form two checks of it "
                 "mean; they certify no other word of the row.")
REVERSAL = ("python3 scripts/reanchor_proclus_timaeus_places.py undo restores the exact input (each edited row as it "
            "was); it refuses while a later change sits on the file. Derived indexes and reports are then rebuilt "
            "normally.")
EARLIER_RECORDS = {
    readings.AUDIT + "/changes.json": (
        "The record that serves each page of vols. 2-3 once. Its rows in the secondary files keep the earlier "
        "records' text; this record writes the settled forms on the served rows that carry the same printed words. "
        "It reads the served file through this record's peel."),
    "data/corpus_changes/proclus-in-timaeum-restored-pages/changes.json": (
        "The record of the restored pages. Its rows predate the Cyrillic-letter record; the one token of them with "
        "Cyrillic letters takes that record's rule here. It reads the served file through this record's peel."),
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
        raise ValueError("Unsafe Proclus re-anchored places path: " + str(name))
    return Path(root) / path


def recipe_pins():
    return {"reanchor_proclus_timaeus_places.py": sha(Path(__file__).read_bytes())}


# ---------------------------------------------------------------- the words
def greek_letter(ch):
    return "GREEK" in unicodedata.name(ch, "") and unicodedata.category(ch).startswith("L")


def word_bounds(text, lo, hi, settled_word):
    """The word inside text[lo:hi]: from its first Greek letter to its last Greek letter and the marks after it (and an
    apostrophe after it, where the settled word ends in one)."""
    while lo < hi and not greek_letter(text[lo]):
        lo += 1
    while hi > lo and not (greek_letter(text[hi - 1]) or unicodedata.combining(text[hi - 1])):
        hi -= 1
    if settled_word.endswith("’") and text[hi:hi + 1] in APOSTROPHES:
        hi += 1
    return lo, hi


def bare(text):
    """TEXT without its marks: decomposed, every combining character (accent, breathing, diaeresis, iota subscript)
    left out."""
    return "".join(ch for ch in unicodedata.normalize("NFD", text) if not unicodedata.combining(ch))


def marks_onto(word, settled_word):
    """WORD with the marks of SETTLED_WORD: each character of WORD that is not a mark gives way to the settled word's
    same character with its marks, in order, and a hyphen inside WORD that the settled word has not (the OCR's, in
    the row) stays where it is. None where the characters differ otherwise."""
    target = []
    for ch in unicodedata.normalize("NFD", settled_word):
        if unicodedata.combining(ch) and target:
            target[-1] += ch
        else:
            target.append(ch)
    out, j = [], 0
    for ch in unicodedata.normalize("NFD", word):
        if unicodedata.combining(ch):
            continue
        if j < len(target) and target[j][0] == ch:
            out.append(target[j])
            j += 1
        elif ch == "-" and out:
            out.append(ch)
        else:
            return None
    return unicodedata.normalize("NFC", "".join(out)) if j == len(target) else None


def settled_in(before, settled):
    """BEFORE with each of its whitespace tokens' words given the marks of the settled form's word of the same rank;
    the letters, an in-row hyphen, and the spaces, quotation marks and punctuation around and between the words kept.
    None where the counts or the letters differ."""
    words = settled.split()
    tokens = list(re.finditer(r"\S+", before))
    if len(words) != len(tokens):
        return None
    out, last = [], 0
    for token, word in zip(tokens, words):
        lo, hi = word_bounds(before, token.start(), token.end(), word)
        marked = marks_onto(before[lo:hi], word) if lo < hi else None
        if marked is None:
            return None
        out += [before[last:lo], marked]
        last = hi
    return "".join(out + [before[last:]])


def base_letters(text):
    return "".join(readings.base_tokens(text))


def whole(text, at, length):
    """TEXT[at:at+length] is not part of a longer word: no letter or mark of a word touches it on either side."""
    def word_char(ch):
        return ch.isalpha() or unicodedata.combining(ch)
    return (at == 0 or not word_char(text[at - 1])) and (at + length == len(text) or not word_char(text[at + length])
                                                         and not unicodedata.combining(text[at + length]))


def cyrillic_ok(before, after):
    """Each letter that differs is a Cyrillic letter of BEFORE given a Greek letter in AFTER; nothing else differs."""
    a, b = unicodedata.normalize("NFD", before), unicodedata.normalize("NFD", after)
    if len(a) != len(b) or unicodedata.normalize("NFC", after) != after:
        return False
    diffs = [(x, y) for x, y in zip(a, b) if x != y]
    return bool(diffs) and all(CYRILLIC.match(x) and GREEK.match(y) for x, y in diffs) and not CYRILLIC.search(after)


# ---------------------------------------------------------------- the outputs
def edited_row(row, edits):
    """ROW with EDITS (all of one row, before applied in order of `at`) applied and, where one is a breathing or meant
    edit, the stamp added at the end of `corrections` (the field created at the end of the row where it has none)."""
    text, out, last = row["text"], [], 0
    for edit in sorted(edits, key=lambda e: e["at"]):
        at, before = edit["at"], edit["before"]
        if at < last or text[at:at + len(before)] != before:
            raise ValueError("A re-anchored Proclus edit does not stand where the record has it: " + edit["locus"])
        out += [text[last:at], edit["after"]]
        last = at + len(before)
    new = {**row, "text": "".join(out + [text[last:]])}
    if any(edit["kind"] in SETTLED for edit in edits):
        stamps = list(row.get("corrections", []))
        if STAMP not in stamps:
            new["corrections"] = stamps + [STAMP]
    return new


def by_row(edits):
    rows = {}
    for edit in edits:
        rows.setdefault(edit["row"], []).append(edit)
    return rows


def build(raw, edits):
    """The served file with the edits applied, and {row index: (the row's line before, its line after)}."""
    lines = raw.splitlines(keepends=True)
    changed = {}
    for index, items in sorted(by_row(edits).items()):
        if index >= len(lines):
            raise ValueError("A re-anchored Proclus edit names no row of the served file")
        row = json.loads(lines[index])
        if line_of(row) != lines[index] or any(item["locus"] != row["locus"] for item in items):
            raise ValueError("A re-anchored Proclus row is not the row the record names: " + items[0]["locus"])
        after = line_of(edited_row(row, items))
        changed[index] = (lines[index], after)
        lines[index] = after
    return b"".join(lines), changed


def strip(raw, rows):
    """The served file with each edited row as it was (ROWS: the record's `rows`, each with `index`,
    `original_line` and `corrected_line`), which must stand corrected at its index."""
    lines = raw.splitlines(keepends=True)
    for entry in rows:
        index = entry["index"]
        if index >= len(lines) or lines[index] != entry["corrected_line"].encode() + b"\n":
            raise ValueError("A re-anchored Proclus row is not where the record put it: " + entry["locus"])
        lines[index] = entry["original_line"].encode() + b"\n"
    return b"".join(lines)


def source_rows(root):
    """{(path, locus): text} of the work's secondary files that the breathing and meant edits name, as the record of
    the two readings left them."""
    out = {}
    for name in SOURCES:
        raw = readings._current(root, name)
        for line in (raw or b"").splitlines():
            row = json.loads(line)
            out[(name, row["locus"])] = row["text"]
    return out


def invariants(root, raw, output, edits, rows):
    """Check the output against the input and the edits, independently of build; the counts checked.

    (a) The output with each edited row as it was is the input byte for byte, and no other row differs. (b) Each
    edited row is its old row with the edits applied and, for a breathing or meant edit, the stamp added; nothing
    else of it changes. (c) Each edit's `before` is whole words at `at` of its row in the input, and no two edits
    overlap. (d) A breathing or meant edit's `after` is `before` with each word given the marks of the settled form's
    word of the same rank, and differs from it in marks only (the same characters once the marks are left out), with
    the settled form's base letters; the settled form stands at `source.at` of the row `source.locus` in the secondary
    file `source.path`; and the two base tokens before and after the place are `context`'s in both rows. A meant
    edit's `read` is `before`, and its `page` names the page image. (e) A cyrillic edit changes only Cyrillic letters
    of the token into Greek letters, and leaves none."""
    report = Counter()
    if sha(raw) != INPUTS[PRIMARY] or strip(output, rows) != raw:
        raise ValueError("The served Proclus file without the re-anchored edits is not the input")
    before_lines, after_lines = raw.splitlines(), output.splitlines()
    if len(before_lines) != len(after_lines):
        raise ValueError("The re-anchored Proclus edits add or remove rows")
    differ = {index for index, (a, b) in enumerate(zip(before_lines, after_lines)) if a != b}
    grouped = by_row(edits)
    if differ != set(grouped) or {entry["index"] for entry in rows} != differ:
        raise ValueError("The rows the re-anchored Proclus edits change are not the rows they name")
    report["rows_unchanged"] = len(before_lines) - len(differ)
    sources = source_rows(root)
    for index, items in sorted(grouped.items()):
        old, new = json.loads(before_lines[index]), json.loads(after_lines[index])
        if new != edited_row(old, items) or set(old) - {"corrections"} != set(new) - {"corrections"}:
            raise ValueError("A re-anchored Proclus row changes more than its edits: " + old["locus"])
        report["rows_stamped"] += new.get("corrections") != old.get("corrections")
        last = 0
        for edit in sorted(items, key=lambda e: e["at"]):
            text, at, before, after = old["text"], edit["at"], edit["before"], edit["after"]
            if (set(edit) != EDIT_FIELDS[edit["kind"]] or at < last or text[at:at + len(before)] != before
                    or not whole(text, at, len(before)) or before == after):
                raise ValueError("A re-anchored Proclus edit is not whole words at its place: " + edit["locus"])
            last = at + len(before)
            if edit["kind"] in SETTLED:
                settled, source, context = edit["settled"], edit["source"], edit["context"]
                found = sources.get((source["path"], source["locus"]))
                if (settled_in(before, settled) != after or bare(before) != bare(after)
                        or base_letters(before) != base_letters(after)
                        or base_letters(after) != base_letters(settled) or found is None
                        or found[source["at"]:source["at"] + len(settled)] != settled
                        or not whole(found, source["at"], len(settled))):
                    raise ValueError("A re-anchored Proclus breathing edit does not carry its settled form: "
                                     + edit["locus"])
                beside = {"before": readings.base_tokens(text[:at])[-2:],
                          "after": readings.base_tokens(text[at + len(before):])[:2]}
                there = {"before": readings.base_tokens(found[:source["at"]])[-2:],
                         "after": readings.base_tokens(found[source["at"] + len(settled):])[:2]}
                if (beside != context or there != context or len(context["before"]) != 2
                        or len(context["after"]) != 2):
                    raise ValueError("A re-anchored Proclus breathing edit has not the same words beside it: "
                                     + edit["locus"])
                if edit["kind"] == "meant" and not (
                        edit["read"] == before and before != settled
                        and base_letters(edit["read"]) == base_letters(settled)
                        and isinstance(edit["page"], str) and "https://" in edit["page"]):
                    raise ValueError("A re-anchored Proclus meant edit does not say what the readings give and "
                                     "where: " + edit["locus"])
            elif not (cyrillic_ok(before, after) and edit["class"] and edit["reason"]):
                raise ValueError("A re-anchored Proclus Cyrillic edit changes more than its Cyrillic letters: "
                                 + edit["locus"])
            report[f"edits_{edit['kind']}"] += 1
    return dict(sorted(report.items()))


def counts_of(edits, rows):
    counts = Counter(f"{edit['kind']}" for edit in edits)
    return {"edits": len(edits), "by_kind": dict(sorted(counts.items())), "rows": len(rows),
            "pages": len({edit["locus"].rsplit(".", 1)[0] for edit in edits})}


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
        raise ValueError("Proclus re-anchored places record changed")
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
        raise ValueError("The Proclus re-anchored places record is not named in proclus_timaeus_later_records")
    peels = []
    for name in names[:names.index(OWN)]:
        module, _, function = name.partition(":")
        peels.append(getattr(importlib.import_module(module), function))
    return peels


def _current(root=ROOT, name=PRIMARY):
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
        raise ValueError("The Proclus re-anchored places record is neither in effect nor exactly undone (changed)")
    return current == "active"


def _audit_fields(audit):
    # The published copy of the record has no recipe_sha256 (the export drops recipe pins); where the record has
    # one, it is this script's.
    return (audit.get("schema") == SCHEMA and audit.get("inputs") == INPUTS and audit.get("issue") == ISSUE
            and audit.get("what") == WHAT and audit.get("basis") == BASIS and audit.get("stamp") == STAMP
            and audit.get("qualification") == QUALIFICATION and audit.get("reversal") == REVERSAL
            and audit.get("earlier_records") == EARLIER_RECORDS
            and audit.get("recipe_sha256", recipe_pins()) == recipe_pins())


def verify(root=ROOT, *, active_only=True, replay=True):
    root = Path(root)
    audit = json.loads((root / CHANGES).read_bytes())
    if not _audit_fields(audit) or readings.leaks({key: audit[key] for key in ("edits", "counts")}):
        raise ValueError("Proclus re-anchored places recipe, edits or qualification changed")
    current = _current(root)
    digest = sha(current) if current is not None else None
    if active_only and digest == INPUTS[PRIMARY]:
        raise ValueError("The Proclus re-anchored places record is undone; apply writes its edits again")
    if active_only and digest != audit["outputs"][PRIMARY]:
        raise ValueError("The served Proclus file changed after the re-anchored places record")
    if digest == audit["outputs"][PRIMARY]:
        raw = strip(current, audit["rows"])
    elif digest == INPUTS[PRIMARY]:
        raw = current
    else:
        raise ValueError("The served Proclus file is neither the re-anchored places record's input nor its output")
    if replay:
        output, changed = build(raw, audit["edits"])
        rows = [{"index": index, "locus": json.loads(a)["locus"], "original_line": a.decode().removesuffix("\n"),
                 "corrected_line": b.decode().removesuffix("\n")} for index, (a, b) in sorted(changed.items())]
        if (sha(output) != audit["outputs"][PRIMARY] or sha(raw) != INPUTS[PRIMARY] or rows != audit["rows"]
                or counts_of(audit["edits"], rows) != audit["counts"]):
            raise ValueError("Proclus re-anchored places do not reproduce")
        if invariants(root, raw, output, audit["edits"], audit["rows"]) != audit["invariants"]:
            raise ValueError("Proclus re-anchored places invariants do not hold")
    return audit, raw


def output(root=ROOT):
    """The served file as this record leaves it (replayed from the record where it is undone); None for a tree
    without the record. Refuses a file that is neither its input nor its output."""
    if not recorded(root):
        return None
    audit, raw = verify(Path(root), active_only=False, replay=True)
    return build(raw, audit["edits"])[0]


def _signature(root):
    names = sorted({PRIMARY, CHANGES, *SOURCES, readings.AUDIT + "/changes.json"})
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
    """For the served file whose bytes are this record's postimage, the bytes it had before (the input: each edited
    row as it was); any other file or bytes as they are. Named in scripts/proclus_timaeus_later_records.py, where the
    records before this one read it, after the adapters of the records written after it."""
    root = Path(root).absolute()
    if Path(name).as_posix() != PRIMARY or raw is None or not recorded(root):
        return raw
    audit = _record(root)
    if sha(raw) != audit["outputs"][PRIMARY]:
        return raw
    before = strip(raw, audit["rows"])
    if sha(before) != audit["inputs"][PRIMARY]:
        raise ValueError("The Proclus re-anchored places record does not peel to its input")
    return before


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


def edits_from(places):
    """The edits of the places file, each with only the fields the public record keeps, in row and offset order."""
    document = json.loads(places)
    edits = []
    for item in document["edits"]:
        kind = item.get("kind")
        if kind not in KINDS:
            raise ValueError("A re-anchored Proclus place has no known kind")
        edits.append({key: deepcopy(item[key]) for key in sorted(EDIT_FIELDS[kind])})
    return sorted(edits, key=lambda e: (e["row"], e["at"]))


def apply(root=ROOT, *, places=None, recorded_at=None):
    """Write the record, then the served file. An interrupted run leaves the served file as it was, and apply finishes
    from the record. A first apply takes the places file's bytes; a record already written applies again from
    itself."""
    root = Path(root)
    if recorded(root):
        current = state(root)
        if current == "active":
            raise ValueError("The Proclus re-anchored places record is already in effect")
        if current == "changed":
            raise ValueError("The served Proclus file changed outside the re-anchored places record; restore it first")
        audit, raw = verify(root, active_only=False, replay=True)
        if recorded_at is not None and recorded_at != audit["recorded_at"]:
            raise ValueError("Reapplying the frozen Proclus re-anchored places record cannot change its timestamp")
        if _raw(root, PRIMARY) != raw:
            raise ValueError("A later record sits on the served Proclus file; undo it first")
        output, _ = build(raw, audit["edits"])
        _publish(root, PRIMARY, output)
        return verify(root)[0]
    if not isinstance(places, bytes) or sha(places) != PLACES_SHA256:
        raise ValueError("The first apply needs the places file the record pins")
    later_peels()  # this record's adapter must be named before anything is written
    raw = _raw(root, PRIMARY)
    if raw is None or sha(raw) != INPUTS[PRIMARY]:
        raise ValueError("The served Proclus file is not the re-anchored places record's input")
    edits = edits_from(places)
    output, changed = build(raw, edits)
    rows = [{"index": index, "locus": json.loads(a)["locus"], "original_line": a.decode().removesuffix("\n"),
             "corrected_line": b.decode().removesuffix("\n")} for index, (a, b) in sorted(changed.items())]
    report = invariants(root, raw, output, edits, rows)
    stamp = recorded_at or datetime.now(timezone.utc).isoformat()
    audit = {"schema": SCHEMA, "recorded_at": stamp, "issue": ISSUE, "what": WHAT, "basis": BASIS, "stamp": STAMP,
             "edits": edits, "rows": rows, "counts": counts_of(edits, rows), "invariants": report,
             "earlier_records": EARLIER_RECORDS, "inputs": INPUTS, "outputs": {PRIMARY: sha(output)},
             "recipe_sha256": recipe_pins(), "qualification": QUALIFICATION, "reversal": REVERSAL}
    _publish(root, CHANGES, encoded(audit))
    _publish(root, PRIMARY, output)
    return verify(root)[0]


def undo(root=ROOT):
    root = Path(root)
    audit = json.loads((root / CHANGES).read_bytes())
    current = _raw(root, PRIMARY)
    if current != _current(root):
        raise ValueError("Undo later changes before the Proclus re-anchored places record: " + PRIMARY)
    now = state(root)
    if now == "changed":
        raise ValueError("Undo later changes before the Proclus re-anchored places record: " + PRIMARY)
    if now == "active":
        _publish(root, PRIMARY, strip(current, audit["rows"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=["apply", "verify", "undo"])
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--places", type=Path, help="the places file (a first apply only)")
    parser.add_argument("--recorded-at")
    args = parser.parse_args()
    if args.mode == "apply":
        result = apply(args.root, places=args.places.read_bytes() if args.places else None,
                       recorded_at=args.recorded_at)
    elif args.mode == "verify":
        if not recorded(args.root):
            raise SystemExit("The Proclus re-anchored places record is not applied: nothing to verify")
        result = verify(args.root)[0]
    else:
        result = undo(args.root)
    if result:
        print(json.dumps({"counts": result["counts"], "invariants": result["invariants"]}, ensure_ascii=False,
                         indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
