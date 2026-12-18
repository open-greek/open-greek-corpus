# Proclus, In Timaeum vols. 2 and 3: one reading per page

`data/corpus/proclus.in-platonis-timaeum-commentaria.jsonl` serves Diehl's
Teubner edition of Proclus' commentary on the *Timaeus* (vol. 1 1903, vol. 2
1904, vol. 3 1906) from the Internet Archive scans of the three volumes. Locus
`proclus_timaeus_vV_NNNN.L` is line L of page NNNN of volume V's scan; page N
is page N of the volume's PDF, leaf n{N-1}. It is not Diehl's printed page,
which the running heads carry.

Volumes 2 and 3 were served twice, as two OCR readings of the same scans:

| Rows (0-based) | Reading | Edition label before | Loci |
|---|---|---|---|
| 0-5506 | vol. 1 | `qwen36-proclus_timaeus_v1` | `v1_*` |
| 5507-12536 | the first, whole-page reading (running head, text and apparatus in page order) | `qwen36-proclus_timaeus_v1` | `v2_*`, `v3_*` |
| 12537-16372 | the single-column reading (one crop of the text block, the running head dropped) | `qwen36-proclus_timaeus_v2-singlecol`, `-v3-singlecol` | `v2_*`, `v3_*` |

671 scan pages are in both readings, 152 only in the first and 5 only in the
single-column reading (vol. 2 pp. 179 and 234, vol. 3 pp. 18, 53 and 126).
2,415 loci named a row of each; a reader resolved each to the first. The
duplicate-page checks key a row by its page and so never saw two readings of
one page. `scripts/repair_proclus_timaeus_readings.py` serves each page once,
and `scripts/check_served_loci.py` now refuses any served locus that names
rows of two editions, and any page with OCR rows of two editions that no
record declares.

## Decisions

- Each page both readings hold serves the title and body rows of one reading.
  Which one is recorded per page in `changes.json` (`decisions.pages`), with
  the basis of the choice. Of the 671 pages both readings hold, 619 serve the
  single-column reading's body and 50 the first reading's; 2 are gaps (below).
  By basis, for the 669 pages that are not gaps:

  | Basis | Single-column body | First-reading body |
  |---|---|---|
  | the margin | 307 | 36 |
  | a gate | 3 | 5 |
  | close pages, by the tie rule (the close sample found the single-column reading better) | 286 | 0 |
  | read in one of the three samples, by its own settled places | 22 | 8 |
  | read in one of the three samples, a tie there, so its sample's rule: the tie rule on vol. 3 p. 223, the margin decision on vol. 2 p. 98 | 1 | 1 |
  | all | 619 | 50 |

  The two gaps, vol. 3 pp. 375 and 376, were held and had too few settled
  places for the reading to decide them. They serve the first reading's rows
  and none of the single-column reading's.

  596 pages serve rows of both readings: most often the first reading's running
  head or apparatus beside a single-column body (`composed` in `pages`).
- No row is split, joined or changed in its text. A served row is a row of the
  input with at most its edition label or its line number changed.
- The first reading's running head gives the book and the *Timaeus* reference,
  and on some pages Diehl's printed page number. It stays served beside a
  single-column body. Where the single-column reading has a
  head of its own (vol. 3 p. 345), its head goes with its body.
- The apparatus rows of a reading that alone has an apparatus of at least 8
  tokens are kept whichever reading keeps the body; an apparatus of fewer
  tokens is kept only with the body. Where both readings have an apparatus,
  the body reading's is kept, unless the other's has at least 1.5 times the
  tokens and the body reading's apparatus is not at the end of a body row.
  An apparatus at the end of a body row goes with that row, and is served
  only where the row is. The record names the reading whose apparatus rows
  each page serves (`apparatus_rows_served` in `pages`). Of the 671 pages both
  readings hold, 139 serve the first reading's apparatus rows and 369 the
  single-column reading's. 163 serve no apparatus row: on 147 neither reading
  has an apparatus; on 13 the single-column body's apparatus is served at the
  end of its body row; on vol. 3 p. 15 only the first reading has one, of 5
  tokens, beside a single-column body; and on two pages the apparatus the rule
  chose is at the end of a body row that is not served, so the served page has
  no apparatus (`counts.apparatus_inside_rows_not_served`):
  - vol. 2 p. 308: the single-column body has no apparatus. The first
    reading's (26 tokens, `Q D 14 cf. or. chald. 65 … 33 ἡ s: ἡ ll.`) ends its
    only row, which also holds the body and goes to the first-reading
    secondary file.
  - vol. 3 p. 118: the first reading keeps the body by a gate. The
    single-column reading's apparatus (87 tokens) has more than 1.5 times the
    tokens of the first reading's (16 tokens, row 6), which is a row of its
    own, so the rule chose it; but it ends the single-column reading's only
    row, which is not served. The first reading's apparatus row goes to the
    first-reading secondary file.
- Each page both readings hold, the two gaps aside, is checked after
  composition. PC1: no run of 8 or more base tokens may be served twice
  unless the body reading's own page has it twice. PC2: the other reading's
  body is aligned with the served page, and no aligned block may have 8 or
  more base tokens more than the served page there (less than half of them
  repeating runs of 6 of their own page). Where the readings vary, a run of 8
  of the other reading is often not on the served page word for word; PC2
  does not count such variants as body text lost. All 669 pages pass both
  (`pc1` and `pc2` in `decisions.pages`).
- Runs of apparatus that the served page lacks do not hold a page. The
  record lists those the same check found (`apparatus_runs_not_served`), on
  10 pages, each with 9 to 73 base tokens that the served page lacks: vol. 2
  p. 68 and vol. 3 pp. 16, 118, 127, 133, 190, 227, 265, 293 and 317. The
  check aligned the apparatus not served with the whole served page, body
  included, so it missed runs whose numerals, sigla and short words align
  with tokens scattered over the body, most often at the start or end of an
  apparatus. Aligned with the served apparatus alone, the apparatus not
  served also has runs of 9 to 26 base tokens that the served page lacks on
  vol. 2 pp. 67, 242, 259 and 308, and vol. 3 pp. 118 (the first reading's
  row 6), 181, 200 and 284, and on vol. 2 p. 259 a second run of 11 that only
  a check by runs of three finds (`apparatus_runs_the_check_missed` in
  `changes.json`). The decisions stand as checked; serving these runs is left
  to a later record.
- Within a page the served rows run head, then title and body, then apparatus,
  each in numeric line order. Volume 1 stands first and unchanged, then
  vol. 2 and vol. 3 in page order.
- A first-reading row that stays served keeps its locus. A single-column row
  that stays served on a page both readings hold takes its line number plus
  100 (`v2_0010.1` becomes `v2_0010.101`), so no locus names two rows; on a
  page only it holds it keeps its locus.
- The rows not served go whole to one secondary file per reading,
  `data/corpus_secondary/proclus.in-platonis-timaeum-commentaria.first-reading.jsonl`
  and `….single-column-reading.jsonl`, with `rank: secondary`, a
  `secondary_reason` and `kept_reading` (the reading whose rows of the same kind
  the page serves, or `none`).
- The first reading's rows of vols. 2 and 3, served or not, take the labels
  `qwen36-proclus_timaeus_v2-fullpage` and `qwen36-proclus_timaeus_v3-fullpage`.
  "fullpage" says what the rows are: whole pages in page order. Volume 1 keeps
  `qwen36-proclus_timaeus_v1`, the single-column rows keep theirs, and the
  record keeps every row's old label. The source registry lists the served
  labels; the work's default edition stays volume 1's.
- The index of vol. 3 is in the scan twice: scan pages 487-493 and 495
  (printed pp. 470-476 and 478) again at 497-503 and 505. Only the first
  reading holds them. Where the rule of 9 August 2026 for repeated leaves holds
  for a pair, the copy with the lower net attested score goes to the
  first-reading secondary file with `repeats_scan_page`; where it does not,
  both copies stay served. The rule holds for three pairs: printed pp. 470,
  474 and 476, whose scan pages 487, 491 and 493 go to the secondary file while
  497, 501 and 503 stay served. For the other five (printed pp. 471, 472, 473,
  475 and 478) it does not, and both copies stay served; `changes.json` gives
  both copies' scores and token counts (`decisions.repeated_printed_pages`).

## Criteria

The criteria were fixed and posted, with their sha256, before anything they
decide was measured; `changes.json` names the posted rule's hash and date
(`pre_registration`). Per page they count, for each reading, the words the
corpus's non-OCR text does not attest inside the places where the two readings
differ, and the junk tokens of its body (a hyphen between Greek letters inside
a row, a token mixing scripts, markup, uncomposed combining marks, bare margin
numerals and letters). The reading with fewer by a margin keeps the body;
three gates take it from a reading that has lost its marks, repeats a block of
its own page, or lacks a block the other has. Pages within the margin follow
one rule, set by a sample of close pages read on the page image by two
independent blind readers, with a third reading where they differed. Two
further samples tested the margin decisions the junk count made. Pages that
failed a check were held and read the same way, and keep the first reading
where the check could not settle them. `changes.json` gives the full wording
(`criteria`), and `legend` says what the codes in the decisions stand for
(the section numbers of the posted rule, the gates G1-G3, the samples M_A and
M_B, A3, PC1 and PC2, and the fields of `measures`, `sample` and `decided`).

The readers read each place on a sheet: the page images with the place boxed.
An audit of the boxes came first, and a place whose box failed it was counted
but not read. The tests rest on the places that kept a sheet: 203 of the 316
places of the scored kinds in the close sample, 105 of 150 and 94 of 140 in
the two samples of margin pages. The audit took most of the others (110, 42
and 45), and no floor was set on that share (`sample_places` in
`changes.json`). Every test still had the pages it needed: all 16 close pages
and all 8 pages of each margin sample had 5 or more settled places.

## Gaps

The fix serves what the readings hold; it adds no reading. Scan pages that no
reading has, served or not (`gaps.fixed` in `changes.json`):

- vol. 2: 1, 2, 4, 5, 6 (front matter); 329 and 332 (printed pp. 321 and 324
  of the Scholia);
- vol. 3: 1, 2, 3, 4, 7, 8, 11, 12, 13, 14 (front matter); 384, 387,
  389-392 and 474 (printed pp. 368, 371, 373-376 and 458 of the index).

Vol. 2 printed pp. 148-149 are missing from the Internet Archive scan. The
pages the 13 July 2026 ingest dropped (vol. 2 p. 339; vol. 3 pp. 377, 393, 412,
436, 447, 466, 467, 473, 479, 485, 527) are not restored by this fix; the record
of the restored pages, written after it, serves them again
(`docs/proclus-in-timaeum-restored-pages.md`). That ingest also dropped vol. 3
pp. 496 and 504, the scan's second copies of the index pages 486 and 494, which
are served. Page 496 repeats page 486. Page 504 has 179 tokens against page 494's
126, and only 86 of its 175 runs of five base tokens are on page 494 (each
page's rows in numeric line order), so it may hold index entries that page
lacks. This fix does not restore them
(`gaps.fixed.second_copies_deleted_on_13_july_2026`). Both readings of the six
reshot leaves (vol. 2 pp. 20, 23, 41, 42; vol. 3 pp. 36, 37) stay in the
secondary file of 9 August 2026, which this fix reads and does not change.

Two held pages, vol. 3 pp. 375 and 376, had too few settled places for the
reading to decide them (1 and 0, with 2 and 0 settled lines). They serve the
first reading's rows, unchanged, and none of the single-column reading's
(`gaps.pages`, with the reasons in `gaps.decided`). On 147 pages that both
readings hold, neither reading has the apparatus; reading it would be new OCR.

## Evidence

`changes.json` holds, per page, the decision, its basis, each row's class
(head, title, body, apparatus) in each reading, the measures, the sample
counts of a page read in a sample (settled places, and each reading's errors
there), the checks after composition, and the composed pages;
`records.jsonl.gz` holds every row of vols. 2-3 as it was, where it went, and
its alias. The scans are the Internet Archive items named in `changes.json`
(`source`), with the PDFs' md5 and sha1.

## Citations and corrections

Every locus served before still names its row with the same text, or has a
passage alias in `passage-aliases.json`, which the work index composes with
the passage aliases of the other records:

- a single-column locus whose row stays served under line + 100 resolves to it;
- a locus whose row left the served file resolves to that literal row in its
  secondary file (`storage: secondary`, declared in `secondary_witness_paths`),
  with `current`, the served row where the old row's text starts on the page:
  the first run of five of its words, without marks (four or three when no run
  of five is unique; the whole row when shorter), that the served page holds
  exactly once, searched first among rows of the same kind. Without such a run
  the alias is a landing on the literal row, without `current`.

There are 4,304 aliases: 1,291 single-column loci to the same row under
line + 100; 2,941 loci to a literal row in a secondary file with `current`, and
43 without (landings); and the 29 loci of the three index copies not kept, 28
with `current` and 1 landing.

The locus map
`data/corpus_changes/proclus.in-platonis-timaeum-commentaria.locus-map.two-readings.json`
lists every single-column row served under a new locus, from its old locus
(`locus_map`, 3,579 rows), and among them the 2,288 whose old locus also named
the first reading's row (`single_column_rows_at_shared_loci`); those old loci
keep their passage aliases to the first reading's row. An OCR correction keyed
to an old locus can follow its row through the map only where the old locus is
no longer served. Where the old locus still names a served row of the other
reading, most often the first reading's running head beside a single-column
body, a router that matches by locus alone resolves to that row instead.
Corrections keyed to rows now in a secondary file no longer route to a served
file; their readings stay in those rows.

## Earlier records

- The 13 July 2026 ingest (`proclus.in-platonis-timaeum-commentaria.reocr-coverage.json`)
  stays as it is. Its note that the 12,558-row volume 1 was kept unchanged is
  wrong: those rows were the 5,507 of volume 1 and the first reading's 7,051 of
  vols. 2-3 under volume 1's label. Its reversal no longer undoes anything
  without undoing every later record first.
- The 9 August 2026 collapse of repeated leaves compared neighbouring leaves of
  one scan only, so it never saw that the two readings repeat each other. Its
  secondary file is read, not changed, and its 21 first-reading rows keep the
  label `qwen36-proclus_timaeus_v1`.
- The work's OCR provenance (`data/ocr_provenance/proclus.in-platonis-timaeum-commentaria.json`)
  described a masked two-column run of volume 1 as the work's edition, with the
  label `qwen36-proclus_timaeus_v1-masked`. That run was staged on 12 July 2026
  and never served: no version of the served file holds the label. The record
  now names the three readings that are served, by the labels this fix gives
  them, with the md5 and sha1 of each volume's scan and the page offset of the
  loci (locus page N is scan leaf N-1). It keeps the masked run's description
  under `staged_never_served`. No record gives the render or the layout of the
  first reading, and the provenance says so.
- The medial-breathing and Cyrillic-letter records pin the file's earlier bytes.
  Their checks read it through this fix's `peel`, which returns the archived
  input while the file is exactly this fix's output, and then through the Didot
  split's. A record written after this fix on its files names its own `peel`
  in `scripts/proclus_timaeus_later_records.py`; this fix, its consumers and
  its `peel` then read each file through it, as the fix left it. A later change
  that names none reads as itself and fails those checks until it peels itself
  in turn.

## Reversal

```sh
python3 scripts/repair_proclus_timaeus_readings.py verify
python3 scripts/repair_proclus_timaeus_readings.py undo
```

`apply` writes the record before the outputs, so an interrupted apply or undo
leaves each output either as it was or as the fix writes it; either command
finishes it, and every consumer refuses the state until then. `undo` restores
the exact original file and removes the files the fix created; it refuses while
a later change sits on an output. Rebuild the derived indexes, the registry and
the OCR ledger afterwards.
