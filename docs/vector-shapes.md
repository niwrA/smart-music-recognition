# Native PDF paint shapes (experimental)

Vector evidence can retain much more information than a raster image, when a
PDF contains drawing instructions for music symbols. In particular, a filled
compound path with an internal counter may be rendered with a hole. Extracting
the outer and inner subpaths as separate filled shapes destroys that information.

The optional `vector` extra supplies PDFMiner via pdfplumber. The
`read_painted_pages` adapter uses its paint callbacks rather than the layout
analyzer's per-outline objects. It keeps a one-based page number and paint
operation ordinal, full directed path, nonzero/even-odd fill rule, and a
conservative control-point envelope in top-left PDF media-box coordinates.
Only supported dark, fill-only line/cubic paths enter this channel.

## Matching an engraving profile

1. Measure local staff spacing independently (e.g. the vector staff lattice).
2. Review one or more paint operations and assign existing dictionary labels,
   without inferring rhythm or pitch from the path alone.
3. Freeze a `FrozenVectorProfile` for an explicit document/engraving/size scope.
4. On subsequent pages, compare each candidate using supplied staff spacing.
   Translation and uniform staff-relative scaling are normalized; rotation,
   reflection and actual staff-relative size are not discarded.
5. Compare complete contours, allowing cyclic start-point changes and contour
   ordering differences. Different fill rules and contour counts cannot match.
   The maximum matched control-point residual (in staff spaces) is compared
   against a heuristic threshold and inter-label margin. Keep alternatives,
   their training provenance, and explicit ambiguity/abstention.

The comparison uses a minimum-bottleneck contour assignment; an inaccurate
inner contour cannot be hidden by averaging it with a good outer contour.
The defaults are **heuristics**, not calibrated probabilities. Near candidates
outside the primary threshold are retained as ambiguous. Identical shapes
with different reviewed meanings remain ambiguous; musical context is a
separate downstream constraint. Training examples are frozen before transfer
pages; no automatic learning or cross-document transfer is implemented.

## Boundaries

This is not a glyph inventory, complete PDF renderer, or score decoder.
Text/font glyphs, stroke/fill combinations, unsupported color spaces and path
types, clipping, transparency, occlusion and grouped paths containing several
unrelated symbols are not interpreted. Different vector encodings of the
same visible shape may fail to match. The supplied staff spacing and scope
must be independently established; a matching path is not a verified
staff assignment, pitch, note duration or complete musical event.

Next experiments: relate native paths to staff-local positions and bounding
measure intervals, verify stem/head and rest/event structure independently,
and use the capture model to compare reviewed morphology to scanned symbols.
Evaluate independently reviewed positives, negatives and missed symbols,
not merely counts of repeated paths or agreement with another OMR engine.

Tests use original geometric paths and a minimal generated PDF. Keep
user-provided scores, their derived glyphs and private evaluation files out
of the public repository.
