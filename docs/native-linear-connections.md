# Native straight note connections

A thin diagonal line can connect independently written notes rather than
serve as a beam, stem, hairpin or structural rule. The source-level
detector recognizes this family without claiming that the performance
instruction is definitely glissando, portamento or another gesture.

## Local evidence

`read_linear_connections` accepts directed endpoints and widths of
actual straight source rules. It requires a nonhorizontal low-angle
line, with a width and length bounded in staff-space units. Both ends
must be outside the relevant head boxes by a small positive gap.
Extrapolating the line must reach each independently placed notehead
center within a bounded staff-relative error. Competing placements,
unanchored lines, intervening physical staff heads, structural rules
and horizontal beam/ledger-like evidence do not qualify.

Only endpoints in the same part, staff and system may form a source
claim; all intervening physical measures must have contiguous regions.
The line's stroke envelope must remain inside that vertical part fence.
A linear connection supplies an `unresolved-linear-connection` span,
not a semantic MusicXML marking.

Use `exclusive_annotation_spans` to combine positive candidates from
independently proposed annotation families. A source member proposed
for multiple owners or roles must not be used by any of them. Existing
atomic source replay rules still require every member of an operation
to be independently accounted in each participating region.

## Hairpin lane coverage

The existing paired-stroke hairpin detector may now also return
positive whole-local claims. Joined lanes are restricted to contiguous
runs of measures sharing the same vertical lane. A missing lane cannot
be bridged and does not invalidate a separate complete lane elsewhere.
Other local annotation detectors remain separate.

## Validation and limitations

Original synthetic tests cover a note-to-note line, wrong ownership,
competing placements, structural rules, horizontal and beam-side
negative controls and mutually exclusive annotation roles. The
geometric thresholds are exploratory, not a calibrated classifier.
General line families, same-pitch connections, cross-staff and
cross-system connections and precise expressive semantics remain open.
Private-source diagnostics are not included in the repository.
