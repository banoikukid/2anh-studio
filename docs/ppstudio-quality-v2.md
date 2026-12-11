# PPStudio V2 — quality roadmap

Baseline: c8acd23a889efc501eb9d2d85ecf3663c54fb690. Preserve MIT, NOTICE, attribution guards and native editable output. Do not change live Cherry until the fork is visually accepted and pinned.

## Evidence
The reported Vietnamese slide had text extending outside its cards. Exact source SVG/PPTX remain on the workstation; root cause is not yet established. Bundled font advances omit Segoe UI and many Vietnamese letters, including ạ, ả, ự, đ, ộ, ể, ệ, ố, ế. Existing text_measure.py shares the DrawingML estimator; visual_review.py renders SVG; pptx_delivery_check.py handles delivery/package checks. Reuse them. Cherry currently hardcodes a TeaRus palette and geometric accents across topics.

## P0: text layout and export QA
Capture a minimal sanitized failing SVG and native PPTX. Compare actual text metrics, authored geometry, text frame, insets, wrap, baseline, and PowerPoint rendering. Keep original text and editability. No global shrink or rasterization. Validate both Vietnamese normal/bold and other languages; existing regressions must pass. Add post-export rendered evidence; structural checks alone are not visual acceptance.

## P1: modern design
Reuse existing soft-rounded, editorial, swiss-minimal visual styles and brand/style/layout/deck contracts. Start with Modern Soft, Executive Editorial and Learning & Story; add Bento Modern, Data Storytelling and Premium Keynote only when useful. Select style by communication intent, keep brand separate, vary composition, use generous intentional whitespace and readable hierarchy. Avoid repetitive heavy cards and arbitrary decoration. Reference Presenton (layout/theme separation), Slide Maker (visual language), SlidePoise (editorial composition), PPTAgent (review), AutoPPT (planning). Verify licenses before copying any assets/code.

## Gates
Original synthetic fixtures, same-content before/after, native editable text, no clipping or unintended overlap, actual PowerPoint visual review, independent offline regression. Maintain attribution. No new provider, unnecessary framework, production migration or credential changes. Integrate the approved fork revision and design contract into Cherry only after acceptance.
