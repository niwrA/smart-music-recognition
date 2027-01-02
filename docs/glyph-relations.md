# Native glyph relations

Native PDF glyph identity does not establish a musical event. The relation
layer joins independently reviewed, frozen-profile glyph matches to
independently placed heads and stems on the same PDF page.

* Flag: glyph origin near the free end of a uniquely supported filled-head
  stem, with extension toward the head; retain all chord heads sharing it.
  Evidence of a beam on that stem blocks a preferred flag attachment.
* Accidental: compatible staff-relative vertical anchor and left-hand gap.
* Augmentation dot: small right-hand gap and compatible interline position.
* Accidentals and dots require an independently confirmed event-body
  interval enclosing the mark and head. Header or repeat regions must not
  be included by the caller. Interval provenance is retained.
* Multiple plausible targets, ambiguous staff placement, competing marks
  and beam conflicts are reported rather than silently resolved.

The geometric residuals are in staff-space units, not probabilities. This
initial implementation uses provisional origin and distance rules; actual
glyph attachment anchors can vary with the engraving/font configuration.
An optional frozen attachment profile learns glyph-em-relative flag tips
and accidental pitch ordinates from at least two independent reviewed
relationships. Exact document/font/CID, symbol, direction and glyph-to-staff
scale gate transfer to later pages; conflicting calibrated offsets abstain.
Each calibrated candidate carries source page, glyph, head and review
references. Generic geometry remains for untrained regimes. The profile does
not learn chord spacing or dot placement yet. Dot chains, arbitrary chord-wide dot patterns, cross-staff flags and multiple voices sharing a stem are not fully modeled.

Reviewed embedded clef glyphs can also serve as opening placement references
alongside the existing native path-shape route, subject to document and
source namespace checks. Unpositioned known clefs block inherited pitch
context at their observed horizontal location.

These APIs retain evidence for later semantic decoding. They neither assign
rhythmic durations nor apply accidental state or export MusicXML. Tests use
original geometric fixtures; private score audit data is not in this repo.

## Joint chord-dot attachment and displaced accidentals

A unique shared-stem group of two to eight independently placed filled
or open heads may determine an otherwise ambiguous augmentation-dot
attachment. The source must provide exactly one candidate dot per head
with no external head/staff/measure alternative, and the complete
bipartite assignment must have exactly one perfect matching. Original
local alternatives and the joint-resolution reason are retained.
Incomplete, competing or multiply satisfiable assignments are not
resolved; multiple dots on one head remain outside this bounded rule.

An accidental may have a longer horizontal gap to a displaced whole
head only when a distinct pair of adjacent, independently placed whole
heads shares a positively supported wider ledger stroke, the target
occupies the right column, and the accidental is ordinarily adjacent
to the left column. Existing pitch ordinate, measure-body and competing
attachment checks are unchanged. This does not resolve the whole-chord
interpretation or infer accidental state outside that event.
