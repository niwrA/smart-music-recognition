"""Three-way exact event evaluation against independently adjudicated source.

This module does not align measures, infer missing events or vote between
recognizers. Voice, part, staff, chords, rests and written pitch are retained.
"""
from collections import Counter
from dataclasses import dataclass
from .polyphonic_evaluation import PolyEvent


@dataclass(frozen=True)
class PairedCounts:
    source_events: int
    both_correct: int
    smr_only_correct: int
    comparator_only_correct: int
    neither_correct: int
    smr_extra: int
    comparator_extra: int
    shared_extra: int
    smr_unknown: int
    comparator_unknown: int

    @property
    def smr_exact_measure(self):
        return self.comparator_only_correct == self.neither_correct == self.smr_extra == 0

    @property
    def comparator_exact_measure(self):
        return self.smr_only_correct == self.neither_correct == self.comparator_extra == 0


def compare_adjudicated_cell(source, smr, comparator, *, source_basis):
    """Score one independently aligned part-measure cell, without fuzzy matching.

    Source must be independently reviewed and fully resolved. The caller must
    establish that source basis and voice mapping before comparing outputs.
    Unknown candidate pitches count as extra/unmatched, never shared errors.
    A shared extra is the same known event beyond source multiplicity; it is
    not proof that both engines made the same underlying recognition mistake.
    """
    if not isinstance(source_basis, str) or not source_basis.strip():
        raise ValueError('independent source adjudication basis required')
    groups = tuple(tuple(es) for es in (source, smr, comparator))
    if any(not isinstance(e, PolyEvent) for es in groups for e in es):
        raise ValueError('explicit polyphonic events required')

    def known(e):
        return all(h.pitch.alter is not None for h in e.heads)

    if not all(map(known, groups[0])):
        raise ValueError('unresolved independent source pitch')
    r, a, b = (Counter(e for e in es if known(e)) for es in groups)
    ua, ub = (sum(not known(e) for e in es) for es in groups[1:])
    ca, cb = r & a, r & b
    both = ca & cb
    extra_a, extra_b = a - r, b - r
    total = sum(r.values())
    n, na, nb = (sum(c.values()) for c in (both, ca, cb))
    return PairedCounts(total, n, na-n, nb-n, total-na-nb+n,
                        sum(extra_a.values())+ua, sum(extra_b.values())+ub,
                        sum((extra_a & extra_b).values()), ua, ub)
