# Exclusive native ownership at part boundaries

A part fence is a geometric crop, not a perfect segmentation of musical
ownership. A note, ledger line, stem, or attachment can legitimately have
visible paint in a neighboring instrument's crop. Assigning the whole region's
glyph inventory to that instrument is therefore incorrect.

The experimental two-pass contract is:

1. Build local positive source claims from independently placed musical events
   and symbols. Do not feed region inclusion, broad annotation spans,
   structural rules, or the reference transcription into this claim set.
2. Run the ordinary regional replay and audit crossings. Propose a cross-part
   overlap only if every member of the exact atomic paint operation has the
   same single local owner, that owner is one of the observed regions, the
   operation is already accounted for there, and the same atomic identity
   occurs in every reported region. Structural and opaque atoms are excluded.
3. Extend the foreign regions' **visual** replay requests with the complete
   canonical members. Do not add notes, durations, accidentals or ownership
   claims to them.
4. Independently replay the extended requests and confirm each candidate only
   if the exact document, page, region, scale and atomic operation remain
   identical and each affected region accounts for it.
5. Supply the confirmed read and remaining crossings to the rhythm and pitch
   screens. The foreign members (including safe rule aliases) are excluded
   only from local musical membership, not the replay inventory, and are
   retained for the owner's screen. Local events cannot borrow foreign
   positive glyph, beam, stem or accidental evidence.

Visual completeness still requires the entire replay to be eligible and
exact. Multiple owners, partial atoms, unsupported paint, stale proof or
failed replay do not authorize musical exclusion. This is not a general
cross-staff event assignment or annotation semantics solver, nor a proof that
the independent owner claim is musically correct. Keep reference comparison
separate and test against held-out scores. The current contract is limited to
native source operations and cross-part boundaries; no claims about scanned
images are implied.
