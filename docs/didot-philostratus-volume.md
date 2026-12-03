# The Didot Philostratus volume

`data/corpus/himerius.declamationes-et-orationes.jsonl` (edition
`qwen36-himerius_dubner_didot`) was the OCR of a whole Didot volume, Internet
Archive `philostratorume00dbgoog`: *Philostratorum et Callistrati opera*
(Westermann), *Eunapii Vitae sophistarum* (Boissonade) and *Himerii sophistae
Declamationes* (Dübner), Paris 1849, scanned in its 1878 issue. Only about a
sixth of it was Himerius. `scripts/repair_didot_philostratus_scope.py` divides it
into its works. Locus page N is page N of the scan (leaf n{N-1}).

| Scan pages of the rows | Unit | Rows (served file + second readings) | Goes to |
|---|---|---|---|
| 13-19 | Westermann's preface notes | 10 | paratext |
| 20-236 | Philostratus, Vita Apollonii | 1,276 + 155 | comparative witness of `flavius-philostratus.vita-apollonii` |
| 237-322 | Philostratus, Vitae sophistarum | 499 + 16 | comparative, `flavius-philostratus.vitae-sophistarum` |
| 324-383 | Heroicus | 512 + 21 | comparative, `flavius-philostratus.heroicus` |
| 384-403 | Epistulae | 177 | comparative, `flavius-philostratus.epistulae-et-dialexeis` |
| 385-395, foot of the page | the other version of letters VII-XXXIX | 32 | paratext |
| 404-461 | Imagines | 605 | comparative, `philostratus-major-soph.imagines` |
| 460, 462 rows 1-10 | epigram on Telephus (AP 16.110) | 20 | comparative, `anthologia-graeca.anthologia-graeca` |
| 466-494 | Philostratus the Younger, Imagines | 73 + 17 | comparative, `philostratus-junior-soph.imagines` |
| 496-505 | Callistratus | 36 | comparative, `callistratus-soph.statuarum-descriptiones` |
| 545-624 | Eunapius, Vitae sophistarum, without Libanius | 551 served; 57 of repeated pages + 71 second readings | new primary `eunapius.vitae-sophistarum-didot-1849` and its secondary file |
| 590, 597 (and repeats) | Eunapius, Life of Libanius | 53 + 5 | comparative, `eunapius.vitae-sophistarum` |
| 633-658 | Dübner's preface, notes, appendix on Nicolaus | 98 | paratext |
| 660, 662.1-3 | Photius, cod. 165 and the heading of cod. 243 | 4 | comparative, `photius.bibliotheca` |
| 662.4-775, 781-785 | Himerius, Eclogae and Orationes | 1,176 served; 5 of a repeated page + 167 second readings | stays, same loci |
| 779, 791, 794 | Dübner's index | 3 | paratext |

Pages 506-544 hold no rows. Every printed boundary falls between rows, so every
row goes whole to one place.

## Decisions

- A row keeps its locus, edition, text and every other field. Only `urn`
  changes. Witness and paratext rows add `class`, `lang`, `source_work_title`,
  `source_work_key`, `original_work`, `original_path`, `source_scan_page` and
  `didot_volume_scope`, and `canonical_target` (witnesses) or `why_not_served`
  (paratext). A witness row's `urn` is a witness urn of its own (for example
  `flavius-philostratus.vita-apollonii-westermann-1849`), as in the Westermann
  1845 witnesses; `canonical_target` names the served work. Rows that came from
  the second-readings file keep its `rank` and `secondary_reason`, which
  describe them in `original_path`.
- Text that a clean primary already serves is a comparative witness, not a
  second lexical occurrence (the Westermann and Dübner 1855 precedents).
- No primary served Eunapius' lives other than Libanius: the First1K
  `eunapius.vitae-sophistarum` is the Life of Libanius alone. The other lives are
  a new expression with its own ID that shares the `tlg2050.tlg001` Work anchor
  (`data/tlg_crosswalk.json`). The two are complementary parts of one Work, not
  variant editions: `build_public_corpus.py` records the larger as the smaller's
  `lexicon_dedup` keeper, and since no row of one is a row of the other, nothing
  is discounted. The crosswalk lists the Didot entry before the First1K one, so
  `scripts/crosswalk.py` still resolves `tlg2050.tlg001` to the First1K work
  that its ingester writes. `scripts/validate_id_layer.py` counts the pair as
  its fifth shared-anchor pair while the split stands.
- The Eclogae (from 0662.4) are Photius' excerpts of Himerius, cod. 243. They
  are part of Himerius' work, as in the TLG's *Declamationes et orationes*, and
  stay with it although `photius.bibliotheca` serves them as well. Photius' own
  words around them (cod. 165, the heading of cod. 243) are witnesses.
- Westermann prints at the foot of pages 385-395, in smaller type, the other
  version of letters VII-XXXIX, abbreviated with dashes. It is not a continuous
  text and no primary serves it, so it is paratext with `lang: grc`. Row
  0393.7 joins the last line of the text above to the first lines of the block
  and goes with the block, which holds most of its words; row 0392.3 is letter
  XXIX with four lines of the block at its end and stays with the letters.
- The scan delivers printed pages twice. The duplicate-read merge had already
  served one copy of most of them; four pages had both copies served: Eunapius
  488 (scan 580 and 598), 490 (582 and 600) and 505 (622 and 624), and Himerius
  106 (775 and 785). The running heads of both copies print the same page
  number and first line, read on the scan by two independent readers. The
  scan establishes the duplicates. The net attested score ranks the two
  OCR copies for each repeat. The copy with the higher score (the criterion of
  `scripts/collapse_duplicate_reads.py`) stays served; the other moves to the
  secondary file of its work with `rank: secondary`, a `secondary_reason` and
  `repeats_scan_page`. Their readings are not merged. The record lists the runs
  of three or more words each copy lacks.
- Himerius keeps its ID; the work index counts only its own rows.

## Gaps the split does not fill

The OCR has no rows for Eunapius' printed pages 459, 467, 469, 471, 475, 487,
489, 502 (its running head only) and 503 (scan pages 551, 559, 561, 563, 567,
579, 581 and 599, 612 and 620, 613 and 621). The new work serves the lives with
those pages missing.

## Evidence

The record (`changes.json`) gives each unit's running heads and headings and,
for each comparative unit, the four-word matches of its first and last rows
against the target's text, with the neighbouring rows of other units as a
control; the other version of the letters against the served letters; and, for
each repeated page, the running head and first line read on the scan, the
copies' scores and what each copy lacks. Pages were checked against the scan
images.

## Citations and corrections

`passage-aliases.json` resolves every moved locus of the served file; the work
index composes it through `build_work_index._active_passage_alias_fragments`.
The rows of the repeated pages resolve to their second readings (`storage:
secondary`), whose files the fragment declares in `secondary_witness_paths`.
The work stays served, so a reader resolving a locus of it must consult the
passage map when the row is absent. The carve map
`data/corpus_changes/himerius.declamationes-et-orationes.per-treatise-carve.didot-1849-philostratus.json`
lets the OCR correction router follow the rows that moved to the Eunapius
primary. Corrections keyed to rows that became witnesses, paratext or second
readings no longer route to a served file; their readings stay in the moved
rows.

## Earlier records

The duplicate-read merge, the medial-breathing record and the Cyrillic-letter
record pin the pre-split bytes of the Himerius files. Their checks read those
files through the split's `peel`, which returns the archived preimage while the
file is exactly the split's postimage, and a file the split created as absent.
The Cyrillic record therefore still lists its places against the pre-split
file; the split moves rows whole, so every listed token is in exactly one of
its outputs, and a later change to an output reads as itself and fails those
checks until it peels itself in turn.

## Reversal

```sh
python3 scripts/repair_didot_philostratus_scope.py verify
python3 scripts/repair_didot_philostratus_scope.py undo
```

`apply` writes the record before the outputs, so an interrupted apply or undo
leaves each output either as it was or as the split writes it; either command
finishes it, and every consumer refuses the state until then. `undo` restores
the exact original files and removes the ones the split created; it refuses
while a later change sits on an output. Rebuild the derived indexes afterwards.
The crosswalk entry and the OCR ledger row of the new work remain as inert
metadata until removed.
