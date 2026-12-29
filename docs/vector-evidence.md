# Direct vector evidence (experimental)

A born-digital PDF may contain regular staff rules and barline paths rather
than a raster image. Do not lose that information by treating every input as
a scan. Where the source contains supported primitives, use these directly
as an independent evidence channel. Where it does not, retain the raster
recognition path rather than guessing.

Install the optional adapter with `pip install -e '.[vector]'`. For an
authorized local PDF:

```python
import pdfplumber
from smart_music_recognition.vector_evidence import (
    page_rules, detect_vector_staffs, paired_bar_boundaries,
)

with pdfplumber.open("authorized.pdf") as document:
    page = document.pages[0]
    rules = page_rules(page)
    staves = detect_vector_staffs(rules, page.width)
    # Caller must independently establish the identity of the two staves.
    # For an explicitly verified pair at positions i and j:
    # boundaries = paired_bar_boundaries(rules, staves[i], staves[j])
```

The adapter uses native top-left page coordinates in PDF points and retains
page-local primitive identifiers. It admits supported dark filled rectangles
or stroked lines. Staff hypotheses require five near-equidistant long rules
with matching endpoints; overlapping distinct hypotheses abstain. A
paired-staff boundary hypothesis requires a narrow vertical rule spanning
both supplied staves. Close double strokes are grouped and source rule IDs
are retained. The methods do not infer instrument identity, staff pairs,
repeat semantics, or musical event meaning. A boundary interval is geometric
evidence rather than a verified complete measure.

Current limits include path outlines that do not expose rectangle/line
primitives, segmented staff lines, unusual colors or transforms, unconventional
numbers of staff lines, and discontinuous barlines. The geometric thresholds
are uncalibrated. No symbol extraction, glyph dictionaries, semantic
recognition or MusicXML export is implemented by this module. The adapter is
optional; the core recognition implementation does not require PDFPlumber.

Tests cover exact lattices, duplicated lines, a six-line ambiguous lattice,
short fragments, incorrect staff pairing, double bar strokes, one-staff
stems and color filtering. The fixtures are original geometric examples;
no private scores, crop data or reference transcriptions are included.
