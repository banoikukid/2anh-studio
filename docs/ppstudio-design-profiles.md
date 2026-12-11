# PPStudio headless design profiles

This opt-in adapter exposes existing Studio visual/style/layout resources to a
caller that authors flat SVG, without importing another slide engine. It is not
a replacement for the full upstream structured template workflow.

```powershell
python tools/vi/ppstudio_design.py --list
python tools/vi/ppstudio_design.py --profile modern-soft
python tools/vi/ppstudio_design.py --profile executive-editorial --authoring-context
```

The first three profiles are Modern Soft, Executive Editorial and Learning &
Story. The caller/LLM chooses the profile by audience and communication purpose
or an explicit user preference; there is no extra model request or keyword
classifier. Modern Soft is the default when no profile is selected.

The contract combines original PPStudio palette, typography, spacing and
composition defaults with sections read directly from bundled visual/style
references. Its layout keys refer to existing page types and do not imply that
structured layouts were installed. Caller safety, format and brand constraints
take precedence. The current Cherry flat SVG contract still excludes images,
gradients and filters; do not relax it to implement a style.

Use the contract **instead of** the old fixed TeaRus design prompt when Cherry
integration is approved, not as conflicting additional instructions. Keep
provider routing and deck schema unchanged. This candidate does not modify
Cherry. Validate the actual before/after PPTX on the workstation before pinning
a new release. Unit tests establish the contract and contrast of default
palette combinations, not aesthetic or rendered acceptance.
