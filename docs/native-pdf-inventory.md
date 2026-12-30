# Native PDF paint inventory and regional completeness

The native reader previously needed externally supplied regional source
inventories and mask coverage. `PdfPaintReplay` independently enumerates
direct content-stream paint operations and replays the original PDF in a
fixed crop, preserving the graphics state, text positioning, clipping and
original embedded resources. Install with `pip install -e '.[vector,coverage]'`.

## Evidence contract

- Parse the direct page's painting operators separately from the native
  evidence reader. Match the operator-kind sequence with an instrumented
  PDFMiner trace, preserving glyph and paint ordinals even when the
  recognition reader skipped them. A multi-glyph text-show is indivisible;
  all its glyphs must be claimed. A simple stroked line rule is an alias
  only under unique geometric correspondence in both directions.
- Render the original and a serialized replay with identical crop,
  resolution, grayscale-plus-alpha and annotations disabled. Require exact
  pixel equality. Suppress every painter and require an empty alpha plane.
  Text suppression changes rendering mode, not the glyph advance; path
  suppression ends the path without discarding pending clips.
- Independently discover relevant operations by alpha-isolating recursively
  partitioned sets of painters. This includes opaque white painters and
  coincident black operations even if they make no incremental change to
  the final visible pixels. The isolated regional inventory must reproduce
  the original crop exactly. No recognition locations or candidate masks
  participate in finding this inventory.
- Semantics are supplied separately: only operations whose **all** source
  members are independently accepted are replayed. A remaining unclaimed
  operation, an unmatched mask pixel or any difference in premultiplied
  grayscale/alpha disqualifies a complete candidate. The result carries
  the exact document digest, page, crop, scale, operation members and
  render count; residual boxes are in local raster pixels.

Example with source-local interpreted glyph and line IDs:

```python
from smart_music_recognition.native_pdf_inventory import PdfPaintReplay

with PdfPaintReplay(local_path, page=1, region=(20, 40, 100, 90), scale=4) as replay:
    result = replay.audit(accepted_source_members, reference="independent semantic reading")
    print(result.audit.status, result.audit.unresolved_sources)
```

Member names are `glyph:N`, `paint:N` and uniquely traced `line:N`.
The supplied member IDs must belong to this exact PDF/page; an identifier
is not itself semantic validation. The adapter
`replay_event_rhythm_coverage` checks the digest, page, event membership,
known marks, stem alias and complete replay, before creating the existing
negative-mark coverage candidate. It still requires a genuinely fenced
event neighborhood and resolved mark roles: neither the crop nor the
semantic acceptance follows automatically from pixel equality.

## New annotation candidates

- A narrow single filled seven-vertex chevron with matched stroke
  thickness, symmetric aperture/axis and staff-relative scale proposes a
  crescendo/diminuendo. Small accents, thick wedges, curved and compound
  contours remain outside this template.
- In an independently fenced annotation lane, contiguous aligned text
  from document-local text font objects and optionally reviewed private-use
  slash keys is checked against a bounded chord-symbol grammar. Isolated
  root letters, unknown intervening glyphs, ambiguous rows and unsupported
  notation are not silently accepted. The result is a label candidate,
  not a harmonic-function inference or a MusicXML harmony export.

## Local validation

On the previously studied difficult authorized orchestral piano measure,
independent replay at 3 pixels per PDF point found 45 regional paint
operations among 2,167 direct page painters, using 286 renders. Full
serialized replay and independently discovered regional replay matched
the original crop exactly. Existing locally interpreted event, structural
rule and ornament claims covered 39/45 operations, leaving 579 unexplained
ink pixels. Removing one known flag increased unresolved operations from
six to seven and exposed additional residual ink.

Geometry proposed one hairpin; the fenced annotation lane with locally
identified text-font and slash roles yielded one five-glyph chord label.
With these additional candidate claims the regional audit accounted for
45/45, with zero unexplained, unsupported or differing pixels. Repeating
the audit at 6 pixels per point returned the same 45 operations and again
zero unexplained, unsupported or differing pixels after annotation claims.
Without the annotations, the higher-resolution replay exposed 1,885
residual pixels. This is
a real regional completeness **candidate** with source-reviewed inputs,
not an unattended score-recognition result or a PlayScore accuracy
measurement. Do not equate paint coverage with pitch, onset, voice,
notation semantics or export correctness.

## Limits and next research

The contract is intentionally bounded to ordinary direct-page painting.
Unsupported coordinate transforms at the page level, page transparency
groups, non-normal/masked/partially transparent extended graphics states,
text clipping, optional-content context, unknown operators, failed parser
alignment and replay-budget exhaustion abstain. External objects, inline
images, and shading remain opaque and unclaimable when they intersect
the region. Nested items are not automatically decomposed. Annotations
are excluded; raster quantization and clip boundaries limit what the
audit can observe. Unique line aliases exclude rectangles and multi-path
geometry. Extremely fine details need higher-resolution confirmation.

The current candidate adapter does not independently establish complete
measure ownership, a safe outer scope, text roles or final attachment
semantics. The next steps are automatic lane and source-role discovery,
multi-resolution inventory agreement, adaptive safe measure fences and
page-level inventory sharing to avoid hundreds of renders per region.
Then evaluate end-to-end coverage/abstention and parity across the
authorized full-score corpus, including part contamination. No protected
score, reference, image or derived transcription belongs in the repo.
