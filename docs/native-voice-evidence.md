# Evidence-ranked native voice interpretations

Musical grammar can reject impossible timelines but cannot by itself
establish which feasible reading is printed. This increment keeps
source-level engraving relations, bounded voice-role priors and exact
rhythmic feasibility separate.

## Evidence channels

- `associate_whole_accents` attaches separately recognized accent glyphs to
  supported whole-head stacks using normalized horizontal center and gap
  geometry. It searches all supplied stacks, allowing another staff to
  compete. Competing attachments and uncertain accent identity are
  retained, not used as positive separation evidence.
- `opposed_accent_pairs` requires two distinct uniquely attached marks,
  above and below adjacent pitch-disjoint stacks. It supports the
  hypothesis that these components are separately voiced but does not
  independently prove their simultaneity.
- `propose_vertical_stack_partitions` handles a large uniquely separated
  pitch gap inside one x-column when independently attached above/below
  marks support a possible split. At most one nearby displaced stack is
  included if its pitch steps fit exactly one component range without
  duplication. Mere pitch range, accent absence, and rhythmic convenience
  do not justify splitting a chord.
- Opposed stems on independently proposed simultaneous pitched events on
  one staff supply soft upper/lower voice-role preferences. Ordinary
  monophonic stem direction does not establish a voice role.
- `reviewed_voice_boundary` records the last pitched event per voice from
  a reviewed export-eligible measure, with exact part identity, ordinal,
  and compatible staff/clef scope. Only the immediately subsequent measure
  can receive a small continuation preference when one previous voice
  is clearly closer in staff-relative position. A provisional reading
  cannot seed reviewed continuation; context mismatch disables it.

## Bounded interpretation

`propose_single_displaced_pair_plans` produces four structural options
for a single supported adjacent whole-stack pair: sequential ordinary
stacks, a merged displaced chord, and parallel stacks in ordinary or
displaced-simultaneous onset layouts. It preserves all physical head/rest
sources, retains grace links (with explicit provisional anchor transfer
only when necessary), and refuses missing bound-staff coverage or
unsupported grouping conventions. More than one adjacent pair currently
requires another candidate-generation strategy. Vertical repartitioning
currently produces grouping proposals, not full automatic plan generation.

`rank_native_plans` checks identical source head identity/position/pitch
and rest scope across plans, then calls the exact parallel voice decoder
using source-specific bounded voice priors. An accent pair contributes one
structural support unit only if both separated components occupy the same
proposed onset column. Exact rhythmic feasibility and visual structure
scores are separate; an interpretation is not favored for containing more
events. Equal structural support stays ambiguous. A missing evidence stream
or truncated search prevents preference rather than treating an unexplored
option as impossible. Prior utility is separate from visual utility and
is never a calibrated probability. Continuity alone cannot choose between
structural alternatives.

All ranked outcomes remain **provisional** and cannot be exported via
the strict resolved-score API. Reviewed source inventories, pitch,
grace interpretation and exact mark coverage are still needed. The
current visual thresholds and prior weights are experimental and require
broader independent validation.

## Tests and local evidence

Run `PYTHONPATH=src python -m unittest discover -s tests -p test_native_voice_evidence.py`.
Original fixtures check unique/competing accent attachments, positive split
preference, no-accent abstention, context-fenced continuation, opposed
stems, source identity preservation, unresolved alternative protection,
vertical repartitioning and missing staff coverage.

On the locally authorized orchestral score, two page-one reviewed accent
identities were frozen. Across the later pages, 838 recognized accent
candidates were inspected against 90 whole-head stacks; 41 accent-to-stack
attachments were unique geometrically (not verified as 41 true positives).
Three adjacent-stack situations were identified:

- In the previously reviewed piano challenge, two accents attached
  uniquely to separate four-head stacks on opposite sides. Four
  structural plans were generated without manual voice constraints.
  Two were exactly rhythmically feasible: a merged displaced chord
  and simultaneous separated voices. The independent mark pair
  preferred the latter, agreeing with the earlier source-reviewed
  interpretation. Removing the accent evidence made the result ambiguous.
  The source inventory, grace link, effective pitch and mark coverage
  remained locally reviewed inputs, not unattended recognition.
- A second analogous passage has two opposite accents on a mixed x-column
  with a seven-step vertical gap and an adjacent displaced head.
  The vertical-partition reader proposed two four-head components.
  Source review supported the proposal, but a full rhythmic decoding
  of that passage was not performed.
- The remaining adjacent-stack case had no such accent relationship;
  no opposition/partition conclusion was made.

No aggregate accuracy or automatic export claim follows from these three
cases. No private score, reference, derived image or transcribed excerpt
is committed.
