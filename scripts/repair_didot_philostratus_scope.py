#!/usr/bin/env python3
"""Separate the works of the Didot Philostratus volume from the Himerius OCR file.

`data/corpus/himerius.declamationes-et-orationes.jsonl` (edition `qwen36-himerius_dubner_didot`, from the
Internet Archive scan `philostratorume00dbgoog`) is the whole Didot volume of 1849, scanned in its 1878 issue:
Westermann's Philostratus and Callistratus, Boissonade's Eunapius and Dübner's Himerius, with the editors'
prefaces, notes and index. Only about a sixth of it is Himerius. The printed work boundaries fall between rows,
so each row goes whole to one place and no reading changes:

- Himerius' Eclogae and Orationes stay in the work, at the same loci.
- Eunapius' Vitae sophistarum, apart from the Life of Libanius, becomes a primary of its own,
  `eunapius.vitae-sophistarum-didot-1849`: no other primary serves those lives. It shares the TLG Work anchor
  of `eunapius.vitae-sophistarum`, whose First1K text holds only the Life of Libanius.
- Text that a clean primary already serves (the Philostratus works, Callistratus, the Planudean epigram on
  Telephus, Photius' codices 165 and 243, Eunapius' Life of Libanius) becomes a comparative witness of that
  work in `data/ocr_witnesses/`, not another lexical occurrence. A witness row names itself with a witness urn
  of its own and the served work in `canonical_target`.
- Westermann's preface notes, the other version of letters VII-XXXIX that he prints at the foot of the
  Epistulae, Dübner's notes and appendix, and the index go to `data/paratext/`.
- The scan delivers some printed pages twice. Where both copies were served, the copy that is not kept moves
  to the secondary file of its work as a second reading (REPEATED_PAGES).

The work's duplicate-read secondary file (the second readings of repeated leaves) is divided the same way. A
row keeps its locus, its edition and every field; only its work changes, witness and paratext rows gain their
class and provenance fields, and a repeated page's second copy gains `rank` and `secondary_reason`. A passage
alias fragment resolves each moved citation of the served file, and a locus map in the format of the
per-treatise carves lets the OCR correction router follow the rows that moved to the new primary. The exact
original bytes are archived, and undo restores them.

Records written before this split (the duplicate-read merge, the medial breathings, the Cyrillic letters) pin
the pre-split bytes. `peel` is their historical read adapter: for a file of this split that is exactly its
recorded postimage, it returns the archived bytes the file had before (none for a file the split created).

    python3 scripts/repair_didot_philostratus_scope.py apply|verify|undo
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
import json
import os
from pathlib import Path
import re
import tempfile
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
OLD = "himerius.declamationes-et-orationes"
PRIMARY = f"data/corpus/{OLD}.jsonl"
SECONDARY = f"data/corpus_secondary/{OLD}.duplicate-read-merged.jsonl"
INPUTS = {PRIMARY: "e43078eccb7d7fe5061121e26b562d201f2cefa43fe7d6046bb6dd08ca8a9918",
          SECONDARY: "ec526d536062e4e2a7e436115c5ffe6d49a63267a298900307c0e24194821421"}
INPUT_ROWS = {PRIMARY: 5187, SECONDARY: 452}
EDITION = "qwen36-himerius_dubner_didot"
EUNAPIUS = "eunapius.vitae-sophistarum-didot-1849"
NEW_PRIMARY = f"data/corpus/{EUNAPIUS}.jsonl"
NEW_SECONDARY = f"data/corpus_secondary/{EUNAPIUS}.duplicate-read-merged.jsonl"
COMPARATIVE = "data/ocr_witnesses/didot-1849-philostratus-comparative.jsonl"
PARATEXT = "data/paratext/didot-1849-philostratus-editorial.jsonl"
AUDIT = "data/corpus_changes/didot-1849-philostratus-scope"
FRAGMENT = AUDIT + "/passage-aliases.json"
RECORDS = AUDIT + "/records.jsonl.gz"
CARVE_MAP = f"data/corpus_changes/{OLD}.per-treatise-carve.didot-1849-philostratus.json"
APPARATUS_URN = "didot-1849-philostratus.edition-apparatus"
SCHEMA = "didot-1849-philostratus-scope-v1"
LOCUS = re.compile(r"himerius_dubner_didot_(\d{4})\.(\d+)\Z")
GREEK = re.compile(r"[Ͱ-Ͽἀ-῿̀-ͯ]+")
SOURCE = {
    "item": "philostratorume00dbgoog",
    "url": "https://archive.org/details/philostratorume00dbgoog",
    "title": "Philostratorum et Callistrati opera, recognovit Antonius Westermann. Eunapii Vitae sophistarum, "
             "iterum edidit Jo. Fr. Boissonade. Himerii sophistae Declamationes, emendavit Fr. Dübner. "
             "Paris: Didot, 1849 (the scan is of the 1878 issue)",
    "scan_page": "A locus page N is page N of the scan, Internet Archive leaf n{N-1}.",
}
QUALIFICATION = (
    "Printed work boundaries of the Didot volume repair the historical assignment of the whole volume to "
    "Himerius. Every row is kept whole, with its locus, edition and reading. Text that another primary already "
    "serves is comparative, not another lexical occurrence; editorial matter is paratext; the second copy of a "
    "printed page the scan delivers twice is a second reading. This source-scope review does not certify "
    "unreviewed OCR spellings.")
REVERSAL = ("python3 scripts/repair_didot_philostratus_scope.py undo restores the exact original files and removes "
            "the ones the split created; it refuses while a later change sits on an output. Derived indexes, "
            "registries and reports are then rebuilt normally.")
EDITORIAL = "Editorial matter of the Didot volume, not text of an ancient work."

# The printed units, in the order of the volume. Evidence names the running heads and headings the OCR rows
# carry; the page images are the scan's own leaves.
UNITS = {
    "westermann-preface": {
        "admission": "editorial", "title": "Westermann's preface notes to Philostratus and Callistratus",
        "evidence": "Scan pages 12-19 print Westermann's Praefatio; the rows hold its critical notes "
                    "(lemmata with vulg., codd., editors' names)."},
    "vita-apollonii": {
        "admission": "comparative", "canonical_target": "flavius-philostratus.vita-apollonii",
        "witness_urn": "flavius-philostratus.vita-apollonii-westermann-1849",
        "title": "Philostratus, Vita Apollonii (Westermann, Didot 1849)",
        "evidence": "Heading ΤΑ ΕΣ ΤΟΝ ΤΥΑΝΕΑ ΑΠΟΛΛΩΝΙΟΝ at 0020.1; running head ΦΙΛΟΣΤΡΑΤΟΥ ΤΑ ΕΣ ΑΠΟΛΛΩΝΙΟΝ "
                    "on pages 21-228."},
    "vitae-sophistarum": {
        "admission": "comparative", "canonical_target": "flavius-philostratus.vitae-sophistarum",
        "witness_urn": "flavius-philostratus.vitae-sophistarum-westermann-1849",
        "title": "Philostratus, Vitae sophistarum (Westermann, Didot 1849)",
        "evidence": "Title at 0237 and 0238.1; running head ΦΙΛΟΣΤΡΑΤΟΥ ΒΙΟΙ ΣΟΦΙΣΤΩΝ on pages 242-319."},
    "heroicus": {
        "admission": "comparative", "canonical_target": "flavius-philostratus.heroicus",
        "witness_urn": "flavius-philostratus.heroicus-westermann-1849",
        "title": "Philostratus, Heroicus (Westermann, Didot 1849)",
        "evidence": "Title at 0324.1; running head ΦΙΛΟΣΤΡΑΤΟΥ ΗΡΩΙΚΟΣ on pages 325-383."},
    "epistulae": {
        "admission": "comparative", "canonical_target": "flavius-philostratus.epistulae-et-dialexeis",
        "witness_urn": "flavius-philostratus.epistulae-westermann-1849",
        "title": "Philostratus, Epistulae (Westermann, Didot 1849)",
        "evidence": "Title ΕΠΙΣΤΟΛΑΙ at 0384.1; running head ΦΙΛΟΣΤΡΑΤΟΥ ΕΠΙΣΤΟΛΑΙ on pages 385-403. Row 0392.3 "
                    "ends with the first four lines of the block at the foot of its page (from οὐδεὶς — οὐδὲ "
                    "λέοντας); the rest of it is letter XXIX of the text above."},
    "epistulae-other-version": {
        "admission": "editorial", "lang": "grc",
        "title": "Philostratus, Epistulae: the other version of letters VII-XXXIX at the foot of the page "
                 "(Westermann, Didot 1849)",
        "why_not_served": "Westermann prints at the foot of these pages, in smaller type, the other version of "
                          "letters VII-XXXIX, each opening with the letter's number and first words and "
                          "abbreviated with dashes where it agrees with the text above. It is not a continuous "
                          "text, and no primary serves it.",
        "evidence": "The blocks below the text of scan pages 385-395 (see the page images: 0385.6 VII. Ὅτι πένης "
                    "— Ἀλκιβιάδης ..., 0387.45-49 XII. Πόθεν μου — ... XIII. Ὁ καλὸς — ...). Row 0393.7 is the "
                    "last line of the text above (XXXIV. Γυναικὶ πόρνῃ. Οὐχ οἶδα, τί σου μᾶλλον) joined to the "
                    "first four lines of the block (βραχείας σώματος ἡδονῆς ...), which hold most of its words."},
    "imagines": {
        "admission": "comparative", "canonical_target": "philostratus-major-soph.imagines",
        "witness_urn": "philostratus-major-soph.imagines-westermann-1849",
        "title": "Philostratus the Elder, Imagines (Westermann, Didot 1849)",
        "evidence": "Title ΕΙΚΟΝΕΣ at 0404.1; running head ΦΙΛΟΣΤΡΑΤΟΥ ΕΙΚΟΝΕΣ on pages 409-461."},
    "telephus-epigram": {
        "admission": "comparative", "canonical_target": "anthologia-graeca.anthologia-graeca",
        "witness_urn": "anthologia-graeca.telephus-epigram-westermann-1849",
        "title": "Epigram on a picture of the wounded Telephus (Anthologia Planudea 16.110)",
        "evidence": "ΕΠΙΓΡΑΜΜΑ ΕΣ ΕΙΚΟΝΑ ΤΗΛΕΦΟΥ ΤΕΤΡΩΜΕΝΟΥ after the Imagines, rows 1-10 of pages 460 and 462 "
                    "(one printed page read twice); anthologia-graeca.anthologia-graeca 16.110."},
    "imagines-junior": {
        "admission": "comparative", "canonical_target": "philostratus-junior-soph.imagines",
        "witness_urn": "philostratus-junior-soph.imagines-westermann-1849",
        "title": "Philostratus the Younger, Imagines (Westermann, Didot 1849)",
        "evidence": "Title ΦΙΛΟΣΤΡΑΤΟΥ ΤΟΥ ΝΕΩΤΕΡΟΥ at 0466.1-2; running head ΦΙΛΟΣΤΡΑΤΟΥ ΤΟΥ ΝΕΩΤΕΡΟΥ "
                    "ΕΙΚΟΝΕΣ on pages 475-489."},
    "callistratus": {
        "admission": "comparative", "canonical_target": "callistratus-soph.statuarum-descriptiones",
        "witness_urn": "callistratus-soph.statuarum-descriptiones-westermann-1849",
        "title": "Callistratus, Descriptiones (Westermann, Didot 1849)",
        "evidence": "Title ΚΑΛΛΙΣΤΡΑΤΟΥ at 0496.1; running head ΚΑΛΛΙΣΤΡΑΤΟΥ ΕΚΦΡΑΣΕΙΣ on pages 497-499."},
    "eunapius": {
        "admission": "primary", "slug": EUNAPIUS,
        "title": "Vitae Sophistarum (Boissonade, Didot 1849)",
        "evidence": "Title ΕΥΝΑΠΙΟΥ at 0545.1; running heads ΕΥΝΑΠΙΟΥ ΒΙΟΙ and EUNAPII VITAE, printed pages 454-505, "
                    "on scan pages 546-624. No other primary serves these lives: eunapius.vitae-sophistarum "
                    "(First1K) holds only the Life of Libanius. Scan pages 584-624 repeat printed pages 488-505 "
                    "several times; the duplicate-read merge had already kept one copy of most of them."},
    "eunapius-libanius": {
        "admission": "comparative", "canonical_target": "eunapius.vitae-sophistarum",
        "witness_urn": "eunapius.vita-libanii-boissonade-1849",
        "title": "Eunapius, Vitae sophistarum: the Life of Libanius (Boissonade, Didot 1849)",
        "evidence": "Heading ΛΙΒΑΝΙΟΣ at 0597.2, the life at 0597.3 and 0590.2-52 (ending συμβάντων before "
                    "ΑΚΑΚΙΟΣ at 0615.1), and the second readings of those leaves; the First1K text of "
                    "eunapius.vitae-sophistarum is this life."},
    "dubner-notes": {
        "admission": "editorial", "title": "Dübner's notes to Himerius and his appendix on Nicolaus of Damascus",
        "evidence": "Scan pages 628-658: Himerius' title, Dübner's Praefatio and its critical notes "
                    "(OR. I, § 4 ...; P. 30, l. 6 ...), and the appendix on the Excerpta of Nicolaus of Damascus."},
    "photius-165": {
        "admission": "comparative", "canonical_target": "photius.bibliotheca",
        "witness_urn": "photius.bibliotheca-cod-165-dubner-1849",
        "title": "Photius, Bibliotheca cod. 165, De Himerio (Dübner, Didot 1849)",
        "evidence": "DE HIMERIO, Photius cod. 165 (Ἀνεγνώσθησαν Ἱμερίου σοφιστοῦ μελέται ...) at 0660.1 "
                    "and 0662.1-2; photius.bibliotheca serves the codex."},
    "photius-243-heading": {
        "admission": "comparative", "canonical_target": "photius.bibliotheca",
        "witness_urn": "photius.bibliotheca-cod-243-heading-dubner-1849",
        "title": "Photius, Bibliotheca cod. 243, heading of the excerpts (Dübner, Didot 1849)",
        "evidence": "Ἀνεγνώσθη ἐκ τῶν Ἱμερίου τοῦ σοφιστοῦ ... at 0662.3, Photius' own words before the first "
                    "Ecloga (0662.4 Ἐκ τοῦ ὑπὲρ Δημοσθένους Ὑπερίδου)."},
    "himerius": {
        "admission": "retained", "title": "Himerius, Eclogae and Orationes (Dübner, Didot 1849)",
        "evidence": "From the first Ecloga at 0662.4 to the end of Oration XXXIV at 0775 (printed page 106 of "
                    "the Himerius part). The Eclogae are Photius' excerpts of Himerius (cod. 243): they are "
                    "part of this work, as in the TLG's Declamationes et orationes, although "
                    "photius.bibliotheca serves them too. Scan pages 781-785 repeat 771-775 (printed pages "
                    "102-106); the duplicate-read merge served 783 instead of 773, and 785 is the second copy "
                    "of 775 (REPEATED_PAGES)."},
    "dubner-index": {
        "admission": "editorial", "title": "Dübner's index to Himerius",
        "evidence": "Scan pages 776-780 and 786-794 print the Index nominum et rerum."},
}

# Locus pages of the scan to their unit. Rows not named in ROW_UNITS follow their page.
PAGE_UNITS = (
    (1, 19, "westermann-preface"), (20, 236, "vita-apollonii"), (237, 322, "vitae-sophistarum"),
    (323, 383, "heroicus"), (384, 403, "epistulae"), (404, 465, "imagines"), (466, 495, "imagines-junior"),
    (496, 505, "callistratus"), (506, 544, None), (545, 624, "eunapius"), (625, 659, "dubner-notes"),
    (660, 661, "photius-165"), (662, 662, "himerius"), (663, 775, "himerius"), (776, 780, "dubner-index"),
    (781, 785, "himerius"), (786, 801, "dubner-index"))
FOOT_ROWS = ((385, (6, 7)), (386, (5, 6)), (387, (45, 46, 47, 48, 49)), (388, (4,)),
             (389, (47, 48, 49, 50, 51, 52, 53, 54, 55)), (390, (9, 10)), (391, (6, 7, 8)), (392, (4, 5)),
             (393, (7, 8, 9)), (394, (5,)), (395, (5, 6)))
ROW_UNITS = {
    **{(460, n): "telephus-epigram" for n in range(1, 11)},
    **{(462, n): "telephus-epigram" for n in range(1, 11)},
    **{(page, n): "epistulae-other-version" for page, numbers in FOOT_ROWS for n in numbers},
    (597, 2): "eunapius-libanius", (597, 3): "eunapius-libanius",
    **{(590, n): "eunapius-libanius" for n in range(2, 53)},
    # The second readings of the Libanius leaves (587 and 605 repeat 597; 588, 606 and 614 repeat 590).
    (587, 2): "eunapius-libanius", (588, 2): "eunapius-libanius", (605, 1): "eunapius-libanius",
    (606, 2): "eunapius-libanius", (614, 2): "eunapius-libanius",
    (662, 1): "photius-165", (662, 2): "photius-165", (662, 3): "photius-243-heading",
}
# Printed pages the scan delivers twice, both copies served before the split. The running heads of both scan
# pages print the same page number and their first lines agree (two independent readings of the scan); the
# copy with the higher net attested score (collapse_duplicate_reads.py's criterion) stays served, and the
# other becomes a second reading in its work's secondary file. Scan page -> what it repeats.
REPEATED_PAGES = {
    598: {"keeps": 580, "printed_page": "488 (Eunapius)", "running_head": "488 ΕΥΝΑΠΙΟΥ ΒΙΟΙ",
          "first_line": "ρίαν καὶ Λυκίαν τείνοντα, πρὸς Παμφυλίαν καὶ τὸν Ταῦ-"},
    582: {"keeps": 600, "printed_page": "490 (Eunapius)", "running_head": "490 ΕΥΝΑΠΙΟΥ ΒΙΟΙ",
          "first_line": "οἱ δὲ Ἑρμοῦ Λογίου τύπον· οἱ δὲ ἀντίτεχνοι διὰ φθόνον"},
    624: {"keeps": 622, "printed_page": "505 (Eunapius)", "running_head": "EUNAPII VITAE 505",
          "first_line": "σπευσάμενος, παράλογον εἶναι τὸ κενωθὲν ἔφη, καὶ"},
    785: {"keeps": 775, "printed_page": "106 (Himerius)", "running_head": "106 HIMERII OR. XXXIV.",
          "first_line": "ἀγαθοῖς καὶ τὸ τῆς Ἀμαλθείας κ...."},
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
        raise ValueError("Unsafe Didot volume path: " + str(name))
    return Path(root) / path


def recipe_pins():
    return {"repair_didot_philostratus_scope.py": sha(Path(__file__).read_bytes())}


def output_inventory():
    return {PRIMARY, SECONDARY, NEW_PRIMARY, NEW_SECONDARY, COMPARATIVE, PARATEXT, FRAGMENT, RECORDS, CARVE_MAP}


def unit_of(page, number):
    unit = ROW_UNITS.get((page, number))
    if unit is None:
        unit = next((key for low, high, key in PAGE_UNITS if low <= page <= high), None)
    if unit is None:
        raise ValueError(f"Didot volume page {page} has no reviewed unit")
    return unit


def words(text):
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).lower().replace("ς", "σ")
    return re.findall(r"[α-ω]+", text)


def anchor_hits(text, target_words):
    """Consecutive four-word sequences of a row that the target's text also has, of all the row's sequences."""
    seq = words(text)
    grams = [" " + " ".join(seq[i:i + 4]) + " " for i in range(len(seq) - 3)]
    return [sum(gram in target_words for gram in grams), len(grams)]


def lacking_runs(text, other):
    """Runs of three or more consecutive words of TEXT that do not occur anywhere in OTHER."""
    present, runs, run = set(words(other)), [], []
    for word in words(text) + [None]:
        if word is not None and word not in present:
            run.append(word)
            continue
        if len(run) >= 3:
            runs.append(" ".join(run))
        run = []
    return runs


def _rows(raw, path):
    rows = [json.loads(line) for line in raw.splitlines()]
    if len(rows) != INPUT_ROWS[path] or len({row["locus"] for row in rows}) != len(rows):
        raise ValueError("Didot volume row accounting changed: " + path)
    for row in rows:
        if (row.get("urn") != OLD or row.get("edition") != EDITION or not LOCUS.fullmatch(row["locus"])
                or row.get("source") != "ocr" or row.get("license") != "PD"):
            raise ValueError("Didot volume row identity, edition, source or license changed: " + row["locus"])
    if jsonl(rows) != raw:
        raise ValueError("Didot volume rows do not serialize back to their bytes: " + path)
    return rows


def _page(row):
    return tuple(map(int, LOCUS.fullmatch(row["locus"]).groups()))


def build(root, before, *, recorded_at):
    """The split's outputs from the archived inputs alone, with the per-unit counts."""
    for name, pin in INPUTS.items():
        if not isinstance(before.get(name), bytes) or sha(before[name]) != pin:
            raise ValueError("Didot volume input differs from its pin: " + name)
    rows = {name: _rows(before[name], name) for name in INPUTS}
    primary_pages = Counter(_page(row)[0] for row in rows[PRIMARY])
    if {row["locus"] for row in rows[PRIMARY]} & {row["locus"] for row in rows[SECONDARY]}:
        raise ValueError("A Didot volume locus is both served and a second reading")
    for page, repeat in REPEATED_PAGES.items():
        if (not primary_pages[page] or not primary_pages[repeat["keeps"]]
                or unit_of(page, 1) != unit_of(repeat["keeps"], 1)
                or UNITS[unit_of(page, 1)]["admission"] not in ("primary", "retained")):
            raise ValueError(f"Didot volume repeated page {page} is not a served copy of a served page")
    outputs = defaultdict(list)
    aliases, carve, changes = {}, {}, []
    counts = Counter()
    units = defaultdict(Counter)
    used_exceptions = set()
    secondary_paths = defaultdict(set)
    for name in (PRIMARY, SECONDARY):
        storage = "primary" if name == PRIMARY else "secondary"
        for index, row in enumerate(rows[name]):
            page, number = _page(row)
            key = unit_of(page, number)
            if (page, number) in ROW_UNITS:
                used_exceptions.add((page, number))
            definition = UNITS[key]
            admission = definition["admission"]
            repeat = REPEATED_PAGES.get(page) if storage == "primary" else None
            provenance = {"original_work": OLD, "original_path": name, "source_scan_page": page,
                          "source_work_key": key, "didot_volume_scope": {"authority": AUDIT + "/changes.json"}}
            if admission in ("retained", "primary"):
                slug = OLD if admission == "retained" else definition["slug"]
                to_secondary = storage == "secondary" or repeat is not None
                if admission == "retained":
                    path = SECONDARY if to_secondary else PRIMARY
                else:
                    path = NEW_SECONDARY if to_secondary else NEW_PRIMARY
                target = {**row, "urn": slug}
                if repeat is not None:
                    target.update({
                        "rank": "secondary",
                        "secondary_reason": (
                            f"a second OCR reading of printed page {repeat['printed_page']} of the Didot volume, "
                            f"which scan page {page} repeats; the corpus serves scan page {repeat['keeps']}. "
                            "Kept here out of the served counts by scripts/repair_didot_philostratus_scope.py "
                            f"({AUDIT}/changes.json)."),
                        "repeats_scan_page": repeat["keeps"]})
            elif admission == "comparative":
                path = COMPARATIVE
                target = {**row, "urn": definition["witness_urn"], **provenance, "lang": "grc",
                          "source_work_title": definition["title"], "class": "comparative-historical-witness",
                          "canonical_target": definition["canonical_target"]}
            elif admission == "editorial":
                path = PARATEXT
                target = {**row, "urn": APPARATUS_URN, **provenance, "lang": definition.get("lang", "mul"),
                          "source_work_title": definition["title"], "class": "edition-apparatus",
                          "why_not_served": definition.get("why_not_served", EDITORIAL)}
            else:
                raise ValueError("Unknown Didot volume admission: " + key)
            outputs[path].append(target)
            destination = {"path": path, "locus": row["locus"]}
            if admission in ("retained", "primary"):
                destination["slug"] = target["urn"]
                if path in (SECONDARY, NEW_SECONDARY):
                    destination["storage"] = "secondary"
            if name == PRIMARY and path != PRIMARY:
                aliases[row["locus"]] = destination
                if destination.get("storage") == "secondary":
                    secondary_paths[destination["slug"]].add(path)
                if path == NEW_PRIMARY:
                    carve[row["locus"]] = f"{definition['slug']}:{row['locus']}"
            tokens = len(GREEK.findall(row["text"]))
            counts[f"{storage}_{admission}_rows"] += 1
            counts[f"{storage}_{admission}_greek_tokens"] += tokens
            units[key][f"{storage}_rows"] += 1
            units[key][f"{storage}_greek_tokens"] += tokens
            if repeat is not None:
                counts["repeated_page_rows_to_secondary"] += 1
                counts["repeated_page_greek_tokens_to_secondary"] += tokens
                units[key]["repeated_page_rows_to_secondary"] += 1
                units[key]["repeated_page_greek_tokens_to_secondary"] += tokens
            changes.append({"original_path": name, "original_index": index, "locus": row["locus"],
                            "unit": key, "admission": admission, "destination": destination,
                            "original_row": row, "recorded_at": recorded_at})
    if used_exceptions != set(ROW_UNITS):
        raise ValueError("A reviewed Didot volume row exception names no row: "
                         + str(sorted(set(ROW_UNITS) - used_exceptions)))
    for key, definition in UNITS.items():
        if not units.get(key):
            raise ValueError("A reviewed Didot volume unit has no rows: " + key)
    for name in (COMPARATIVE, PARATEXT):
        if len({row["locus"] for row in outputs[name]}) != len(outputs[name]):
            raise ValueError("A Didot volume witness locus repeats: " + name)
    for name in (SECONDARY, NEW_SECONDARY):
        # The inputs run in page order; a repeated page's rows join the second readings at their page.
        outputs[name].sort(key=lambda row: _page(row)[0])
    files = {name: jsonl(outputs[name]) for name in (PRIMARY, SECONDARY, NEW_PRIMARY, NEW_SECONDARY,
                                                      COMPARATIVE, PARATEXT)}
    files[FRAGMENT] = encoded({"schema_version": 1, "aliases": {OLD: aliases},
                               "secondary_witness_paths": {slug: sorted(paths)
                                                           for slug, paths in sorted(secondary_paths.items())}})
    files[RECORDS] = gzip.compress(jsonl(changes), mtime=0)
    files[CARVE_MAP] = encoded({
        "what": f"locus map of the rows of {OLD} that moved to {EUNAPIUS} when the Didot volume was divided "
                "into its works; the loci are unchanged. Written by scripts/repair_didot_philostratus_scope.py "
                f"with its record in {AUDIT}/changes.json.",
        "date": recorded_at[:10], "source_urn": OLD, "source_sha256_before": INPUTS[PRIMARY],
        "source_sha256_after": sha(files[PRIMARY]), "residual_urn": OLD, "locus_map": carve,
        "reverse": "scripts/repair_didot_philostratus_scope.py undo"})
    if set(files) != output_inventory():
        raise ValueError("Didot volume output inventory changed")
    counts = dict(sorted(counts.items()))
    counts["original_rows"] = sum(len(value) for value in rows.values())
    counts["original_greek_tokens"] = sum(len(GREEK.findall(row["text"])) for value in rows.values()
                                          for row in value)
    return files, {key: dict(sorted(value.items())) for key, value in units.items()}, counts


def archive_evidence(before):
    """What the archived rows alone show about the repeated pages; replayed by verify."""
    rows = {name: _rows(before[name], name) for name in INPUTS}
    pages = defaultdict(list)
    for row in rows[PRIMARY]:
        pages[_page(row)[0]].append(row["text"])
    repeated = {}
    for page, repeat in sorted(REPEATED_PAGES.items()):
        kept, dropped = "\n".join(pages[repeat["keeps"]]), "\n".join(pages[page])
        repeated[str(page)] = {
            **repeat, "rows": [len(pages[repeat["keeps"]]), len(pages[page])],
            "greek_tokens": [len(GREEK.findall(kept)), len(GREEK.findall(dropped))],
            "runs_of_the_second_copy_the_kept_one_lacks": lacking_runs(dropped, kept),
            "runs_of_the_kept_copy_the_second_one_lacks": lacking_runs(kept, dropped)}
    return {"repeated_pages": repeated,
            "repeated_pages_method": "The running heads of both scan pages print the same page number and the "
                                     "same first line, read from the scan by two independent readers. Of the "
                                     "two copies, the one with the higher net attested score "
                                     "(collapse_duplicate_reads.py: attested minus twice unattested tokens "
                                     "against build_ocr_quality_report.py's attestation set) stays served; "
                                     "runs of three or more words that either copy lacks are listed, so "
                                     "what the second reading holds is enumerated, not assumed.",
            "repeated_pages_scores": REPEATED_PAGE_SCORES}


def target_evidence(root, before):
    """The comparative targets as they stood at the split, and how the rows at each boundary match them.

    For each comparative unit: its first and last rows of some length, in page order, against the target's
    text, and as a control the nearest such rows of the neighbouring units against the same text. Recorded
    once, not replayed: a later correction of a target changes these measurements, not the decision.
    """
    rows = {name: _rows(before[name], name) for name in INPUTS}
    ordered = []
    for name in (PRIMARY, SECONDARY):
        for row in rows[name]:
            page, number = _page(row)
            if len(words(row["text"])) >= 8:
                ordered.append(((page, number, name == SECONDARY), unit_of(page, number), row))
    ordered.sort(key=lambda item: item[0])
    targets, anchors = {}, {}
    for key, definition in UNITS.items():
        slug = definition.get("canonical_target")
        if not slug:
            continue
        raw = local_path(root, f"data/corpus/{slug}.jsonl").read_bytes()
        target_rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
        if not target_rows or any(row.get("urn") != slug for row in target_rows):
            raise ValueError("A Didot volume comparative target is not a served primary: " + slug)
        targets[slug] = {"sha256": sha(raw), "rows": len(target_rows),
                         "sources": sorted({row.get("source", "") for row in target_rows}),
                         "editions": sorted({row.get("edition", "") for row in target_rows})}
        text = " " + " ".join(word for row in target_rows for word in words(row["text"])) + " "
        positions = [i for i, item in enumerate(ordered) if item[1] == key]
        first, last = positions[0], positions[-1]
        previous = next((i for i in range(first - 1, -1, -1) if ordered[i][1] != key), None)
        following = next((i for i in range(last + 1, len(ordered)) if ordered[i][1] != key), None)

        def measured(i):
            return None if i is None else {"locus": ordered[i][2]["locus"], "unit": ordered[i][1],
                                           "four_word_hits": anchor_hits(ordered[i][2]["text"], text)}
        hits = [anchor_hits(ordered[i][2]["text"], text) for i in positions]
        anchors[key] = {"target": slug, "first": measured(first), "last": measured(last),
                        "preceding_other_unit": measured(previous), "following_other_unit": measured(following),
                        "all_rows_four_word_hits": [sum(h[0] for h in hits), sum(h[1] for h in hits)]}
    foot = [ordered[i][2] for i in range(len(ordered)) if ordered[i][1] == "epistulae-other-version"]
    epistulae = " " + " ".join(word for row in [json.loads(line) for line in local_path(
        root, f"data/corpus/{UNITS['epistulae']['canonical_target']}.jsonl").read_bytes().splitlines()]
        for word in words(row["text"])) + " "
    foot_hits = [anchor_hits(row["text"], epistulae) for row in foot]
    return {"comparative_targets": targets, "anchors": anchors,
            "epistulae_other_version_against_the_served_epistulae": [sum(h[0] for h in foot_hits),
                                                                      sum(h[1] for h in foot_hits)],
            "method": "Rows of at least eight words, normalized to unaccented lower-case Greek letters, in page "
                      "order (a second reading after the served one); four-word sequences of the row found in "
                      "the target's whole text. OCR noise and editorial differences keep the rates of the same "
                      "text below one; the neighbouring rows of other units are the control."}


# The measurement behind REPEATED_PAGES' choice of the copy kept served, made once on the archived rows with
# collapse_duplicate_reads.score against build_ocr_quality_report.build_attestation (its inputs change with the
# corpus, so it is recorded, not replayed): {scan page: net attested score}.
REPEATED_PAGE_SCORES = {
    "580": 160,
    "598": 156,
    "582": 172,
    "600": 178,
    "622": 120,
    "624": 97,
    "775": 34,
    "785": 32
}


def _before(root, audit=None):
    raw = (Path(root) / AUDIT / "before.json.gz").read_bytes()
    if audit is not None and sha(raw) != audit.get("before_sha256"):
        raise ValueError("Didot volume original-byte archive changed")
    values = json.loads(gzip.decompress(raw))
    return {name: None if value is None else base64.b64decode(value, validate=True)
            for name, value in values.items()}


def _current(root, name):
    path = local_path(root, name)
    return path.read_bytes() if path.is_file() else None


def recorded(root=ROOT):
    root = Path(root)
    path = root / AUDIT / "changes.json"
    if path.is_file() != (root / AUDIT / "before.json.gz").is_file():
        raise ValueError("Didot volume authority or exact preimage archive is missing")
    return path.is_file()


def state(root=ROOT):
    """'unrecorded', 'active' (every output is the split's postimage), 'undone' (every output is its preimage),
    'partial' (each output is one or the other: an interrupted apply or undo), or 'changed' (an output is
    neither: a later change)."""
    root = Path(root)
    if not recorded(root):
        return "unrecorded"
    audit = json.loads((root / AUDIT / "changes.json").read_bytes())
    before = _before(root, audit)
    if set(audit.get("outputs", {})) != output_inventory() or set(before) != output_inventory():
        raise ValueError("Didot volume record inventory changed")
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
    """Whether the split stands. A record whose outputs are neither all its postimage nor all its preimage
    stops every consumer: run apply or undo to finish an interrupted one, and peel a later change first."""
    current = state(root)
    if current in ("partial", "changed"):
        raise ValueError(f"The Didot volume split is neither fully in effect nor exactly undone ({current})")
    return current == "active"


def verify(root=ROOT, *, active_only=True, replay=True):
    root = Path(root)
    audit = json.loads((root / AUDIT / "changes.json").read_bytes())
    if (audit.get("schema") != SCHEMA or audit.get("inputs") != INPUTS or audit.get("source") != SOURCE
            or audit.get("recipe_sha256") != recipe_pins() or audit.get("qualification") != QUALIFICATION
            or audit.get("reversal") != REVERSAL or audit.get("before_encoding") != "base64"
            or {key: {k: v for k, v in value.items() if k != "counts"}
                for key, value in audit.get("units", {}).items()} != UNITS):
        raise ValueError("Didot volume recipe or source qualification changed")
    before = _before(root, audit)
    if set(before) != output_inventory() or set(audit["outputs"]) != output_inventory():
        raise ValueError("Didot volume original inventory changed")
    if any(before[name] is not None for name in output_inventory() - set(INPUTS)):
        raise ValueError("The Didot volume split may not overwrite another file")
    for name, expected in audit["outputs"].items():
        if active_only and (sha(_current(root, name)) if _current(root, name) is not None else None) != expected:
            raise ValueError("Didot volume output changed after the split: " + name)
    for key, definition in UNITS.items():
        target = definition.get("canonical_target")
        if target and not local_path(root, f"data/corpus/{target}.jsonl").is_file():
            raise ValueError("A Didot volume comparative target is no longer served: " + target)
    evidence = audit.get("evidence", {})
    if (set(evidence.get("anchors", {})) != {key for key, value in UNITS.items() if value.get("canonical_target")}
            or any(value["target"] != UNITS[key]["canonical_target"] for key, value in evidence["anchors"].items())
            or set(evidence.get("comparative_targets", {})) != {value["canonical_target"] for value in UNITS.values()
                                                                 if value.get("canonical_target")}):
        raise ValueError("Didot volume boundary evidence does not cover the comparative units")
    if replay:
        outputs, units, counts = build(root, before, recorded_at=audit["recorded_at"])
        if ({name: sha(raw) for name, raw in outputs.items()} != audit["outputs"]
                or counts != audit["counts"]
                or {key: value["counts"] for key, value in audit["units"].items()} != units):
            raise ValueError("Didot volume routing does not reproduce")
        if {key: evidence.get(key) for key in archive_evidence(before)} != archive_evidence(before):
            raise ValueError("Didot volume repeated-page evidence does not reproduce")
    return audit, before


def _stat_key(path):
    if not path.is_file():
        return None
    status = path.stat()
    return (status.st_size, status.st_mtime_ns, status.st_ctime_ns, status.st_ino)


def _signature(root):
    names = sorted(output_inventory() | {AUDIT + "/changes.json", AUDIT + "/before.json.gz"})
    return tuple((name, _stat_key(root / name)) for name in names) + (
        ("recipe", _stat_key(Path(__file__))),)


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
        raise ValueError("Didot volume record changed")
    return audit["outputs"], _before(root, audit)


def peel(root, name, raw):
    """The bytes a file of the split held before it, for the checks of records written before the split.

    `raw` is the file's current bytes (None when it is absent). For a file of the split whose bytes are the
    split's postimage, the archived preimage (None for a file the split created); any other file as it is.
    A later change to an output therefore reads as itself, and an earlier record's check of it fails until
    that change peels itself as well.
    """
    root = Path(root).absolute()
    name = Path(name).as_posix()
    if name not in output_inventory() or not recorded(root):
        return raw
    signature = tuple((part, _stat_key(root / part)) for part in (AUDIT + "/changes.json",
                                                                   AUDIT + "/before.json.gz"))
    outputs, before = _archive(str(root), signature)
    if (sha(raw) if raw is not None else None) != outputs[name]:
        return raw
    return before[name]


def alias_fragment(root=ROOT):
    if not recorded(root) or not active(root):
        return None
    checked_state(root)
    return {**json.loads((Path(root) / FRAGMENT).read_bytes()), "authority": {
        "path": AUDIT + "/changes.json", "sha256": sha((Path(root) / AUDIT / "changes.json").read_bytes())}}


def ledger_metadata(root=ROOT):
    """The OCR ledger's run provenance for the two served works of the volume, while the split stands.

    data/ocr_works.json describes the OCR run of each work. The Himerius row described the whole volume as one
    work; the Eunapius row is the part of that run the split carved out.
    """
    root = Path(root)
    if not recorded(root) or not active(root):
        return {}
    _, before = checked_state(root)
    pages = defaultdict(set)
    for name in INPUTS:
        for row in _rows(before[name], name):
            page, number = _page(row)
            pages[None].add(page)
            pages[unit_of(page, number)].add(page)
    authority = AUDIT + "/changes.json"
    return {
        OLD: {"pages": len(pages[None]), "source_url": SOURCE["url"],
              "scope_note": "Historical whole-volume OCR of the Didot volume (Philostratus, Callistratus, Eunapius, "
                            "Himerius), not this many pages of Himerius. The division of the volume into its works "
                            "and the preserved original rows are recorded in " + authority + "."},
        EUNAPIUS: {"pages": len(pages["eunapius"]), "source_url": SOURCE["url"],
                   "scope_note": "Carved from the whole-volume OCR of the Didot volume formerly served as Himerius "
                                 f"(scan pages {min(pages['eunapius'])}-{max(pages['eunapius'])}); the division and "
                                 "the preserved original rows are recorded in " + authority + "."},
    }


def _publish(root, values):
    """Write each file whole through a temporary file and a rename, with the file's previous mode (0644 for a
    new one); on an OS error, put back what was replaced."""
    originals = {name: _current(root, name) for name in values}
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


def apply(root=ROOT, *, recorded_at=None):
    """Record the split, then write its outputs. The record goes first, so an interrupted run leaves each
    output either as it was or as the split writes it, and apply or undo finishes from there."""
    root = Path(root)
    if recorded(root):
        current = state(root)
        if current == "active":
            raise ValueError("The Didot volume split is already in effect")
        if current == "changed":
            raise ValueError("A Didot volume output changed outside the split; restore it first")
        audit, before = verify(root, active_only=False, replay=True)
        if recorded_at is not None and recorded_at != audit["recorded_at"]:
            raise ValueError("Reapplying the frozen Didot volume record cannot change its timestamp")
        outputs, _, _ = build(root, before, recorded_at=audit["recorded_at"])
        _publish(root, {name: raw for name, raw in outputs.items() if _current(root, name) != raw})
        return verify(root)[0]
    before = {}
    for name in output_inventory():
        before[name] = _current(root, name)
        if name in INPUTS and before[name] is None:
            raise ValueError("Didot volume input is missing: " + name)
        if name not in INPUTS and before[name] is not None:
            raise ValueError("Didot volume destination already exists: " + name)
    stamp = recorded_at or datetime.now(timezone.utc).isoformat()
    outputs, units, counts = build(root, before, recorded_at=stamp)
    raw = gzip.compress(encoded({name: None if value is None else base64.b64encode(value).decode()
                                 for name, value in before.items()}), mtime=0)
    audit = {"schema": SCHEMA, "recorded_at": stamp, "source": SOURCE, "inputs": INPUTS,
             "outputs": {name: sha(value) for name, value in outputs.items()},
             "before_sha256": sha(raw), "before_encoding": "base64", "recipe_sha256": recipe_pins(),
             "units": {key: {**definition, "counts": units[key]} for key, definition in UNITS.items()},
             "counts": counts, "qualification": QUALIFICATION,
             "evidence": {**target_evidence(root, before), **archive_evidence(before)},
             "reversal": REVERSAL}
    _publish(root, {AUDIT + "/before.json.gz": raw, AUDIT + "/changes.json": encoded(audit)})
    _publish(root, outputs)
    return verify(root)[0]


def undo(root=ROOT):
    root = Path(root)
    audit = json.loads((root / AUDIT / "changes.json").read_bytes())
    before = _before(root, audit)
    if (set(before) != output_inventory() or set(audit["outputs"]) != output_inventory()
            or any(sha(before[name]) != pin for name, pin in INPUTS.items())
            or any(before[name] is not None for name in output_inventory() - set(INPUTS))):
        raise ValueError("Didot volume undo inventory changed")
    if state(root) == "changed":
        changed = sorted(name for name, expected in audit["outputs"].items()
                         if _current(root, name) != before[name]
                         and (sha(_current(root, name)) if _current(root, name) is not None else None) != expected)
        raise ValueError("Undo later changes before the Didot volume split: " + ", ".join(changed))
    _publish(root, {name: before[name] for name in audit["outputs"] if _current(root, name) != before[name]})


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=["apply", "verify", "undo"])
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--recorded-at")
    args = parser.parse_args()
    result = (apply(args.root, recorded_at=args.recorded_at) if args.mode == "apply" else
              verify(args.root)[0] if args.mode == "verify" else undo(args.root))
    if result:
        print(json.dumps(result["counts"], sort_keys=True))


if __name__ == "__main__":
    main()
