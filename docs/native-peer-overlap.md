# Exact source crossings and arc accounting in peer timing


The page-clock reader now supports a two-pass, event-owned overlap proof.
From the first complete physical page inventory, `propose_peer_timing_overlaps`
derives only positive event roles (heads, attached accidentals, flags, dots,
stems, beams and bracket members). A crossing is eligible only when every
member of an atomic operation has one independent owner. Contradictory or
unresolved event roles and structural paint veto the proposal. Use
`extend_overlap_requests` and independently replay the extended visual
requests; then `confirm_owned_overlaps` returns the exact regional proof.
The page-clock reader re-derives the supported ownership claims, checks the
current document, region/scale and complete crossing inventory before using
the confirmation, and excludes foreign members only from the receiving
region's musical roles. It never removes those members from the visual
inventory. Unsupported cross-measure paths and unconfirmed crossings abstain.

A second, independent auxiliary role is a native engraved arc. Supply the
complete source glyph placement matrix, vector paths and staff geometry as
`PeerArcSources`. `propose_peer_arc_spans` uses the existing bounded
ribbon shape and exclusive same-staff endpoint association, additionally
requiring both unique endpoint placements to agree with the actual native
event membership. The result remains an unresolved tie/slur graphic;
written note durations and timing paths are not changed. Competing stem,
ledger, beam, bracket and structural sources cannot be treated as arcs.
Include the positive arc spans in the regional visual claims
(`spanning_scope_claims`) before replay. The clock reader re-derives the
spans from source geometry, and a cross-bar arc ceases to block a written
clock only if the entire same-part atomic crossing is independently
accounted for in every observed region. An arc crossing a part boundary
still blocks. A local arc only serves as a nonrhythmic role for its
accounted source. No playback attacks, tie semantics, pitch or voices are
established.

Original synthetic cases exercise two-pass foreign stem accounting in
ordinary, tuplet and parallel-staff clocks; competing/unknown roles and
stale proofs abstain. Additional cases exercise independently derived
local and same-part cross-measure arc roles, ambiguous endpoints, incomplete
head matrices, missing replay coverage and cross-part arcs.
