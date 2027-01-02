# Embedded PDF glyph evidence (experimental)

A born-digital PDF can draw notation using text operations from embedded music
fonts, even when its Unicode-to-text extraction is meaningless. The native
glyph channel keeps the exact document SHA-256, indirect font resource
object number, and decoded character/CID. Font display name and optional
Unicode hints are diagnostic only. Two same-named fonts, two separately
encoded subsets, or a new file never share a trusted identity merely by name
or character code.

The optional vector extra supplies PDFMiner. Its text device handles text
positioning, including TJ spacing adjustments, and captures each supported
dark, upright, fill-only embedded glyph's native baseline and displayed em
scale. The extraction does not assume that a custom font code is a musical
symbol and does not fetch external fonts. Type3, direct/nonembedded resources,
rotated/sheared/vertical glyphs, non-fill text, clipping, transparency and
occlusion are not interpreted. Source occurrence ordinals are separate
from vector path IDs.

## Reviewed dictionary and placement

Review a glyph in its original visual context and assign a label from the
shared symbol dictionary. `FrozenGlyphProfile` transfers exact reviewed
identities to later pages of the same PDF and explicit engraving scope.
Relative display size must agree with at least one reviewed example by a
bounded heuristic tolerance. Labels that compete remain ambiguous; unknown
identities and size classes remain unresolved. The profile is immutable and
does not learn from its own predictions.

Font advance and ascent/descent metrics are **not** ink bounds. With
`outline_geometry=True`, embedded TrueType CIDFontType2 resources with
an explicit Identity CID-to-GID map can be read using fontTools. Actual
Bézier bounds in font units are transformed to the displayed glyph's
PDF coordinates. The program digest, glyph index and normalized bounds
are retained; no implicit CID-to-GID assumption or glyph-name lookup.
Malformed or unsupported programs and empty glyphs abstain on geometry.
TrueType bounds do not account for clipping, compositing or raster hinting.
A review
may optionally supply a measured ink envelope, which is normalized relative
to the glyph baseline and displayed em scale. A consistent same-identity
transfer provides a geometric box candidate. An identical supported native
outline in a reviewed example can also supply the box without manual bounds. Missing or conflicting boxes
do not prevent label evidence, but they prevent geometric placement.

Calibrated glyph-head matches can enter the existing native staff/ledger
and independent stem association API. That API rejects mixing glyph and
paint-operation namespaces until a physical-symbol fusion layer exists.
Uncalibrated glyph identities stay in the glyph inventory; absence from
the placed-head result must not be interpreted as silence. This is bounded native glyph geometry, not a complete event reader.

## Next experiments

- Extend outline bounds beyond explicit Identity maps for TrueType
  CID fonts (CFF, explicit mapping streams and simple encodings).
- Build a reusable reviewed font-geometry profile only when matching
  program/outline and encoding identity independently supports transfer.
- Associate recognized clefs, accidentals, flags, dots and rests with
  staff positions and predicted event structure. Preserve unsupported
  regions, cue/grace sizes and alternative interpretations.
- Combine calibrated glyph, outline and raster evidence without double
  counting the same physical mark, then compare complete musical events
  against independently reviewed reference scores.

Install the optional test fixture dependencies with `pip install -e '.[vector]'`.
Tests include original generated geometric embedded TrueType/PDF fixtures
(optional fontTools for test generation), distinct same-named resources,
position adjustments, hidden/rotated/nonembedded rejection, frozen profile
scope and scale guards, conflicting labels/geometry, and shared head
placement. Scores and their private derived profiles are not committed.
