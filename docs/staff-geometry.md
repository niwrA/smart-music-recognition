# Local staff geometry

The fixed horizontal projection remains the default clean-page detector.
The separate `staff_geometry` module tests a staff model in original raster
coordinates, including local tangent, height, spacing and line observations.

- Estimate local contrast against a slowly changing bright paper envelope.
  No symbols are removed or repaired.
- Search overlapping horizontal windows using bounded local slopes. Fit five
  consecutive independently supported projection bands to a regular lattice,
  using all five observed positions instead of one rounded pixel gap. Retain
  line positions, supports, interval, and fitted model. The utility is heuristic.
- Track adjacent observations by predicted height and spacing. A sufficiently
  long independent trace may extend only when four strong line observations
  and weak fifth-line evidence support the candidate in the next window.
  Missing line centres in such an extension remain null. Conflicting
  overlapping traces are suppressed; trim horizontal bounds to local line
  support rather than treating the entire search tile as observed.
- Rectify each candidate into a staff-relative raster. A piecewise linear
  top/spacing model maps source coordinates into normalized coordinates and
  back. The target spacing is configurable; increasing it resamples the
  original pixels, not inferred details. Keep original input and transformation.
  A vertical margin is explicit, and the crop can omit extreme ledger notes
  and cross-staff connections; do not treat independent rectifications as
  a complete grand-staff interpretation.

This is a geometry experiment, not automatic score-wide layout or MusicXML
recognition. Strongly rotated pages, abrupt folds, oblique perspective, very
short staves, staff-like diagrams and complex overlaps can still be ambiguous.
The current tracker uses a bounded horizontal slope range and simple adaptive
contrast, not lens correction, full two-dimensional perspective estimation,
or a calibrated quality metric. No end-to-end accuracy gain is implied.
Original synthetic tests check against known line functions rather than
recognizer-generated reference coordinates. Private development images and
their derived rasters/overlays stay outside this repository.

