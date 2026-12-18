# Proclus, In Timaeum: forms settled on rows that left the served file

The record in `data/corpus_changes/proclus-in-timaeum-reanchored-places/`
(`scripts/reanchor_proclus_timaeus_places.py`) writes on the served file of
Proclus, In Timaeum 33 word forms that two earlier records settled on rows
that are no longer served, and gives Greek letters to the one token of the
restored pages that has Cyrillic letters. It follows the record that serves
each page of vols. 2 and 3 once (`docs/proclus-in-timaeum-readings.md`) and
the record of the restored pages (`docs/proclus-in-timaeum-restored-pages.md`),
and takes the served file as the second leaves it.

## Why

Two records changed tokens of this file while it still served both OCR
readings of vols. 2 and 3:

- a medial-breathing record (24 November 2026) put the form the page prints
  where two independent readings of the page image agreed on it (two blind
  readings, or the first blind reading and a machine reading), for
  breathings and accents an OCR pass had misplaced inside a word (and where
  the print differs from the form the edition means only in a mark, the form
  its two checks of the page mean, with no printed form claimed);
- a Cyrillic-letter record (1 December 2026) put Greek letters in the place
  of Cyrillic ones that an OCR pass had mixed into Greek words.

The record of the two readings then moved one reading's rows of each page to a
secondary file, with their text as those records left it. Where a settled form
stood in a row that moved, the served page lost it: the served row that
carries the same printed line holds the other reading's token for the same
printed word. That token comes from another OCR pass. It may have the error the
earlier record corrected (a breathing or diaeresis in the wrong place), or
another error in its marks that the earlier record never met, since it read
only tokens with a breathing inside the word: of the edits below, 12 correct
only an accent of the served word and one only an iota subscript.

## The rule

For each place of the medial-breathing record whose row moved to a secondary
file, the served rows of its page are aligned with the moved reading's rows,
token by token on their base letters (letters without marks, case or
punctuation). The place goes to the served file only where:

- one served token is aligned one for one with it;
- the two base tokens on each side of it are the same in both readings;
- the served token's base letters are the settled form's.

Then a served word that is already the settled form is left as it is (and the
place is recorded on the served row), and a served word that is not takes the
settled form's marks. A word divided across two served rows is compared
joined, and left as it is; where it is not the settled form joined, the place
is not written. Where no token aligns, or the words beside it differ, the place
is not written either, and its form stays where it was settled, on its row in
the secondary file.

Each word of the served token takes the marks (breathings, accents, diaeresis,
iota subscript) of the settled form's word of the same rank, letter by letter.
Its letters stay, and so do the spaces, quotation marks and punctuation around
and between the words: `γόμφους’ οἱ` becomes `γόμφους’ οἳ`, and the quotation
mark that closes ‘πυκνοὺς γόμφους’ stays. In two words the served reading has
an OCR hyphen inside the row (`προ-εἴληφε`, `ἄν-ισοταχὲς`). The hyphen stays
(`προ-είληφε`, `ἀν-ισοταχὲς`), as it does in the served word `δι-εστὼς`, which
already has the settled form's marks; the hyphens inside rows are left to a
mechanical cleanup of their own.

The places of both records whose rows are served keep their text; the earlier
records re-key them to the served rows. The places on rows that moved stay
with those rows in the secondary files.

## The edits

33 forms on 27 rows of 26 pages. 31 are forms two independent readings of the
page image agreed on at this printed place (`breathing` edits): two blind
readings at 26 of them, and at the other five the first blind reading and a
machine reading, which the medial-breathing record counts as two readings
(`συνεχῆ` on `v2_0039.101`, `ἀν-ισοταχὲς` on `v3_0080.101`, `αὐτοσύστατόν` on
`v3_0283.101`, `προείρηκεν` on `v3_0338.101`, and the second `Ἅιδου` on
`v3_0368.103`). Two are forms the medial-breathing record's checks mean where
every reading gives the served word (`meant` edits, below). The row in the
secondary file that carries each form is named here and in `source` of each
edit. Every edit changes marks only: 12 an accent, 12 a breathing or diaeresis
with an accent, 8 a breathing, and one an iota subscript.

| Served locus | Was | Now | Marks that change | Settled on |
|---|---|---|---|---|
| v2_0037.2 | τοῦλάχιστον | τοὐλάχιστον | breathing and accent | v2_0037.1 (single-column reading) |
| v2_0039.101 | τριακονταέξ | τριακονταὲξ | accent | v2_0039.2 (first reading) |
| v2_0039.101 | συνεχῇ | συνεχῆ | iota subscript | v2_0039.2 (first reading) |
| v2_0058.101 | προεῖληφεν | προείληφεν | accent | v2_0058.2 (first reading) |
| v2_0058.101 | προεῖληφεν | προείληφεν | accent | v2_0058.2 (first reading) |
| v2_0133.2 | ταῦτόν | ταὐτὸν | breathing and accent | v2_0133.1 (single-column reading) |
| v2_0165.101 | προϋπάρχουσας | προϋπαρχούσας | accent | v2_0165.2 (first reading) |
| v2_0169.101 | πολυειδὴς | πολυειδής | accent | v2_0169.2 (first reading) |
| v2_0172.101 | αὐτὴ ἐν | αὐτὴ ἓν | breathing and accent | v2_0172.2 (first reading) |
| v2_0247.2 | ταυτὸν | ταὐτὸν | breathing (meant) | v2_0247.1 (single-column reading) |
| v2_0301.102 | ἀεὶ | ἀεί | accent | v2_0301.3 (first reading) |
| v2_0313.101 | προ-εἴληφε | προ-είληφε | breathing | v2_0313.2 (first reading) |
| v2_0315.101 | ταυτόν | ταὐτόν | breathing (meant) | v2_0315.2 (first reading) |
| v2_0322.101 | ταυτοῦ | ταὐτοῦ | breathing | v2_0322.1 (first reading) |
| v2_0322.101 | ταυτοῦ | ταὐτοῦ | breathing | v2_0322.1 (first reading) |
| v2_0322.101 | ταυτοῦ | ταὐτοῦ | breathing | v2_0322.1 (first reading) |
| v2_0322.101 | ταυτοῦ | ταὐτοῦ | breathing | v2_0322.1 (first reading) |
| v3_0030.1 | προεῖληπται | προείληπται | accent | v3_0030.1 (single-column reading) |
| v3_0039.101 | προῦφεστὼς | προϋφεστὼς | diaeresis and accent | v3_0039.17 (first reading) |
| v3_0061.102 | προῦκειτο | προὔκειτο | breathing and accent | v3_0061.3 (first reading) |
| v3_0080.101 | ἄν-ισοταχὲς | ἀν-ισοταχὲς | accent | v3_0080.2 (first reading) |
| v3_0127.101 | κάκεῖνο | κἀκεῖνο | breathing and accent | v3_0127.2 (first reading) |
| v3_0181.101 | κάκεινα | κἀκεῖνα | breathing and accent | v3_0181.2 (first reading) |
| v3_0217.5 | ταῦτόν | ταὐτὸν | breathing and accent | v3_0217.3 (single-column reading) |
| v3_0241.101 | κακεῖνο | κἀκεῖνο | breathing | v3_0241.2 (first reading) |
| v3_0265.101 | περιεῖληφεν | περιείληφεν | accent | v3_0265.16 (first reading) |
| v3_0283.101 | αὐτοσυστατὸν | αὐτοσύστατόν | accent | v3_0283.17 (first reading) |
| v3_0322.101 | κάκεινο | κἀκεῖνο | breathing and accent | v3_0322.2 (first reading) |
| v3_0338.101 | προεῖρηκεν | προείρηκεν | accent | v3_0338.2 (first reading) |
| v3_0339.101 | γόμφους’ οἱ | γόμφους’ οἳ | accent | v3_0339.6 (first reading) |
| v3_0368.102 | Αἰδοῦ | Ἅιδου | breathing and accent | v3_0368.2 (first reading) |
| v3_0368.103 | Αἰδοῦ | Ἅιδου | breathing and accent | v3_0368.3 (first reading) |
| v3_0368.103 | Αἰδοῦ | Ἅιδου | breathing and accent | v3_0368.3 (first reading) |

Each served row with such an edit carries the stamp `scan-reading-review` in
`corrections`, as other rows whose words follow a reading of the page image do.

The one token of the restored pages with Cyrillic letters, `πимελή` at vol. 3
p. 485 line 15, takes the Cyrillic-letter record's rule: of the words its
Cyrillic letters allow, only `πιμελή` is a known form. The Cyrillic-letter
record stamps no row, and this edit adds no stamp.

### The two forms the checks mean

At vol. 2 p. 247 (served `v2_0247.2`) and p. 315 (served `v2_0315.101`) the
served word is `ταυτὸν` and `ταυτόν`, without the coronis. Every reading of the
page image gives it so: both blind passes and both checks. The two checks call
the printed word a misprint and mean `ταὐτὸν` and `ταὐτόν` (on p. 315, two
readings each give `ταὐτὸν`, with the coronis, at three other places). The
medial-breathing record settled these places, on the other reading's rows, as
the forms the checks mean: where the print differs from the form meant only in
a mark, which is not evident at the resolution read, it lets the form meant
stand and claims no printed form. This record does the same on the served
rows. Each `meant` edit gives what the readings give (`read`) and the page
image and the box read on it (`page`):

| Served locus | Readings give | Now | Page image and box |
|---|---|---|---|
| v2_0247.2 | ταυτὸν | ταὐτὸν | p. 247 of the scan, `n246.jpg`, box 712,1443,827,1492 |
| v2_0315.101 | ταυτόν | ταὐτόν | p. 315 of the scan, `n314.jpg`, box 346,945,467,993 |

The scan is the Internet Archive copy of vol. 2
(`diehl-procli-diadochi-in-platonis-timaevm-commentaria-gr-lat-t.-2-1904`);
the boxes are in pixels of the page image (left, top, right, bottom).

### A mark left as served

At the three places of vol. 3 p. 368 the served row has an ASCII quotation
mark before the word, `"Ἅιδου`: the OCR's reading of the breathing and accent
printed before the capital. The edits leave it, as they leave all punctuation,
so the word shows its breathing twice. The same mark stands before a capital at
17 other places of the file; it is left, with them, to a mechanical cleanup.

## Checks

`verify` replays the record on its input (the served file as the record of the
restored pages leaves it, sha256 `1a8dfb11…`) and checks:

- the output with each edited row as it was is the input byte for byte; no
  row is added, removed or moved, and no other row or field changes;
- each edit is whole words at its place, and edits do not overlap;
- a breathing or meant edit changes marks only: the word before and after is
  the same once its marks are left out (an OCR hyphen inside it stays), each
  word has the settled form's marks, and its base letters are the settled
  form's;
- a meant edit's `read` is the served word as it stood, and `page` names the
  page image;
- the settled form stands at `source` in the secondary file, as the record of
  the two readings left it;
- the two base tokens before and after the place are `context` in the served
  row and in that secondary row;
- a Cyrillic edit changes only Cyrillic letters, to Greek ones, and leaves none.

## Earlier records

The record names its read adapter, `peel`, first in
`scripts/proclus_timaeus_later_records.py`. The records before it, and their
consumers, read the served file without these edits, as they left it. A record
written after this one names its own adapter there, before this one.

## Reversal

```sh
python3 scripts/reanchor_proclus_timaeus_places.py verify
python3 scripts/reanchor_proclus_timaeus_places.py undo
```

`apply` writes the record before the served file, so an interrupted apply
leaves the file as it was, and `apply` finishes it from the record. `undo`
restores each edited row as it was, and refuses while a later change sits on
the file.
