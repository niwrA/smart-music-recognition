# Atomic score publication

The native owned-score writer verifies the musical model and serialized XML
before publishing. An MXL archive uses fixed ZIP member metadata and the
canonical uncompressed mimetype member. This makes repeated packaging of the
same XML deterministic within a fixed compression implementation.

The writer stages the exact bytes in a private temporary file in the
same directory, flushes and fsyncs the file, checks exact XML readback with the
consumer reader and checks exact container/file bytes, then atomically replaces
the destination. A rejected interpretation, invalid container, readback
mismatch, or ordinary I/O failure before replacement cannot truncate an
existing valid output. No automatic repair, pitch inference or reference-driven
correction is performed.

The guarantee is per file and assumes a filesystem supporting same-directory
atomic replacement. Directory crash durability, multi-file transactions,
concurrent-writer arbitration and third-party application playback are not
established. Hybrid byte-returning exports receive deterministic packaging;
callers remain responsible for their own file publication.

Original synthetic tests cover reproducible packaging, canonical archive
verification, all three file suffixes, injected fsync/replace failure,
readback disagreement, malformed XML, rejected MXL verification, and cleanup.
These are export safety tests, not evidence of full-score recognition accuracy.
