# Agent instructions

- Keep recognition evidence and musical interpretation separate. Store source coordinates, candidate scores and unresolved alternatives; never disguise a heuristic score as a calibrated probability.
- Do not silently normalize unusual music. Notation grammar may constrain valid interpretations; musical style is a soft prior and must be overridden by evidence.
- Make experimental components independently testable, preferably deterministic and CPU-capable. Use versioned, reproducible benchmarks; separate tuning, validation and held-out evaluation.
- Test from original synthetic fixtures or authorized materials. Never commit private scores, their derived images, personal information, or copyrighted test inputs/reference transcriptions. Do not fetch protected music.
- Maintain README and research documentation with changes. Distinguish implemented functionality from proposed work and measured results from assumptions.
- Capability Studio is the cloud-managed planning authority; do not generate or commit a .capability-studio folder or exported board. Reconcile current work before implementing overlapping changes.
