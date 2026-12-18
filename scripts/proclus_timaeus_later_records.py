"""The records written after scripts/repair_proclus_timaeus_readings.py on the files it wrote.

That record pins its outputs by their sha256 and archives their bytes. Its consumers (the work index's passage
aliases, the served-loci check, the OCR ledger and the source registry) stop as soon as an output is neither its
postimage nor its preimage, and `undo` refuses while a later change sits on an output.

A later record that changes one of those files (the served file of In Timaeum, a secondary file of it, the passage
aliases, the locus map) names its read adapter in LATER, the latest record first, as "module:function". The adapter
is the later record's `peel(root, name, raw)`: for a file of that record whose bytes are its postimage, the bytes the
file had before it (None for a file it created); any other bytes as they are. The earlier record then reads each of
its outputs through these adapters, as it left them, and so does its own `peel`, which the records before it use.

The list lives here, outside the earlier record's script, whose sha256 that record pins, so that a later record adds
itself without changing a byte of the earlier record. A later change that is not listed reads as itself, and the
earlier record's consumers refuse it.
"""

# "module:function" of each later record's peel, the latest record first.
LATER = (
    # The forms two earlier records settled on rows that left the served file, written on the served rows that carry
    # the same printed words, and the Greek letters of the restored rows' one Cyrillic token (data/corpus_changes/
    # proclus-in-timaeum-reanchored-places/).
    "reanchor_proclus_timaeus_places:peel",
    # The twelve scan pages the 13 July 2026 ingest dropped, served again (data/corpus_changes/
    # proclus-in-timaeum-restored-pages/); it reads the served file through the adapters named before it.
    "restore_proclus_timaeus_pages:peel",
)
