# Native-pixel capture matching (experimental)

Rather than enlarge a small raster and compare it to a crisp symbol, estimate
how a proposed symbol would produce the observed original pixels. This is a
separate evidence channel, not an inverse-image reconstruction method.

1. Supply an observed staff geometry and an explicit, independent calibration
   rectangle before testing any target glyph. Sample raw cross sections of
   staff lines. Estimate the background and search bounded line-width,
   Gaussian-blur, contrast and subpixel-phase combinations. Retain up to five
   distinct near-equivalent parameter hypotheses: line width and blur/contrast
   are not in general uniquely identifiable.
2. A separately selected broad dark ink region is needed for autonomous shape
   preferences. A minimum local plateau is required. Without it, the resulting
   profile may still expose alternatives, but it does not select a preferred
   class. An invalid anchor abstains. Neither anchor nor line calibration is
   allowed to overlap a target region on that page/staff.
3. For an explicitly supplied candidate position, render competing filled and
   open-head silhouettes from independent parametric shapes, combine staff-line
   ink before applying blur, integrate over native pixel apertures, and compare
   fractional darkness. Bounded subpixel offsets are considered for both classes.
   The model also compares the staff-only null hypothesis. A preference requires
   agreement across retained capture combinations, sufficient separation from
   the competing family, a better fit than staff-only, and bounded residual.
4. Return the source region, alternative errors, fitted centres and model
   provenance. These are heuristic residuals, not probabilities. They do not
   determine duration, stem ownership, pitch or whether the head is a half or
   whole note. The initial prototype lacks stems, ledger lines, neighbouring
   symbols, asymmetric blur, JPEG compression, and automatic anchor selection.

The capture profile is explicitly scoped to an engraving context and measured
source spacing. It is not automatically transferred across documents, and it
is not yet integrated with the complete measure reader or profile persistence.

## Reproduction

`PYTHONPATH=src:tests python tests/evaluate_capture_model.py`

The original generated fixtures draw varied filled/open heads at high
resolution with an independent renderer, blur and downsample them, and add
small sensor noise. They supply geometry, candidate locations, and a separate
broad dark calibration mark. Targets are outside the calibration regions.
The baseline uses the same candidate shape bank and capture calibration but
binary pixel-centre rasterization and thresholded observations. This measures
only known-position shape discrimination, not full recognition or parity.

On the frozen original synthetic cases (71 targets), binary comparison
returned 46 correct preferences, 7 incorrect, and 18 unresolved; native-pixel
comparison returned 70 correct, 0 incorrect, and 1 unresolved. These results
are specific to this generated fixture family, not a real-score accuracy
estimate. The synthetic fixture uses the same broad class of capture model
as the matcher, and provides known locations and independent calibration.
