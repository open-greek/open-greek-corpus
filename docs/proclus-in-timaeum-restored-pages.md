# Proclus, In Timaeum vols. 2 and 3: the pages the 13 July ingest dropped

The record in `data/corpus_changes/proclus-in-timaeum-restored-pages/`
(`scripts/restore_proclus_timaeus_pages.py`) serves again twelve scan pages of
Diehl's vols. 2 and 3 that no row has served since the ingest of 13 July 2026.
It follows the record that serves each page of those volumes once
(`docs/proclus-in-timaeum-readings.md`), whose gaps name these pages.

## What the ingest dropped

Until 13 July 2026 the served file held 338 rows labelled
`qwen36-proclus_timaeus_v2` or `qwen36-proclus_timaeus_v3`, from an OCR pass at
400 dpi. The ingest of that day
(`proclus.in-platonis-timaeum-commentaria.reocr-coverage.json`) took them for
near-empty stubs of vols. 2 and 3, which the two new readings replaced, and
dropped them all. 276 of them, 2,831 tokens, were the only reading of twelve
scan pages:

- vol. 2 p. 339 (Diehl's printed p. 331, in the Scholia), 31 rows;
- vol. 3 pp. 377, 393, 412, 436, 447, 466, 467, 473, 479, 485 and 527, eleven
  pages of the indexes, 245 rows.

The other 62 are not restored. 22 are another reading of five pages that the
single-column reading serves (vol. 2 pp. 179 and 234, vol. 3 pp. 18, 53 and
126), which holds 79 to 90 per cent of their runs of five base tokens. 40 are
the scan's second copies of the index pages 486 and 494 (vol. 3 pp. 496 and
504), which the record of the two readings lists among its gaps.

## The rows

Each restored row is its row in the file as it was before the ingest (sha256
`c9502477…`, the `old.sha256` of the 13 July record), with only its edition
label changed. The new label names the volume of the page,
`qwen36-proclus_timaeus_v2-dpi400` on vol. 2 and
`qwen36-proclus_timaeus_v3-dpi400` on vol. 3, because the old labels did not
(index pages of vol. 3 carried `_v2`). `changes.json` keeps every row's exact
line and its old label (`label_before`). The rows are in the earliest version
of the file on record, of 10 July 2026. Before the ingest, only the
de-hyphenation of 11 July 2026 changed them, in 11 rows that it stamped
(`corrections`).

The rows go in page order among the served pages of their volume, each page's
rows in numeric line order. Nine of the pages stood in string order in the old
file (.1, .10, .11, ..., .2). No locus of these pages was served or aliased,
so no alias is needed. No row of the served file changes, and the file without
the restored rows is the input byte for byte.

The rows are served as that pass read them, with its OCR errors. Restoring
them changes no word.

## Checks

`verify` replays the record and checks it against its input:

- the served file without the restored rows is the input, and each restored
  row is its old row with only its label changed, from an old label to the
  label of its page's volume;
- the twelve pages, 276 rows and 2,831 tokens; no restored locus served before,
  in a secondary file of the work, or redirected by a passage alias;
- pages and lines in order, and no locus twice;
- no restored page shares a run of eight base tokens with another served page.
  With the rows of the work's secondary files, one page shares runs:
  vol. 2 p. 339 shares 7 runs of the numeral series of a diagram with the
  first reading's row of vol. 2 p. 184, which is in its secondary file.

The corpus-wide repairs of August to December 2026 ran while these rows were
not served. Measured on them with each repair's own rule: no spacing breathing
before a capital, no form of the grave repairs and no grave on a non-final
syllable, no code-point notation, no breathing inside a word. One token has
Cyrillic letters, `πимελή` at vol. 3 p. 485 line 15 (`later_repairs`). It is
left as it is, for the Cyrillic-letter record to take up on the served file;
the record of the re-anchored places gives it that record's rule, `πιμελή`
(`docs/proclus-in-timaeum-reanchored-places.md`).

The polytonic-loss detector (`scripts/report_polytonic_loss.py`) flags one of
the twelve pages, vol. 2 p. 339: 19 of its 319 Greek letters carry an accent,
just under the policy's minimum rate of 0.06. Most of the page is the numeral
series of a diagram, and numerals carry no accents. That report is a review
flag only and changes no text; the next corpus report lists the page among its
flagged pages.

## Earlier records

The record names its read adapter, `peel`, in
`scripts/proclus_timaeus_later_records.py`. The record of the two readings,
its consumers and the records before it (the Cyrillic letters, the medial
breathings) then read the served file without the restored rows, as they left
it. A record written after this one names its own adapter there, before this
one.

The 13 July record stays as it is. Its note that the rows it dropped were
stubs is wrong for these pages.

## Reversal

```sh
python3 scripts/restore_proclus_timaeus_pages.py verify
python3 scripts/restore_proclus_timaeus_pages.py undo
```

`apply` writes the record before the served file, so an interrupted apply
leaves the file as it was, and `apply` finishes it from the record. `undo`
restores the exact input and keeps the record, from which `apply` serves the
rows again; it refuses while a later change sits on the file. Rebuild the
derived indexes, the registry and the OCR ledger afterwards.
