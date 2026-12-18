#!/usr/bin/env python3
"""Serve each page of Proclus, In Timaeum vols. 2 and 3 once.

`data/corpus/proclus.in-platonis-timaeum-commentaria.jsonl` held volumes 2 and 3 of Diehl's Teubner edition
(1904, 1906) twice, as two OCR readings of the same Internet Archive scans: the first, whole-page reading (rows
5507-12536, edition `qwen36-proclus_timaeus_v1`, which is also volume 1's label) and the single-column reading (rows
12537-16372, `qwen36-proclus_timaeus_v2-singlecol` and `-v3-singlecol`). 2,415 loci named rows of both, and a
reader resolved each to the first. This record serves each scan page once:

- Each page of vols. 2-3 that both readings hold keeps the title and body rows of one reading, chosen by criteria
  fixed and posted before they were measured (`decisions` in changes.json). The first reading's running head,
  which gives the book and the Timaeus reference and on some pages Diehl's printed page number, stays beside a
  single-column body, and the apparatus rows of the reading the decisions name for the apparatus are served,
  whichever reading keeps the body. An apparatus at the end of a body row goes with that row, so where the reading
  named for the apparatus has its apparatus only inside a body row that is not served, the page serves no
  apparatus (`counts.apparatus_inside_rows_not_served`). No row is split, joined or changed in its text.
- A page the criteria could not decide (a gap: `flags` holds "gap", or `decided.final` is "gap") keeps the first
  reading's rows as they were served, without the single-column rows; the record lists it under `gaps.pages`.
- A first-reading row that stays served keeps its locus. A single-column row that stays served on a page both
  readings hold takes its line number plus 100 (`v2_0010.1` becomes `v2_0010.101`); on a page only it holds, it
  keeps its locus.
- The rows not served go whole to one secondary file per reading (`…first-reading.jsonl`,
  `…single-column-reading.jsonl`), with `rank`, `secondary_reason` and `kept_reading`. The first reading's rows
  of vols. 2-3, served or not, take the labels `qwen36-proclus_timaeus_v2-fullpage` and `-v3-fullpage`; volume 1
  and the single-column rows keep theirs. The secondary file of 9 August 2026 (`…duplicate-read.jsonl`) is read
  only and not changed.
- The index of vol. 3 prints pp. 470-476 and 478 twice in the scan (scan pages 487-493 and 495, again at 497-503 and
  505). Where the collapse rule of 9 August 2026 holds for a pair, the copy with the lower net attested score goes
  to the first-reading secondary file.
- Every locus served before that no longer names its row has a passage alias: to the same row under its new locus,
  or to the literal row in its secondary file with `current`, the served row where the first run of five base
  tokens of the old row that the served page holds exactly once begins (no `current` where none does).

`apply --decisions FILE` takes the decisions file by path, checks it against DECISIONS_SHA256, and copies its public
part into changes.json; verify, undo, peel and alias_fragment read only the public record. The exact original bytes
are archived, and undo restores them.

The decision interface. The decisions file is JSON. The record keeps only these fields of it (anything else stays
private):
  rule                    {"sha256": the sha256 of the posted rule's full text, "posted": "YYYY-MM-DD",
                          "criteria_sha256": the sha256 of its frozen criteria}
  pages                   {page id (`proclus_timaeus_v2_0010`): {
                             "body": "A" | "B"            the reading whose title and body rows are served,
                             "basis": str                 why (margin, gate G1, tie rule, scan check, ...),
                             "apparatus": "A" | "B" | "none"   the reading whose apparatus rows are served,
                             "classes": {"A": {line: "head" | "title" | "body" | "apparatus"}, "B": {...}}
                                                          every row of the page, by its line number,
                             optional: "measures", "sample", "pc1", "pc2", "flags", "printed_page",
                                       "apparatus_runs_not_served", "decided" ({"final": "A" | "B" | "gap", ...}),
                                       "served" ({"A": [lines], "B": [lines]}, which must equal what the rules
                                       below serve),
                                       "composition" ({reading: {"served", "apparatus", "pc1", "pc2",
                                       "apparatus_runs_not_served", ...}}: the page composed under each body; the
                                       record keeps the three checks of the composition under the page's body,
                                       which must serve the page's rows, and nothing else of it; a gap page is
                                       not composed and keeps none)}}
                          for every page of vols. 2-3 that either reading holds. A is the first reading, B the
                          single-column reading.
  repeated_printed_pages  {printed page: {"copies": [two page ids], "keeps": page id, "scores": {page id: int},
                          "post_condition": {"holds": bool, ...}}}
  optional                "tie_rule", "validation_samples", "gaps" (where it names pages, exactly the gap pages)

A gap page is a page both readings hold whose `flags` holds "gap" or whose `decided.final` is "gap"; where a page
has both fields they must agree. Its body is the first reading's, and it serves no single-column row.

The rows a page serves follow from it: on a page one reading holds, all its rows (none, for the losing copy of a
repeated index page whose post-condition holds); on a page both hold, the body reading's title and body rows, its
head row (or, where it has none and the body is B, A's head row), and the apparatus rows of the apparatus reading.
Within a page the served rows run head, then title and body rows in numeric line order, then apparatus rows in
numeric line order.

Records written before this one (the 9 August collapse, and the later records on this file) pin its earlier bytes.
`peel` is their read adapter: for a file of this record that is exactly its postimage, it returns the archived
bytes the file had before (none for a file this record created).

Records written after this one on its outputs name their own read adapters in
scripts/proclus_timaeus_later_records.py, which this record's recipe pin does not cover. The record and its
consumers (the work index, the served-loci check, the source registry) read each output through them, as the
record left it, and so does `peel`; `apply` and `undo` refuse while one of them sits on an output. A later change
that names no adapter there reads as itself, and every consumer refuses it.

The published copy of changes.json leaves out `recipe_sha256` (the export drops recipe pins); verify accepts the
record without it, and where it is given it must be this script's sha256.

    python3 scripts/repair_proclus_timaeus_readings.py apply --decisions FILE
    python3 scripts/repair_proclus_timaeus_readings.py verify|undo
"""
from __future__ import annotations

import argparse
import base64
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import datetime, timezone
from functools import lru_cache
import gzip
import hashlib
import importlib
import io
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
WORK = "proclus.in-platonis-timaeum-commentaria"
PRIMARY = f"data/corpus/{WORK}.jsonl"
AUGUST = f"data/corpus_secondary/{WORK}.duplicate-read.jsonl"
FIRST = f"data/corpus_secondary/{WORK}.first-reading.jsonl"
SINGLE = f"data/corpus_secondary/{WORK}.single-column-reading.jsonl"
AUDIT = "data/corpus_changes/proclus-in-timaeum-two-readings"
FRAGMENT = AUDIT + "/passage-aliases.json"
RECORDS = AUDIT + "/records.jsonl.gz"
LOCUS_MAP = f"data/corpus_changes/{WORK}.locus-map.two-readings.json"
INPUTS = {PRIMARY: "d2313871bc79b1ebd33f355113aa1131544030384a0752ab1180ab0065326062"}
# Read, never written: the 9 August 2026 second readings of six reshot leaves (21 first-reading rows, which keep
# their label, and 42 single-column rows).
READ_ONLY = {AUGUST: "70aec4ddbbec43e4ac7498a1f2b51dabbd616b7ee54b633bf8c38d2f9e5838ff"}
INPUT_ROWS = 16373
VOLUME_ONE, FIRST_READING, SINGLE_COLUMN = range(0, 5507), range(5507, 12537), range(12537, 16373)
# The decisions file the record was applied from, by its sha256 (the final decisions of 15 December 2026).
DECISIONS_SHA256 = "b622cf9dd8ce5bf2bc6851ee3ffe59a6ffaaa55e0a53b06c4f816e3c006ae396"
# The public corpus issue the record answers.
ISSUE = "https://github.com/open-greek/open-greek-corpus/issues/177"
SCHEMA = "proclus-in-timaeum-two-readings-v1"
SHIFT = 100
LOCUS = re.compile(r"proclus_timaeus_(v[123])_(\d{4})\.(\d+)\Z")
LABEL_V1 = "qwen36-proclus_timaeus_v1"
LABELS = {"A": {"v2": "qwen36-proclus_timaeus_v2-fullpage", "v3": "qwen36-proclus_timaeus_v3-fullpage"},
          "B": {"v2": "qwen36-proclus_timaeus_v2-singlecol", "v3": "qwen36-proclus_timaeus_v3-singlecol"}}
NAMES = {"A": "first-reading", "B": "single-column-reading"}
SECONDARY_FILES = {"A": FIRST, "B": SINGLE}
CLASSES = ("head", "title", "body", "apparatus")
GROUP = {"head": 0, "title": 1, "body": 1, "apparatus": 2}
STREAM = {"head": "head", "title": "body", "body": "body", "apparatus": "apparatus"}
SECONDARY_FIELDS = ("rank", "secondary_reason", "kept_reading", "repeats_scan_page")
# The runs of base tokens an alias's `current` is found by: the longest first, never shorter than the row.
ANCHOR = (5, 4, 3)
PAGE_FIELDS = ("body", "basis", "apparatus", "classes", "measures", "sample", "pc1", "pc2", "flags", "printed_page",
               "apparatus_runs_not_served", "decided", "served")
PAGE = re.compile(r"proclus_timaeus_v[23]_\d{4}\Z")
PLAN_FIELDS = ("rule", "pages", "repeated_printed_pages", "tie_rule", "validation_samples", "gaps")
# The checks after composition that the record keeps from a page's `composition` under its body.
COMPOSED_CHECKS = ("pc1", "pc2", "apparatus_runs_not_served")
# The module that names the read adapters of the records written after this one on its outputs.
LATER_RECORDS = "proclus_timaeus_later_records"
# The public record names no file outside the public tree, no local directory, no issue by bare number, no
# repository but the public corpus's, and no reader session.
PUBLIC_TOP = frozenset({"data", "scripts", "docs"})
URL = re.compile(r"https?://[^\s\"]+")
PATHS = re.compile(r"(?<![\w/.~:-])([A-Za-z_][\w-]*)/(?:[\w.-]+/)*(?:[\w.-]+\.(?:jsonl?|py|md|txt|gz|sh|png|jpe?g|pdf"
                   r"|tsv|csv)\b|[\w.-]+/)")
PRIVATE = (re.compile(r"(?<![\w.])(?:~/|/(?:home|tmp|Users|root|mnt|var|opt)/)|\.local/"),
           re.compile(r"(?<![\w&#])#\d+\b"),
           re.compile(r"github\.com[/:](?!open-greek/)[\w.-]+|git@", re.I),
           re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b|\bsessions?\b", re.I))
SOURCE = {
    "v2": {"item": "diehl-procli-diadochi-in-platonis-timaevm-commentaria-gr-lat-t.-2-1904",
           "url": "https://archive.org/details/diehl-procli-diadochi-in-platonis-timaevm-commentaria-gr-lat-t.-2-1904",
           "pdf_md5": "b62052f946c748fb020d5d12cc3b228e", "pdf_sha1": "5e66e999adc306128212c990750cff3f8a4b2714"},
    "v3": {"item": "diehl-procli-diadochi-in-platonis-timaevm-commentaria-gr-lat-t.-3-1906",
           "url": "https://archive.org/details/diehl-procli-diadochi-in-platonis-timaevm-commentaria-gr-lat-t.-3-1906",
           "pdf_md5": "d64e5132926b19f5106131bcead3659c", "pdf_sha1": "aa88c261bb5483bcfc34c74f6c96449d36abf2f6"},
    "title": "Procli Diadochi in Platonis Timaeum commentaria, ed. E. Diehl, vols. 2 (1904) and 3 (1906), Leipzig: "
             "Teubner",
    "scan_page": "A locus page N is page N of the volume's PDF, Internet Archive leaf n{N-1}; it is not Diehl's "
                 "printed page, which the first reading's running heads carry.",
}
READINGS = {
    "A": {"name": "first reading", "label_before": LABEL_V1, "labels_after": LABELS["A"],
          "made": "Qwen3.6-27B re-OCR of the whole page (running head, text and apparatus in page order), July 2026; "
                  "its settings are not recorded. It was served under volume 1's label."},
    "B": {"name": "single-column reading", "labels": LABELS["B"],
          "made": "Qwen3.6-27B OCR of one crop of the text block, the running head and page number dropped, July "
                  "2026 (data/ocr_provenance/proclus.in-platonis-timaeum-commentaria.json)."},
}
CRITERIA = (
    "Which reading keeps the body of a page both readings hold was decided by criteria fixed and posted, with their "
    "sha256, before anything they decide was measured. Per page: U, the reading's words that the corpus's non-OCR text "
    "does not attest, inside the places where the two readings differ; J, junk tokens in the reading's body (a hyphen "
    "between Greek letters inside a row, a token mixing scripts, markup, uncomposed combining marks, bare margin "
    "numerals and letters); S = U + J. The reading with fewer by at least T = max(3, 1% of the page's Greek body "
    "words) keeps the body. Three gates take the body from a reading that has lost its marks, repeats a block of its "
    "own page, or lacks a block the other has. Pages within the margin (close pages) all follow one rule, set by a "
    "sample of 16 of them read on the page image by two independent blind readers, a third reading where they "
    "differed; without a clear result they keep the first reading. Two further samples of 8 pages each, read the same "
    "way, tested the margin decisions that the junk count made; a page read in a sample keeps the reading with fewer "
    "errors at its settled places, junk included. The first reading's running head is kept beside a single-column body "
    "where that reading has none. The apparatus rows of a reading that alone has an apparatus of at least 8 tokens are "
    "kept whichever reading keeps the body, and one of fewer tokens only with the body; where both readings have an "
    "apparatus, the body reading's is kept, unless the other's has at least 1.5 times the tokens and the body "
    "reading's apparatus is not at the end of a body row. An apparatus at the end of a body row goes with that row: it "
    "is served only where the row is. Each composed page is checked for runs of 8 or more base tokens served twice "
    "(PC1) and for blocks of body text of a row not served that the served page lacks where the two are aligned "
    "(PC2); apparatus runs that the served page lacks do not hold a page, and the record lists those the check found "
    "(the check missed some, which the record names). Pages that fail a gate on both sides, whose readings overlap "
    "too little or in another order, or that fail a check after composition were held and read the same way, and keep "
    "the first reading's rows without the single-column rows where the reading could not settle them (gaps).")
# What the codes and fields of `decisions` stand for. The section numbers are those of the posted rule, whose full
# text is not published; `criteria` gives its terms in words.
LEGEND = {
    "A, B": "A is the first, whole-page reading; B the single-column reading.",
    "classes": "Each row of each reading by its line number: head (the running head), title, body or apparatus.",
    "measures": "Per reading X: U, X's Greek words that the corpus's non-OCR text does not attest, inside the places "
                "where the two readings' body base tokens differ (U_words lists them); J, X's junk tokens, by kind in "
                "J_items; S = U + J; n, X's Greek body words; k3, those of 3 or more letters, and k0, those of them "
                "with no accent and no breathing (K = k0/k3); app, X's apparatus tokens; tail, whether X's apparatus "
                "ends a body row; head_rows, X's running-head rows; n2_tokens and base_tokens, X's body tokens, and "
                "those left once marks, punctuation and case are removed. For the page: W2 = n(A) + n(B) and W = "
                "W2/2; T = max(3, 1% of W rounded up); delta = S(A) - S(B) and delta_U = U(A) - U(B); gates, the "
                "gates each reading trips, and gate_opcodes, the aligned blocks that trip them (p and q base tokens "
                "of the reading and of the other, r or r' of them repeating their own page); overlap: n, both "
                "bodies' base tokens, M, A's tokens in aligned runs, I, the tokens both share as bags, and the flags "
                "low_overlap (2M/n < 0.6) and order_differs (2(I - M)/n >= 0.06).",
    "margin": "A page whose S differs by T or more: delta >= T keeps B, delta <= -T keeps A (section 2.4).",
    "G1, G2, G3": "The gates (section 2.3); a reading that trips one loses the body. G1, marks lost: K(X) >= 0.25 "
                  "while K(Y) < 0.10. G2, repeated text: a body block of 20 or more base tokens more than the other "
                  "reading, half or more of it repeating runs of 6 of the reading's own page. G3, body loss: a body "
                  "block of 8 or more base tokens of the other reading that this one lacks, less than half of it "
                  "repeating the other's page.",
    "§2.6": "A close page (|delta| < T) follows the tie rule that the sample of 16 close pages set (`tie_rule`).",
    "M_A, M_B": "The two samples of 8 margin pages each (`validation_samples`), among the margin pages that the "
                "junk count decided (U alone would not have reached T) for A (M_A) and for B (M_B).",
    "A3": "A page read in one of the three samples keeps the reading with the lower E at its settled places, where it "
          "has 5 or more and E(A) differs from E(B); otherwise its sample's rule decides it.",
    "A4": "Each sample's test computed again without the places whose two forms differ only in a breathing where the "
          "settled form has the smooth one.",
    "sample": "A page read in a sample: its settled places (two blind readings agree on the print); e(X), those where "
              "X's form is not the print; J(X), X's junk tokens; E = e + J. On a held page, L(X), the tokens of the "
              "settled lines of a blind transcription that X lacks, and errors = e + L.",
    "H1, H2, §2.8": "Held pages: H1 where both readings trip a gate or an overlap flag holds, H2 where the composed "
                    "page fails PC1 or PC2. A held page is read like a sample; one the reading cannot settle (fewer "
                    "than 5 settled places and lines, equal errors, or a check failed again) is a gap.",
    "PC1, PC2": "The checks after composition (section 2.7). PC1: no run of 8 or more base tokens occurs twice on the "
                "served page unless it occurs twice on the body reading's own page. PC2, as checked: the body base "
                "tokens of the rows not served are aligned with the served page, and no aligned block has 8 or more "
                "of them more than the served page there, less than half of them repeating runs of 6 of their own "
                "page, unless the block occurs whole elsewhere on the served page (the measure of G3). Where the two "
                "readings vary, a run of 8 of the other reading is often not on the served page word for word; such "
                "variants are not body text lost, and PC2 does not count them. `apparatus_runs_not_served` lists the "
                "apparatus runs that the same check found the served page lacks, which do not hold a page (excess: "
                "how many base tokens more the run has than the served page there; repeated: how many of them repeat "
                "runs of 6 of their own page; text: its first 12 base tokens). The check aligned the apparatus not "
                "served with the whole served page, body included, so it missed a run whose numerals, sigla and "
                "short words align with tokens scattered over the body, most often at the start or end of an "
                "apparatus; `apparatus_runs_the_check_missed` names those found since.",
    "§2.9": "Pages that only one reading holds, and the repeated index pages of vol. 3 "
            "(`repeated_printed_pages`).",
    "decided": "D, the body the measures alone gave, before any sample was read (null on close and held pages, and "
               "left out of the published copy there); final, the body served, or gap; by, the rule that decided "
               "it.",
    "as served today": "The decisions were written before this record was applied, and their words keep that day: "
                       "\"A as served today\" (`gaps`, and the basis of a held page) is the first reading's rows as "
                       "they were served before this record.",
}
QUALIFICATION = (
    "A choice between two machine readings of the same scan page, made whole row by whole row. No row's text is "
    "changed: a served row is a row of the input with only its edition label (first reading) or its line number "
    "(single-column reading on a page both readings hold) changed. It certifies no spelling of either reading.")
REVERSAL = ("python3 scripts/repair_proclus_timaeus_readings.py undo restores the exact original files and removes the "
            "ones the record created; it refuses while a later change sits on an output. Derived indexes, "
            "registries and reports are then rebuilt normally.")
REASONS = {
    "A": ("one of two OCR readings of this scan page (the first, whole-page reading). The corpus serves each page "
          "once; the rows not served are kept here out of the served counts (the rule of 2026-08-09: nothing is "
          "served twice). Written by scripts/repair_proclus_timaeus_readings.py; the choice for the page is recorded "
          f"in {AUDIT}/changes.json."),
    "B": ("one of two OCR readings of this scan page (the single-column reading). The corpus serves each page once; "
          "the rows not served are kept here out of the served counts (the rule of 2026-08-09: nothing is served "
          "twice). Written by scripts/repair_proclus_timaeus_readings.py; the choice for the page is recorded in "
          f"{AUDIT}/changes.json."),
    "repeat": ("a second OCR reading of printed page {printed} of the index of vol. 3, which scan page {page} repeats; "
               "the corpus serves scan page {keeps}. Kept here out of the served counts (the rule of 2026-08-09) by "
               f"scripts/repair_proclus_timaeus_readings.py ({AUDIT}/changes.json)."),
}
GAPS = {
    "scan_pages_no_reading_has": {
        "v2": [1, 2, 4, 5, 6, 329, 332],
        "v3": [1, 2, 3, 4, 7, 8, 11, 12, 13, 14, 384, 387, 389, 390, 391, 392, 474],
        "note": "Scan pages that neither reading holds, served or not, nor the file before the 13 July 2026 ingest: "
                "front matter; vol. 2 scan pages 329 and 332, printed pp. 321 and 324 of the Scholia; and vol. 3 "
                "scan pages 384, 387, 389-392 and 474, printed pp. 368, 371, 373-376 and 458 of the index. Reading "
                "them would be new OCR."},
    "scan_pages_deleted_on_13_july_2026": {
        "v2": [339], "v3": [377, 393, 412, 436, 447, 466, 467, 473, 479, 485, 527],
        "note": "Pages served until the 13 July 2026 ingest replaced the file, and held by no reading since. This "
                "record does not restore them; they come back with a record of their own."},
    "second_copies_deleted_on_13_july_2026": {
        "v3": [496, 504],
        "note": "Two more pages of the vol. 3 index served until the 13 July 2026 ingest and held by no reading since. "
                "The scan repeats the index there, and they are the second copies of scan pages 486 and 494, which "
                "are served. Page 496 repeats page 486: 261 of its 291 runs of five base tokens are on page 486. "
                "Page 504 has 179 tokens against page 494's 126, and only 86 of its 175 runs of five base tokens are "
                "on page 494, so it may hold index entries that page lacks. Each page's rows are taken in numeric "
                "line order. This record does not restore them."},
    "vol2_printed_pages_148_149": "Absent from the Internet Archive scan of vol. 2; other copies of the volume hold "
                                  "them.",
    "reshot_leaves": "Scan pages 20, 23, 41 and 42 of vol. 2 and 36 and 37 of vol. 3 are reshoots of their "
                     "neighbours; both readings of them stay in the 9 August 2026 secondary file.",
}
# The apparatus runs the served page lacks that the check after composition missed (see the legend, "PC1, PC2").
# Found after the decisions were final, by the same alignment with the served page's apparatus alone; they change no
# decision.
APPARATUS_RUNS_MISSED = {
    "note": "The check after composition aligned the apparatus not served with the whole served page, body included. "
            "It missed a run whose numerals, sigla and short words align with tokens scattered over the body, most "
            "often one at the start or end of an apparatus, so `apparatus_runs_not_served` does not hold every "
            "apparatus run the served page lacks. Aligned the same way with the served page's apparatus alone, the "
            "apparatus not served gives the 10 pages of `counts.pages_apparatus_runs_not_served` and the runs below "
            "(`pages`: the reading, its lines, the excess and the first 12 base tokens, as in "
            "`apparatus_runs_not_served`). On vol. 2 p. 259 a second run of 11 base tokens, none of whose runs of "
            "three is on the served page, is found only that way (`tokens`). Vol. 2 p. 308 and vol. 3 p. 118 serve "
            "no apparatus (`counts.apparatus_inside_rows_not_served`). The same alignment also gives vol. 2 pp. 268 "
            "and 271 (`served_as_body`), where the run is body text that the division of a row into body and "
            "apparatus took for apparatus; the served page holds it as body. The decisions stand as checked; "
            "serving these runs is left to a later record.",
    "pages": {
        "proclus_timaeus_v2_0067": [{"reading": "A", "lines": [30], "excess": 13,
                                     "text": "10 ss cf or chald 31 14 η ll 15 εκεινων p …"}],
        "proclus_timaeus_v2_0242": [{"reading": "B", "lines": [2], "excess": 23,
                                     "text": "1 ωσ mp 2 primum ο om q tertium del kroll 2s …"}],
        "proclus_timaeus_v2_0259": [{"reading": "A", "lines": [3], "excess": 10,
                                     "text": "1 αποφανη pq αποφηνη s demonstrare cernuit th 2 in"},
                                    {"reading": "A", "lines": [3], "tokens": 11,
                                     "text": "s om pq aliud ens quod i αλλο ον ο th"}],
        "proclus_timaeus_v2_0308": [{"reading": "A", "lines": [1], "excess": 26,
                                     "text": "q d 14 cf or chald 65 18 αμερωσ κοινον ll 24 …"}],
        "proclus_timaeus_v3_0118": [{"reading": "A", "lines": [6], "excess": 16,
                                     "text": "5 τον νοητον d 6s προσ εαυτον δε d 5 7 αυτω …"}],
        "proclus_timaeus_v3_0181": [{"reading": "A", "lines": [3], "excess": 14,
                                     "text": "1 ν om q post διωρισεν 9 q post ν 11 d …"}],
        "proclus_timaeus_v3_0200": [{"reading": "A", "lines": [15], "excess": 11,
                                     "text": "2 possis αρχαισ sed cf p 185 21 i 396 29"}],
        "proclus_timaeus_v3_0284": [{"reading": "B", "lines": [2, 3], "excess": 9,
                                     "text": "2 αυτων ll 6 η δη ll ηδη plat"}],
    },
    "served_as_body": {
        "proclus_timaeus_v2_0268": {"reading": "A", "lines": [1], "excess": 25,
                                    "text": "e δεξιον η αριστερον κινεισθαι τι και επι δεξια και επ αρι …"},
        "proclus_timaeus_v2_0271": {"reading": "B", "lines": [1], "excess": 13,
                                    "text": "e επτα κυκλουσ εναντιωσ πωσ αλληλοισ φερομενουσ ειτε ωσ 265 p q …"},
    },
}
# The places the three samples' tests rest on. A place was read only on a sheet whose boxes an audit of the
# boxes passed; the rest were counted, not read. No floor was set on the share.
SAMPLE_PLACES = {
    "what": "Places of the scored kinds (the kinds the calibration let count), per sample, and how many kept a sheet "
            "(the page images with the place boxed, as the readers saw them). Only the places that kept a sheet "
            "were read, and the tests rest on them; the audit of the boxes took most of the others, and no floor "
            "was set on the share.",
    "close": {"places": 316, "with_a_sheet": 203, "without_by_reason": {"a box failed the audit": 110,
                                                                         "no box could be placed": 2,
                                                                         "the copies' boxes differ in number": 1}},
    "M_A": {"places": 150, "with_a_sheet": 105, "without_by_reason": {"a box failed the audit": 42,
                                                                       "no box could be placed": 2,
                                                                       "the boxed words are unlike the place": 1}},
    "M_B": {"places": 140, "with_a_sheet": 94, "without_by_reason": {"a box failed the audit": 45,
                                                                      "no box could be placed": 1}},
}
EARLIER_RECORDS = {
    f"data/corpus_changes/{WORK}.reocr-coverage.json": (
        "The 13 July 2026 ingest. Its bytes stay as they are. Its note that the 12,558-row volume 1 was kept "
        "unchanged is wrong: 12,558 rows were 5,507 of volume 1 and the first reading's 1,710 rows of vol. 2 and "
        "5,341 of vol. 3, all under volume 1's label, kept by edition label rather than by locus; its 'stubs' were "
        "scattered pages of another pass. Its reversal (restore the file from its parent commit) no longer undoes "
        "anything without undoing every later record first."),
    "data/corpus_changes/ocr.duplicate-read-collapse.json": (
        "The 9 August 2026 collapse of repeated leaves. It compared only neighbouring leaves of one scan, so it never "
        "saw that the two readings repeat each other. Its secondary file is read here and not changed; its 21 "
        "first-reading rows keep the label qwen36-proclus_timaeus_v1."),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode()


def jsonl(rows):
    return b"".join((json.dumps(row, ensure_ascii=False) + "\n").encode() for row in rows)


def local_path(root, name):
    path = Path(name)
    if path.is_absolute() or ".." in path.parts or not path.parts or path.parts[0] != "data":
        raise ValueError("Unsafe Proclus readings path: " + str(name))
    return Path(root) / path


def recipe_pins():
    return {"repair_proclus_timaeus_readings.py": sha(Path(__file__).read_bytes())}


def output_inventory():
    return {PRIMARY, FIRST, SINGLE, FRAGMENT, RECORDS, LOCUS_MAP}


def parts_of(locus):
    """(volume, scan page, line) of a locus."""
    match = LOCUS.fullmatch(locus)
    if not match:
        raise ValueError("Not a Proclus In Timaeum locus: " + str(locus))
    return match.group(1), int(match.group(2)), int(match.group(3))


def page_id(locus):
    volume, page, _ = parts_of(locus)
    return f"proclus_timaeus_{volume}_{page:04d}"


def page_parts(page):
    volume, number = re.fullmatch(r"proclus_timaeus_(v[23])_(\d{4})", page).groups()
    return volume, int(number)


# ---------------------------------------------------------------- base tokens
MARKUP = re.compile(r"<br\s*/?>|</?pg>", re.I)
APOSTROPHE = re.compile(r"[’ʼ᾽'᾿]")
GREEK_LETTER = "Ͱ-Ͽἀ-῿"
IN_ROW_HYPHEN = re.compile(rf"([{GREEK_LETTER}][̀-ͯ]*)-[ \t]*(?=[{GREEK_LETTER}])")
NOT_WORD = re.compile(r"[^\w]")


def base_tokens(text):
    """The row's words without marks: NFC, markup removed, hyphens between Greek letters joined, then accents,
    breathings, iota subscripts, punctuation and case removed (final sigma as sigma)."""
    text = IN_ROW_HYPHEN.sub(r"\1", APOSTROPHE.sub("’", MARKUP.sub(" ", unicodedata.normalize("NFC", text))))
    tokens = []
    for token in text.split():
        bare = "".join(ch for ch in unicodedata.normalize("NFD", token) if not unicodedata.combining(ch))
        bare = NOT_WORD.sub("", unicodedata.normalize("NFC", bare).lower().replace("ς", "σ"))
        if bare:
            tokens.append(bare)
    return tokens


# ---------------------------------------------------------------- input
def parse_input(raw):
    """The input rows, and the rows of vols. 2-3 by page and reading: {page: {"A": {line: index}, "B": {...}}}."""
    rows = [json.loads(line) for line in raw.splitlines()]
    if len(rows) != INPUT_ROWS or jsonl(rows) != raw:
        raise ValueError("Proclus readings input row accounting changed")
    pages = defaultdict(lambda: {"A": {}, "B": {}})
    for index, row in enumerate(rows):
        volume, _, line = parts_of(row["locus"])
        if (row.get("urn") != WORK or row.get("source") != "ocr" or row.get("license") != "PD"
                or any(field in row for field in SECONDARY_FIELDS)):
            raise ValueError("Proclus readings input row identity changed: " + row["locus"])
        if index in VOLUME_ONE:
            if volume != "v1" or row["edition"] != LABEL_V1:
                raise ValueError("Proclus volume 1 rows changed: " + row["locus"])
            continue
        reading = "A" if index in FIRST_READING else "B"
        expected = LABEL_V1 if reading == "A" else LABELS["B"].get(volume)
        if volume == "v1" or row["edition"] != expected:
            raise ValueError("Proclus reading rows changed: " + row["locus"])
        lines = pages[page_id(row["locus"])][reading]
        if line >= SHIFT:
            raise ValueError("A Proclus line number reaches the single-column shift: " + row["locus"])
        if line in lines:
            raise ValueError("A Proclus reading repeats a locus: " + row["locus"])
        lines[line] = index
    return rows, {page: value for page, value in sorted(pages.items(), key=lambda item: page_parts(item[0]))}


# ---------------------------------------------------------------- the decisions
def leaks(value):
    """What in VALUE would name private material in the public record."""
    text = json.dumps(value, ensure_ascii=False)
    found = {match.group(0) for match in PATHS.finditer(URL.sub(" ", text)) if match.group(1) not in PUBLIC_TOP}
    for pattern in PRIVATE:
        found.update(match.group(0) for match in pattern.finditer(text))
    return sorted(found)


def is_gap(entry):
    """Whether a page decision marks a gap: `flags` holds "gap", or `decided.final` is "gap"."""
    flags, decided = entry.get("flags"), entry.get("decided")
    return ((isinstance(flags, list) and "gap" in flags)
            or (isinstance(decided, dict) and decided.get("final") == "gap"))


def composed_checks(page, entry):
    """The checks after composition (PC1, PC2 and the apparatus runs the served page lacks) of the page the decision
    serves, from its `composition` under the page's body, whose served rows and apparatus must be the page's own. A
    decision without `composition` gives none here; a gap page is not composed by the rule and takes none."""
    composition = entry.get("composition")
    if composition is None or is_gap(entry):
        return {}
    chosen = composition.get(entry.get("body")) if isinstance(composition, dict) else None
    if (not isinstance(chosen, dict) or chosen.get("served") != entry.get("served")
            or chosen.get("apparatus") != entry.get("apparatus")
            or any(key not in chosen for key in COMPOSED_CHECKS)):
        raise ValueError("A Proclus page's composition under its body is not the page it serves: " + str(page))
    return {key: deepcopy(chosen[key]) for key in COMPOSED_CHECKS}


def public_plan(document):
    """The public part of a decisions document: the fields the record keeps, with nothing private in them; for a page
    composed under its body, the checks after composition of that composition (`composed_checks`)."""
    if not isinstance(document, dict) or not isinstance(document.get("pages"), dict):
        raise ValueError("The Proclus decisions have no pages")
    plan = {key: deepcopy(document[key]) for key in PLAN_FIELDS if key in document}
    plan["pages"] = {}
    for page, entry in document["pages"].items():
        if not isinstance(entry, dict):
            raise ValueError("A Proclus page decision is not an object: " + str(page))
        public = {key: deepcopy(entry[key]) for key in PAGE_FIELDS if key in entry}
        for key, value in composed_checks(page, entry).items():
            if key in public and public[key] != value:
                raise ValueError(f"A Proclus page gives {key} twice, differently: {page}")
            public[key] = value
        plan["pages"][page] = public
    plan.setdefault("repeated_printed_pages", {})
    found = leaks(plan)
    if found:
        raise ValueError("The public Proclus decisions name private material: " + ", ".join(found))
    return plan


def repeated_losers(plan):
    """{page id of the copy not served: (printed page, page id kept)} for the pairs whose post-condition holds."""
    losers = {}
    for printed, pair in plan["repeated_printed_pages"].items():
        copies, keeps = pair.get("copies"), pair.get("keeps")
        if (not isinstance(copies, list) or len(copies) != 2 or len(set(copies)) != 2 or keeps not in copies
                or not isinstance(pair.get("post_condition"), dict)
                or not isinstance(pair["post_condition"].get("holds"), bool)
                or not isinstance(pair.get("scores"), dict) or set(pair["scores"]) != set(copies)):
            raise ValueError("A repeated Proclus index page is not a pair with a kept copy: " + str(printed))
        if pair["post_condition"]["holds"]:
            loser = next(copy for copy in copies if copy != keeps)
            if loser in losers:
                raise ValueError("A Proclus index page repeats two pages: " + loser)
            losers[loser] = (printed, keeps)
    return losers


def gap_pages(plan, pages):
    """The pages the criteria could not decide: `flags` holds "gap" or `decided.final` is "gap" (both, where both are
    given). Each is a page both readings hold, keeps the first reading's body and serves no single-column row; where
    the decisions' `gaps` names pages, it names exactly these."""
    found = []
    for page, entry in plan["pages"].items():
        flags, decided = entry.get("flags"), entry.get("decided")
        by_flag = "gap" in flags if isinstance(flags, list) else None
        by_decision = decided.get("final") == "gap" if isinstance(decided, dict) else None
        if by_flag is not None and by_decision is not None and by_flag != by_decision:
            raise ValueError("A Proclus page's flags and final decision disagree on a gap: " + page)
        if not (by_flag or by_decision):
            continue
        if page not in pages or not (pages[page]["A"] and pages[page]["B"]) or entry.get("body") != "A":
            raise ValueError("A Proclus gap is not a page both readings hold, kept on the first reading: " + page)
        found.append(page)
    listed = {key for key in plan.get("gaps", {}) if PAGE.fullmatch(str(key))} if isinstance(plan.get("gaps"),
                                                                                              dict) else set()
    if listed and listed != set(found):
        raise ValueError("The Proclus decisions list other gap pages than their pages mark")
    return sorted(found, key=page_parts)


def composition(plan, pages):
    """Validate the decisions against the input pages; {page: {"A": {line: (class, served)}, "B": {...}}}."""
    if set(plan["pages"]) != set(pages):
        missing, extra = sorted(set(pages) - set(plan["pages"])), sorted(set(plan["pages"]) - set(pages))
        raise ValueError(f"The Proclus decisions do not cover the pages: missing {missing[:3]}, extra {extra[:3]}")
    rule = plan.get("rule")
    if (not isinstance(rule, dict) or not re.fullmatch(r"[0-9a-f]{64}", str(rule.get("sha256")))
            or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(rule.get("posted")))):
        raise ValueError("The Proclus decisions do not name their posted rule")
    losers = repeated_losers(plan)
    gaps = gap_pages(plan, pages)
    for loser, (_, keeps) in losers.items():
        if (loser not in pages or keeps not in pages or pages[loser]["B"] or pages[keeps]["B"]
                or not pages[loser]["A"] or not pages[keeps]["A"]):
            raise ValueError("A repeated Proclus index page is not a page of the first reading alone: " + loser)
    plans = {}
    for page, rows in pages.items():
        entry = plan["pages"][page]
        present = [reading for reading in "AB" if rows[reading]]
        classes = entry.get("classes")
        if not isinstance(classes, dict) or set(classes) - {"A", "B"}:
            raise ValueError("Proclus page classes are not given by reading: " + page)
        for reading in "AB":
            given = classes.get(reading, {})
            if ({str(line) for line in rows[reading]} != set(given)
                    or any(value not in CLASSES for value in given.values())):
                raise ValueError(f"Proclus page classes do not cover the rows of {reading}: {page}")
        body, apparatus = entry.get("body"), entry.get("apparatus")
        if (body not in present or apparatus not in ("A", "B", "none") or not isinstance(entry.get("basis"), str)
                or not entry["basis"]):
            raise ValueError("A Proclus page decision is incomplete: " + page)
        served = {"A": {}, "B": {}}
        if page in losers:
            if body != "A":
                raise ValueError("A repeated Proclus index page names a body other than the first reading: " + page)
            for line in rows["A"]:
                served["A"][line] = (classes["A"][str(line)], False)
        elif len(present) == 1:
            for line in rows[body]:
                served[body][line] = (classes[body][str(line)], True)
        else:
            heads = {reading: [line for line in rows[reading] if classes[reading][str(line)] == "head"]
                     for reading in "AB"}
            head = body if heads[body] else ("A" if body == "B" and heads["A"] else None)
            for reading in "AB":
                for line in rows[reading]:
                    cls = classes[reading][str(line)]
                    if cls == "head":
                        keep = reading == head
                    elif cls == "apparatus":
                        keep = reading == apparatus
                    else:
                        keep = reading == body
                    served[reading][line] = (cls, keep)
        if page in gaps and any(keep for _, keep in served["B"].values()):
            raise ValueError("A Proclus gap page would serve a single-column row: " + page)
        if "served" in entry:
            given = entry["served"]
            if (not isinstance(given, dict) or set(given) - {"A", "B"}
                    or any(sorted(int(line) for line in given.get(reading, []))
                           != sorted(line for line, (_, keep) in served[reading].items() if keep)
                           for reading in "AB")):
                raise ValueError("The served rows the Proclus decisions list differ from their rules: " + page)
        plans[page] = served
    return plans, losers


# ---------------------------------------------------------------- build
def _order(item):
    _, line, cls = item
    return GROUP[cls], line


def secondary_row(row, reading, page, kept, loser):
    """The literal row as its secondary file keeps it: the first reading relabelled, and the secondary fields.
    `kept` is the reading whose rows of the same kind (head; title and body; apparatus) the page serves, or None."""
    out = dict(row)
    if reading == "A":
        out["edition"] = LABELS["A"][parts_of(row["locus"])[0]]
    out["rank"] = "secondary"
    if loser is not None:
        printed, keeps = loser
        out["secondary_reason"] = REASONS["repeat"].format(printed=printed, page=page_parts(page)[1],
                                                           keeps=page_parts(keeps)[1])
        out["kept_reading"] = NAMES["A"]
        out["repeats_scan_page"] = page_parts(keeps)[1]
    else:
        out["secondary_reason"] = REASONS[reading]
        out["kept_reading"] = NAMES[kept] if kept else "none"
    return out


def anchor_sizes(count):
    """The run lengths tried for a row of COUNT base tokens, longest first: 5, 4 and 3, or the whole of a row of
    fewer than three."""
    return sorted({min(size, count) for size in ANCHOR}, reverse=True) if count else []


def find_anchor(tokens, scopes):
    """Where the dropped row's text starts on the served page: the earliest run of the row's base tokens, of 5, 4 or
    3 tokens (the whole of a shorter row), that one scope of the served page holds exactly once, trying the scopes
    in order. {scope, at (the run's position in the row), length, row (the served locus where the run begins),
    row_at (its position there)}, or None."""
    sizes = anchor_sizes(len(tokens))
    for name, stream in scopes:
        flat = [(key, at, token) for key, words in stream for at, token in enumerate(words)]
        seen = defaultdict(list)
        for size in sizes:
            for i in range(len(flat) - size + 1):
                seen[tuple(token for _, _, token in flat[i:i + size])].append(i)
        for start in range(len(tokens)):
            for size in sizes:
                if start + size > len(tokens):
                    continue
                found = seen.get(tuple(tokens[start:start + size]), [])
                if len(found) == 1:
                    key, at, _ = flat[found[0]]
                    return {"scope": name, "at": start, "length": size, "row": key, "row_at": at}
    return None


def build(root, before, plan, *, recorded_at):
    """The record's outputs from the archived input and the public decisions alone."""
    for name, pin in INPUTS.items():
        if not isinstance(before.get(name), bytes) or sha(before[name]) != pin:
            raise ValueError("Proclus readings input differs from its pin: " + name)
    rows, pages = parse_input(before[PRIMARY])
    plans, losers = composition(plan, pages)
    gaps = gap_pages(plan, pages)
    served_rows, secondary = [], {"A": [], "B": []}
    placement = {}  # input index -> (path, locus after)
    page_summary, composed, inside = {}, [], {}
    for page, rows_of_page in pages.items():
        shared = bool(rows_of_page["A"]) and bool(rows_of_page["B"])
        keep, drop = [], {"A": [], "B": []}
        for reading in "AB":
            for line, index in rows_of_page[reading].items():
                cls, served = plans[page][reading][line]
                (keep if served else drop[reading]).append((reading, line, cls))
        keep.sort(key=_order)
        serving = defaultdict(set)
        for reading, _, cls in keep:
            serving[STREAM[cls]].add(reading)
        if any(len(readings) > 1 for readings in serving.values()):
            raise ValueError("A Proclus page would serve one kind of row from both readings: " + page)
        for reading in "AB":
            drop[reading].sort(key=_order)
        for reading, line, cls in keep:
            index = rows_of_page[reading][line]
            row = dict(rows[index])
            if reading == "A":
                row["edition"] = LABELS["A"][parts_of(row["locus"])[0]]
            elif shared:
                volume, number, _ = parts_of(row["locus"])
                row["locus"] = f"proclus_timaeus_{volume}_{number:04d}.{line + SHIFT}"
            served_rows.append((page, cls, index, row))
            placement[index] = (PRIMARY, row["locus"])
        for reading in "AB":
            for _, line, cls in drop[reading]:
                index = rows_of_page[reading][line]
                kept = next(iter(serving.get(STREAM[cls], ())), None)
                row = secondary_row(rows[index], reading, page, kept, losers.get(page))
                secondary[reading].append((page, cls, index, row))
                placement[index] = (SECONDARY_FILES[reading], row["locus"])
        readings_served = {reading for reading, _, _ in keep}
        apparatus_served = next(iter(serving.get("apparatus", ())), "none")
        entry = plan["pages"][page]
        named = entry["apparatus"]
        if shared and page not in gaps and named not in ("none", entry["body"]) and apparatus_served == "none":
            # The reading named for the apparatus has it only at the end of a body row, which the page does not
            # serve; the body reading's own apparatus rows, if any, are not served either.
            measures = entry.get("measures", {}).get(named) if isinstance(entry.get("measures"), dict) else None
            inside[page] = {
                "body": entry["body"], "apparatus": named,
                "rows_not_served": {reading: {str(line): cls for _, line, cls in drop[reading]}
                                    for reading in "AB" if drop[reading]},
                **({"apparatus_tokens": measures.get("app"), "at_the_end_of_a_body_row": measures.get("tail")}
                   if isinstance(measures, dict) else {})}
        page_summary[page] = {
            "served": {reading: sum(1 for item in keep if item[0] == reading) for reading in "AB"},
            "secondary": {reading: len(drop[reading]) for reading in "AB"},
            "composed": len(readings_served) == 2,
            "gap": page in gaps,
            # The reading whose apparatus rows the page serves, or "none" (an apparatus at the end of a served body
            # row is served with it).
            "apparatus_rows_served": apparatus_served,
            # A reading whose served rows the head-body-apparatus order takes out of numeric line order.
            "reordered_by_class": any(
                [line for other, line, _ in keep if other == reading]
                != sorted(line for other, line, _ in keep if other == reading) for reading in "AB")}
        if len(readings_served) == 2:
            composed.append(page)
    primary_rows = rows[:len(VOLUME_ONE)] + [row for _, _, _, row in served_rows]
    new_index = {}
    for position, (_, _, index, _) in enumerate(served_rows):
        new_index[index] = len(VOLUME_ONE) + position
    for reading in "AB":
        for position, (_, _, index, _) in enumerate(secondary[reading]):
            new_index[index] = position
    files = {PRIMARY: jsonl(primary_rows),
             FIRST: jsonl([row for _, _, _, row in secondary["A"]]),
             SINGLE: jsonl([row for _, _, _, row in secondary["B"]])}

    # The served page each page's dropped rows are found in, and its rows' tokens by scope.
    served_by_page = defaultdict(list)
    for page, cls, index, row in served_rows:
        served_by_page[page].append((cls, row["locus"], base_tokens(row["text"])))

    def scopes(page, cls):
        target = losers[page][1] if page in losers else page
        rows_there = served_by_page.get(target, [])
        stream = [(locus, words) for other, locus, words in rows_there if STREAM[other] == STREAM[cls]]
        return [("stream", stream), ("page", [(locus, words) for _, locus, words in rows_there])]

    # Every locus served before names the first row that has it.
    named = {}
    for index in list(FIRST_READING) + list(SINGLE_COLUMN):
        named.setdefault(rows[index]["locus"], index)
    aliases, changes, kinds = {}, [], Counter()
    locus_map, shared_moves = {}, {}  # every single-column row served under a new locus; those whose locus A had
    class_of = {}
    for page, rows_of_page in pages.items():
        for reading in "AB":
            for line, index in rows_of_page[reading].items():
                class_of[index] = (page, reading, plans[page][reading][line][0])
    for index in list(FIRST_READING) + list(SINGLE_COLUMN):
        row = rows[index]
        page, reading, cls = class_of[index]
        path, locus_after = placement[index]
        alias = anchor = None
        if named[row["locus"]] == index and not (path == PRIMARY and locus_after == row["locus"]):
            if path == PRIMARY:
                alias = {"path": PRIMARY, "slug": WORK, "locus": locus_after}
                kinds["renamed"] += 1
                locus_map[row["locus"]] = f"{WORK}:{locus_after}"
            else:
                alias = {"path": path, "slug": WORK, "storage": "secondary", "locus": row["locus"]}
                anchor = find_anchor(base_tokens(row["text"]), scopes(page, cls))
                if anchor is not None:
                    alias["current"] = {"path": PRIMARY, "slug": WORK, "locus": anchor["row"]}
                kind = "index_copy" if page in losers else "secondary"
                kinds[f"{kind}_{'with_current' if anchor else 'landing'}"] += 1
            aliases[row["locus"]] = alias
        elif path == PRIMARY and locus_after != row["locus"]:
            shared_moves[row["locus"]] = f"{WORK}:{locus_after}"
            locus_map[row["locus"]] = f"{WORK}:{locus_after}"
        changes.append({
            "original_path": PRIMARY, "original_index": index, "locus": row["locus"], "reading": reading,
            "page": page, "class": cls, "decision": "served" if path == PRIMARY else "secondary",
            "new_path": path, "new_index": new_index[index], "new_locus": locus_after,
            "edition_before": row["edition"],
            "edition_after": LABELS["A"][parts_of(row["locus"])[0]] if reading == "A" else row["edition"],
            "served_before": named[row["locus"]] == index, "alias": alias, "anchor": anchor,
            "recorded_at": recorded_at, "original_row": row})
    for name in (FIRST, SINGLE):
        loci = [json.loads(line)["locus"] for line in files[name].splitlines()]
        if len(loci) != len(set(loci)):
            raise ValueError("A Proclus secondary file repeats a locus: " + name)
    used = sorted({alias["path"] for alias in aliases.values() if alias.get("storage") == "secondary"})
    files[FRAGMENT] = encoded({"schema_version": 1, "aliases": {WORK: aliases},
                               "secondary_witness_paths": {WORK: used} if used else {}})
    files[RECORDS] = gzip.compress(jsonl(changes), mtime=0)
    files[LOCUS_MAP] = encoded({
        "what": f"locus map of the single-column rows of {WORK} vols. 2-3 that stay served under their line number "
                f"plus {SHIFT}, on pages both OCR readings hold. Written by "
                f"scripts/repair_proclus_timaeus_readings.py with its record in {AUDIT}/changes.json.",
        "date": recorded_at[:10], "source_urn": WORK, "source_sha256_before": INPUTS[PRIMARY],
        "source_sha256_after": sha(files[PRIMARY]), "text_unchanged": True, "locus_map": dict(sorted(
            locus_map.items(), key=lambda item: parts_of(item[0]))),
        "locus_map_note": "Every single-column row served under a new locus, from its old locus: the same row, the "
                          "same text. A correction keyed to the old locus follows its row here where the old locus "
                          "is no longer served. Where the first reading also had the old locus (the loci in "
                          "single_column_rows_at_shared_loci), the old locus's passage alias names the first "
                          "reading's row, which readers resolved it to, and a correction keyed to it may have been "
                          "made on either row.",
        "single_column_rows_at_shared_loci": shared_moves,
        "single_column_rows_at_shared_loci_note": "These loci named the first reading's row before (the first in "
                                                  "the file), so their passage aliases go to that row. The "
                                                  "single-column row that had the same locus is served under the "
                                                  "new one.",
        "reverse": "scripts/repair_proclus_timaeus_readings.py undo"})
    if set(files) != output_inventory():
        raise ValueError("Proclus readings output inventory changed")
    counts = Counter()
    for page, cls, index, row in served_rows:
        reading = class_of[index][1]
        volume = page_parts(page)[0]
        counts[f"served_{volume}_{NAMES[reading]}_rows"] += 1
        counts[f"served_{volume}_{NAMES[reading]}_tokens"] += len(row["text"].split())
    for reading in "AB":
        for page, cls, index, row in secondary[reading]:
            volume = page_parts(page)[0]
            counts[f"secondary_{volume}_{NAMES[reading]}_rows"] += 1
            counts[f"secondary_{volume}_{NAMES[reading]}_tokens"] += len(row["text"].split())
    counts = dict(sorted(counts.items()))
    counts.update({
        "input_rows": len(rows), "input_tokens": sum(len(row["text"].split()) for row in rows),
        "served_rows": len(primary_rows), "served_tokens": sum(len(row["text"].split()) for row in primary_rows),
        "pages": len(pages), "pages_shared": sum(1 for value in pages.values() if value["A"] and value["B"]),
        "pages_composed": len(composed),
        "pages_body": dict(sorted(Counter(plan["pages"][page]["body"] for page in pages
                                          if pages[page]["A"] and pages[page]["B"] and page not in gaps).items())),
        "pages_gap": len(gaps), "gap_pages": gaps,
        "pages_basis": dict(sorted(Counter(plan["pages"][page]["basis"] for page in pages).items())),
        "pages_reordered_by_class": sum(1 for value in page_summary.values() if value["reordered_by_class"]),
        "pages_shared_apparatus_rows_served": dict(sorted(Counter(
            page_summary[page]["apparatus_rows_served"] for page in pages
            if pages[page]["A"] and pages[page]["B"]).items())),
        "apparatus_inside_rows_not_served": inside,
        "pages_apparatus_runs_not_served": [page for page in pages
                                            if plan["pages"][page].get("apparatus_runs_not_served")],
        "repeated_index_pages_collapsed": len(losers),
        "aliases": dict(sorted(kinds.items())), "aliases_total": len(aliases),
        "locus_map": len(locus_map), "single_column_rows_at_shared_loci": len(shared_moves)})
    return files, page_summary, counts


# ---------------------------------------------------------------- the invariants
def invariants(before, files, plan):
    """Check the outputs against the input, independently of how build made them; the counts of what was checked.

    (a) every locus served before is served with its row (same text and fields, but for the first reading's
    label) or has an alias; (b) no alias source is served; (c) a `current` or primary destination names a served
    row: a primary destination is the same row, and the dropped row's anchor run begins in `current` and occurs
    there once in its scope; (d) every secondary destination is in the file its alias names; (e) no locus repeats
    in the served file or in either new secondary file; (f) every input row of vols. 2-3 is in exactly one output,
    changed only in its label (first reading), its locus (single-column rows served on a page both readings
    hold) and the secondary fields; volume 1 stands first and byte for byte; the served pages run in page order,
    each head, title and body, apparatus, in numeric line order; and only declared pages mix the two readings."""
    rows, pages = parse_input(before[PRIMARY])
    served = [json.loads(line) for line in files[PRIMARY].splitlines()]
    outputs = {name: [json.loads(line) for line in files[name].splitlines()] for name in (FIRST, SINGLE)}
    report = Counter()
    # (e)
    for name, items in ((PRIMARY, served), *outputs.items()):
        if len({row["locus"] for row in items}) != len(items):
            raise ValueError("A Proclus output repeats a locus: " + name)
    # volume 1
    if files[PRIMARY].splitlines()[:len(VOLUME_ONE)] != before[PRIMARY].splitlines()[:len(VOLUME_ONE)]:
        raise ValueError("Proclus volume 1 changed")
    later = served[len(VOLUME_ONE):]
    if any(parts_of(row["locus"])[0] == "v1" for row in later):
        raise ValueError("A Proclus volume 1 row moved")
    # (f) conservation
    with gzip.open(io.BytesIO(files[RECORDS])) as handle:
        changes = [json.loads(line) for line in handle.read().splitlines()]
    if [change["original_index"] for change in changes] != list(FIRST_READING) + list(SINGLE_COLUMN):
        raise ValueError("The Proclus record does not list every row of vols. 2-3 once")
    placed = Counter()
    by_path = {PRIMARY: served, FIRST: outputs[FIRST], SINGLE: outputs[SINGLE]}
    for change in changes:
        original = rows[change["original_index"]]
        if change["original_row"] != original:
            raise ValueError("The Proclus record changed an original row: " + original["locus"])
        target = by_path[change["new_path"]][change["new_index"]]
        placed[(change["new_path"], change["new_index"])] += 1
        reading = change["reading"]
        volume = parts_of(original["locus"])[0]
        expected = dict(original)
        if reading == "A":
            expected["edition"] = LABELS["A"][volume]
        if change["new_path"] == PRIMARY:
            if reading == "B" and pages[change["page"]]["A"]:
                volume_, number, line = parts_of(original["locus"])
                expected["locus"] = f"proclus_timaeus_{volume_}_{number:04d}.{line + SHIFT}"
            if target != expected:
                raise ValueError("A served Proclus row is not its input row: " + original["locus"])
        else:
            if change["new_path"] != SECONDARY_FILES[reading]:
                raise ValueError("A Proclus row went to the other reading's file: " + original["locus"])
            if ({key: value for key, value in target.items() if key not in SECONDARY_FIELDS} != expected
                    or target.get("rank") != "secondary" or not target.get("secondary_reason")
                    or target.get("kept_reading") not in (*NAMES.values(), "none")):
                raise ValueError("A secondary Proclus row is not its input row: " + original["locus"])
        report["rows_placed"] += 1
    if (any(count != 1 for count in placed.values())
            or len(placed) != len(later) + len(outputs[FIRST]) + len(outputs[SINGLE])):
        raise ValueError("A Proclus output row is not exactly one input row")
    # page order, and the order within a page
    order, composed = [], defaultdict(set)
    record_of = {(change["new_path"], change["new_index"]): change for change in changes}
    for position, row in enumerate(later):
        change = record_of[(PRIMARY, len(VOLUME_ONE) + position)]
        order.append((page_parts(change["page"]), GROUP[change["class"]],
                      parts_of(change["original_row"]["locus"])[2]))
        composed[change["page"]].add(change["reading"])
    if order != sorted(order):
        raise ValueError("The served Proclus pages are not in page order and line order")
    mixed = sorted(page for page, readings in composed.items() if len(readings) == 2)
    report["pages_served"] = len(composed)
    report["pages_composed"] = len(mixed)
    # (a)-(d) the aliases
    fragment = json.loads(files[FRAGMENT])
    aliases = fragment["aliases"].get(WORK, {})
    served_loci = {row["locus"]: row for row in served}
    secondary_loci = {name: {row["locus"]: row for row in items} for name, items in outputs.items()}
    named = {}
    for index in list(FIRST_READING) + list(SINGLE_COLUMN):
        named.setdefault(rows[index]["locus"], index)
    tokens_of_page = defaultdict(list)
    for position, row in enumerate(later):
        change = record_of[(PRIMARY, len(VOLUME_ONE) + position)]
        tokens_of_page[change["page"]].append((change["class"], row["locus"], base_tokens(row["text"])))
    by_index = {change["original_index"]: change for change in changes}
    losers = repeated_losers(plan)
    for locus, index in named.items():
        original = rows[index]
        if locus in served_loci:
            if locus in aliases:
                raise ValueError("A served Proclus locus has an alias: " + locus)  # (b)
            row = served_loci[locus]
            if {k: v for k, v in row.items() if k != "edition"} != {k: v for k, v in original.items()
                                                                     if k != "edition"}:
                raise ValueError("A Proclus locus names other text than before: " + locus)  # (a)
            report["loci_served_with_their_row"] += 1
            continue
        alias = aliases.get(locus)
        change = by_index[index]
        if alias is None or alias != change["alias"]:
            raise ValueError("A Proclus locus that stopped being served has no alias: " + locus)  # (a)
        if alias.get("storage") == "secondary":
            row = secondary_loci.get(alias["path"], {}).get(alias["locus"])
            if row is None or row["text"] != original["text"] or alias["locus"] != locus:
                raise ValueError("A Proclus alias names no literal row: " + locus)  # (d)
            if "current" in alias:
                anchor = change["anchor"]
                current = alias["current"]
                page = change["page"]
                target = losers[page][1] if page in losers else page
                if current.get("path") != PRIMARY or current.get("slug") != WORK or anchor is None:
                    raise ValueError("A Proclus alias names no served current row: " + locus)
                words = base_tokens(original["text"])[anchor["at"]:anchor["at"] + anchor["length"]]
                if (len(words) != anchor["length"]
                        or anchor["length"] not in anchor_sizes(len(base_tokens(original["text"])))):
                    raise ValueError("A Proclus alias anchor is not a run of the dropped row: " + locus)
                stream = [(other_locus, other) for cls, other_locus, other in tokens_of_page[target]
                          if anchor["scope"] == "page" or STREAM[cls] == STREAM[change["class"]]]
                flat = [(other_locus, at, token) for other_locus, other in stream for at, token in enumerate(other)]
                starts = [i for i in range(len(flat) - len(words) + 1)
                          if [token for _, _, token in flat[i:i + len(words)]] == words]
                if (len(starts) != 1 or flat[starts[0]][0] != current["locus"]
                        or flat[starts[0]][1] != anchor["row_at"] or current["locus"] not in served_loci):
                    raise ValueError("A Proclus alias's current row does not hold the start of its text: " + locus)
                report["aliases_with_current_checked"] += 1  # (c)
            else:
                report["aliases_landing"] += 1
        else:
            row = served_loci.get(alias["locus"])
            if (alias.get("path") != PRIMARY or alias.get("slug") != WORK or row is None
                    or {k: v for k, v in row.items() if k != "locus"}
                    != {k: v for k, v in original.items() if k != "locus"}):
                raise ValueError("A Proclus alias's primary destination is not the same row: " + locus)  # (c)
            report["aliases_renamed_checked"] += 1
    if set(aliases) - set(named):
        raise ValueError("A Proclus alias names a locus that was never served")
    report["aliases"] = len(aliases)
    return dict(sorted(report.items())), mixed


# ---------------------------------------------------------------- the record's state
def _before(root, audit=None):
    raw = (Path(root) / AUDIT / "before.json.gz").read_bytes()
    if audit is not None and sha(raw) != audit.get("before_sha256"):
        raise ValueError("Proclus readings original-byte archive changed")
    values = json.loads(gzip.decompress(raw))
    return {name: None if value is None else base64.b64decode(value, validate=True)
            for name, value in values.items()}


def _raw(root, name):
    """The bytes of file NAME as it is, or None when it is absent."""
    path = local_path(root, name)
    return path.read_bytes() if path.is_file() else None


def _later_module():
    try:
        return importlib.import_module(LATER_RECORDS)
    except ModuleNotFoundError as error:
        if error.name != LATER_RECORDS:
            raise
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    return importlib.import_module(LATER_RECORDS)


def later_peels():
    """The read adapters of the records written after this one on its outputs, the latest first: each is
    peel(root, name, raw) of its record, named "module:function" in LATER of
    scripts/proclus_timaeus_later_records.py."""
    peels = []
    for name in _later_module().LATER:
        module, _, function = str(name).partition(":")
        peels.append(getattr(importlib.import_module(module), function))
    return peels


def _current(root, name):
    """The bytes of file NAME as this record left it: the file as it is, read through the later records' peels."""
    raw = _raw(root, name)
    for later in later_peels():
        raw = later(Path(root), name, raw)
    return raw


def _later_changes(root):
    """The outputs a later record named in proclus_timaeus_later_records changed."""
    return sorted(name for name in output_inventory() if _raw(root, name) != _current(root, name))


def recorded(root=ROOT):
    root = Path(root)
    path = root / AUDIT / "changes.json"
    if path.is_file() != (root / AUDIT / "before.json.gz").is_file():
        raise ValueError("Proclus readings authority or exact preimage archive is missing")
    return path.is_file()


def state(root=ROOT):
    """'unrecorded', 'active' (every output is the record's postimage), 'undone' (every output is its preimage),
    'partial' (each output is one or the other: an interrupted apply or undo), or 'changed' (an output is
    neither: a later change). Each output is read as this record left it, through the later records' peels."""
    root = Path(root)
    if not recorded(root):
        return "unrecorded"
    audit = json.loads((root / AUDIT / "changes.json").read_bytes())
    before = _before(root, audit)
    if set(audit.get("outputs", {})) != output_inventory() or set(before) != output_inventory():
        raise ValueError("Proclus readings record inventory changed")
    after = before_count = 0
    for name, expected in audit["outputs"].items():
        current = _current(root, name)
        if (sha(current) if current is not None else None) == expected:
            after += 1
        elif current == before[name]:
            before_count += 1
        else:
            return "changed"
    if after == len(audit["outputs"]):
        return "active"
    return "undone" if before_count == len(audit["outputs"]) else "partial"


def active(root=ROOT):
    """Whether the record stands. A record whose outputs are neither all its postimage nor all its preimage stops
    every consumer: run apply or undo to finish an interrupted one, and peel a later change first."""
    current = state(root)
    if current in ("partial", "changed"):
        raise ValueError(f"The Proclus readings record is neither fully in effect nor exactly undone ({current})")
    return current == "active"


def _audit_fields(audit):
    # The published copy of the record has no recipe_sha256 (the export drops recipe pins); where the record has
    # one, it is this script's.
    return (audit.get("schema") == SCHEMA and audit.get("inputs") == INPUTS and audit.get("read_only") == READ_ONLY
            and audit.get("source") == SOURCE and audit.get("readings") == READINGS
            and audit.get("criteria") == CRITERIA and audit.get("legend") == LEGEND
            and audit.get("recipe_sha256", recipe_pins()) == recipe_pins()
            and audit.get("qualification") == QUALIFICATION and audit.get("reversal") == REVERSAL
            and audit.get("before_encoding") == "base64" and audit.get("issue") == ISSUE
            and audit.get("decisions_sha256") == DECISIONS_SHA256 and audit.get("earlier_records") == EARLIER_RECORDS
            and audit.get("gaps", {}).get("fixed") == GAPS and audit.get("sample_places") == SAMPLE_PLACES
            and audit.get("apparatus_runs_the_check_missed") == APPARATUS_RUNS_MISSED
            and audit.get("gaps", {}).get("pages") == audit.get("counts", {}).get("gap_pages")
            and audit.get("pre_registration") == audit.get("decisions", {}).get("rule"))


def verify(root=ROOT, *, active_only=True, replay=True):
    root = Path(root)
    audit = json.loads((root / AUDIT / "changes.json").read_bytes())
    if not _audit_fields(audit) or leaks({key: audit[key] for key in ("decisions", "pages", "gaps")}):
        raise ValueError("Proclus readings recipe, decisions or source qualification changed")
    before = _before(root, audit)
    if set(before) != output_inventory() or set(audit["outputs"]) != output_inventory():
        raise ValueError("Proclus readings original inventory changed")
    if any(before[name] is not None for name in output_inventory() - set(INPUTS)):
        raise ValueError("The Proclus readings record may not overwrite another file")
    if active_only:
        for name, expected in audit["outputs"].items():
            current = _current(root, name)
            if (sha(current) if current is not None else None) != expected:
                raise ValueError("Proclus readings output changed after the record: " + name)
        for name, pin in READ_ONLY.items():
            current = _current(root, name)
            if (sha(current) if current is not None else None) != pin:
                raise ValueError("A file the Proclus readings record reads changed: " + name)
    if replay:
        files, pages, counts = build(root, before, audit["decisions"], recorded_at=audit["recorded_at"])
        if ({name: sha(raw) for name, raw in files.items()} != audit["outputs"] or counts != audit["counts"]
                or pages != audit["pages"]):
            raise ValueError("Proclus readings do not reproduce")
        report, mixed = invariants(before, files, audit["decisions"])
        if report != audit["invariants"] or mixed != sorted(page for page, value in pages.items()
                                                            if value["composed"]):
            raise ValueError("Proclus readings invariants do not hold")
    return audit, before


def _stat_key(path):
    if not path.is_file():
        return None
    status = path.stat()
    return (status.st_size, status.st_mtime_ns, status.st_ctime_ns, status.st_ino)


def _module_key(module):
    path = getattr(module, "__file__", None)
    return _stat_key(Path(path)) if path else None


def _later_signature():
    """The later records named, and the files of their modules, for the cache of the checked state."""
    module = _later_module()
    return (("later", tuple(str(name) for name in module.LATER), _module_key(module)),) + tuple(
        (str(name), _module_key(importlib.import_module(str(name).partition(":")[0]))) for name in module.LATER)


def _signature(root):
    names = sorted(output_inventory() | set(READ_ONLY) | {AUDIT + "/changes.json", AUDIT + "/before.json.gz"})
    return (tuple((name, _stat_key(root / name)) for name in names) + (("recipe", _stat_key(Path(__file__))),)
            + _later_signature())


@lru_cache(maxsize=4)
def _checked(root_name, signature):
    return verify(Path(root_name), replay=True)


def checked_state(root=ROOT):
    root = Path(root).absolute()
    audit, before = _checked(str(root), _signature(root))
    return deepcopy(audit), dict(before)


@lru_cache(maxsize=4)
def _archive(root_name, signature):
    root = Path(root_name)
    audit = json.loads((root / AUDIT / "changes.json").read_bytes())
    if audit.get("schema") != SCHEMA or set(audit.get("outputs", {})) != output_inventory():
        raise ValueError("Proclus readings record changed")
    return audit["outputs"], _before(root, audit)


def peel(root, name, raw):
    """The bytes a file of this record held before it, for the checks of records written before it.

    `raw` is the file's current bytes (None when it is absent). It is first read through the peels of the later
    records named in proclus_timaeus_later_records. For a file of the record whose bytes are then its postimage,
    the archived preimage (None for a file the record created); any other file as it is. A later change that names
    no peel there therefore reads as itself, and an earlier record's check of it fails until that change peels
    itself as well.
    """
    root = Path(root).absolute()
    name = Path(name).as_posix()
    if name not in output_inventory() or not recorded(root):
        return raw
    for later in later_peels():
        raw = later(root, name, raw)
    signature = tuple((part, _stat_key(root / part)) for part in (AUDIT + "/changes.json", AUDIT + "/before.json.gz"))
    outputs, before = _archive(str(root), signature)
    if (sha(raw) if raw is not None else None) != outputs[name]:
        return raw
    return before[name]


def alias_fragment(root=ROOT):
    if not recorded(root) or not active(root):
        return None
    checked_state(root)
    return {**json.loads(_current(root, FRAGMENT)), "authority": {
        "path": AUDIT + "/changes.json", "sha256": sha((Path(root) / AUDIT / "changes.json").read_bytes())}}


def composed_pages(root=ROOT):
    """The pages whose served rows come from both readings, while the record stands."""
    if not recorded(root) or not active(root):
        return []
    audit, _ = checked_state(root)
    return sorted(page for page, value in audit["pages"].items() if value["composed"])


def ledger_metadata(root=ROOT):
    """The OCR ledger's run provenance for the work, while the record stands; `pages` counts the page keys served
    now."""
    root = Path(root)
    if not recorded(root) or not active(root):
        return {}
    checked_state(root)
    served = {re.sub(r"\.\d+\Z", "", json.loads(line)["locus"]) for line in _raw(root, PRIMARY).splitlines()}
    return {WORK: {
        "edition": LABEL_V1, "pages": len(served),
        "scope_note": "Diehl's Teubner edition (1903-1906) from three OCR runs: volume 1 from one; volumes 2 and 3 "
                      "were read twice, and each scan page serves one reading, the other kept in "
                      "data/corpus_secondary/. The choice and the preserved original rows are recorded in "
                      f"{AUDIT}/changes.json."}}


def register_editions(registry, root=ROOT):
    """Mint the OCR labels of vols. 2-3 that this record serves in the source registry while the record stands; the
    default stays volume 1's label. {work: metadata} for the registry's drift check, or {}."""
    root = Path(root)
    if not recorded(root) or not active(root):
        return {}
    audit, _ = checked_state(root)
    if WORK not in registry.works:
        raise ValueError("The Proclus readings record lacks its canonical registry work")
    work = registry.works[WORK]
    previous = work.default_edition
    labels = sorted({json.loads(line)["edition"] for line in _current(root, PRIMARY).splitlines()} - {LABEL_V1})
    for label in labels:
        key = registry.mint_edition(WORK, label, f"cog OCR ({label})", provider="ocr", scheme="scan-page.line",
                                    servable=True, license="PD")
        volume, kind = re.fullmatch(r"qwen36-proclus_timaeus_v([23])-(fullpage|singlecol)", label).groups()
        work.editions[key].note = (f"Diehl vol. {volume}, the {'first' if kind == 'fullpage' else 'single-column'} "
                                   f"OCR reading; see {AUDIT}/changes.json.")
    work.default_edition = previous
    return {WORK: {"authority": {"path": AUDIT + "/changes.json",
                                 "sha256": sha((root / AUDIT / "changes.json").read_bytes())},
                   "editions": labels}}


def _publish(root, values):
    """Write each file whole through a temporary file and a rename, with the file's previous mode (0644 for a new
    one); on an OS error, put back what was replaced."""
    originals = {name: _raw(root, name) for name in values}
    staged, changed = {}, []
    try:
        for name, raw in values.items():
            path = local_path(root, name)
            path.parent.mkdir(parents=True, exist_ok=True)
            if raw is not None:
                with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
                    handle.write(raw)
                    staged[name] = Path(handle.name)
                os.chmod(staged[name], path.stat().st_mode & 0o777 if path.is_file() else 0o644)
        try:
            for name, raw in values.items():
                path = local_path(root, name)
                path.unlink(missing_ok=True) if raw is None else os.replace(staged[name], path)
                changed.append(name)
        except OSError:
            for name in reversed(changed):
                path = local_path(root, name)
                path.unlink(missing_ok=True) if originals[name] is None else path.write_bytes(originals[name])
            raise
    finally:
        for path in staged.values():
            path.unlink(missing_ok=True)


def apply(root=ROOT, *, decisions=None, recorded_at=None):
    """Record the change, then write its outputs. The record goes first, so an interrupted run leaves each output
    either as it was or as the record writes it, and apply or undo finishes from there. A first apply takes the
    decisions file's bytes; a record already written applies again from itself."""
    root = Path(root)
    if recorded(root):
        current = state(root)
        if current == "active":
            raise ValueError("The Proclus readings record is already in effect")
        if current == "changed":
            raise ValueError("A Proclus readings output changed outside the record; restore it first")
        audit, before = verify(root, active_only=False, replay=True)
        if recorded_at is not None and recorded_at != audit["recorded_at"]:
            raise ValueError("Reapplying the frozen Proclus readings record cannot change its timestamp")
        files, _, _ = build(root, before, audit["decisions"], recorded_at=audit["recorded_at"])
        _publish(root, {name: raw for name, raw in files.items() if _raw(root, name) != raw})
        return verify(root)[0]
    if not isinstance(decisions, bytes) or DECISIONS_SHA256 is None or sha(decisions) != DECISIONS_SHA256:
        raise ValueError("The Proclus decisions file is not the one this script pins")
    if not isinstance(ISSUE, str) or not ISSUE.startswith("https://github.com/open-greek/open-greek-corpus/issues/"):
        raise ValueError("The Proclus readings record names no public issue")
    plan = public_plan(json.loads(decisions))
    before = {}
    for name in output_inventory():
        before[name] = _raw(root, name)
        if name in INPUTS and before[name] is None:
            raise ValueError("Proclus readings input is missing: " + name)
        if name not in INPUTS and before[name] is not None:
            raise ValueError("Proclus readings destination already exists: " + name)
    for name, pin in READ_ONLY.items():
        current = _raw(root, name)
        if (sha(current) if current is not None else None) != pin:
            raise ValueError("A file the Proclus readings record reads changed: " + name)
    stamp = recorded_at or datetime.now(timezone.utc).isoformat()
    files, pages, counts = build(root, before, plan, recorded_at=stamp)
    report, _ = invariants(before, files, plan)
    raw = gzip.compress(encoded({name: None if value is None else base64.b64encode(value).decode()
                                 for name, value in before.items()}), mtime=0)
    audit = {"schema": SCHEMA, "recorded_at": stamp, "issue": ISSUE, "pre_registration": plan["rule"],
             "criteria": CRITERIA, "legend": LEGEND, "source": SOURCE, "readings": READINGS,
             "decisions_sha256": DECISIONS_SHA256, "decisions": plan, "pages": pages,
             "gaps": {"fixed": GAPS, "pages": counts["gap_pages"],
                      **({"decided": plan["gaps"]} if "gaps" in plan else {})},
             "sample_places": SAMPLE_PLACES, "apparatus_runs_the_check_missed": APPARATUS_RUNS_MISSED,
             "earlier_records": EARLIER_RECORDS, "counts": counts, "invariants": report,
             "inputs": INPUTS, "read_only": READ_ONLY, "outputs": {name: sha(value) for name, value in files.items()},
             "before_sha256": sha(raw), "before_encoding": "base64", "recipe_sha256": recipe_pins(),
             "qualification": QUALIFICATION, "reversal": REVERSAL}
    _publish(root, {AUDIT + "/before.json.gz": raw, AUDIT + "/changes.json": encoded(audit)})
    _publish(root, files)
    return verify(root)[0]


def undo(root=ROOT):
    root = Path(root)
    audit = json.loads((root / AUDIT / "changes.json").read_bytes())
    before = _before(root, audit)
    if (set(before) != output_inventory() or set(audit["outputs"]) != output_inventory()
            or any(sha(before[name]) != pin for name, pin in INPUTS.items())
            or any(before[name] is not None for name in output_inventory() - set(INPUTS))):
        raise ValueError("Proclus readings undo inventory changed")
    later = _later_changes(root)
    if later:
        raise ValueError("Undo later changes before the Proclus readings record: " + ", ".join(later))
    if state(root) == "changed":
        changed = sorted(name for name, expected in audit["outputs"].items()
                         if _raw(root, name) != before[name]
                         and (sha(_raw(root, name)) if _raw(root, name) is not None else None) != expected)
        raise ValueError("Undo later changes before the Proclus readings record: " + ", ".join(changed))
    _publish(root, {name: before[name] for name in audit["outputs"] if _raw(root, name) != before[name]})


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=["apply", "verify", "undo"])
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--decisions", type=Path, help="the decisions file (a first apply only)")
    parser.add_argument("--recorded-at")
    args = parser.parse_args()
    if args.mode == "apply":
        result = apply(args.root, decisions=args.decisions.read_bytes() if args.decisions else None,
                       recorded_at=args.recorded_at)
    elif args.mode == "verify":
        if not recorded(args.root):
            raise SystemExit("The Proclus In Timaeum readings record is not applied: nothing to verify")
        result = verify(args.root)[0]
    else:
        result = undo(args.root)
    if result:
        print(json.dumps({"counts": result["counts"], "invariants": result["invariants"]}, ensure_ascii=False,
                         indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
