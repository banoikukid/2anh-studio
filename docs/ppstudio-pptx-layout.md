# PPStudio native PPTX layout diagnostics (Phase 02B)

Run after the upstream SVG checker and PPTX export, on the finished local file:

    python skills/ppt-master/scripts/pptx_delivery_check.py deck.pptx
    python tools/vi/ppstudio_pptx_layout.py deck.pptx --expected-slides 3

The second command reads actual native shapes, explicit run fonts/sizes,
paragraph breaks, text frame extents and insets. It reuses the upstream
DrawingML width estimator and checks likely frame overflow, slide boundaries
and unambiguous same-group rectangular backings. It does not alter the file.
The report has an input SHA-256 and no slide copy or user content.

Exit 0 / STATIC_CLEAR: no risks found within the supported static scope.
Exit 2 / NEEDS_REVIEW: estimated layout risk, ambiguous container, complex
text or an unsupported group transform.
Exit 1 / FAILED: invalid file, count mismatch or audit failure.

This is a narrow diagnostic for generated flat slides, not a general-purpose
PPTX rendering engine. It cannot certify the rendered result or actual font
substitution, and does not check all overlaps or inherited master objects.
The backing rectangle association is a heuristic, not proof of design intent.
Never use STATIC_CLEAR alone as the delivery authorization. Preserve native
editability and use PowerPoint preview on PC2 for the final visual gate.

CI includes a synthetic good/bad card with the real native exporter, mutation
of a native text frame after export, and failure cases. These fixtures do not
claim to reproduce the exact original Workshop incident. Keep the real
incident artifacts local for subsequent before/after verification. A later
integration can call the audit; the current Cherry runtime remains unchanged.
