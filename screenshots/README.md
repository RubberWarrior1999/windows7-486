# Screenshot review and deterministic redaction

Seven screenshots were visually reviewed for publication on 2026-12-17.
Four System-control-panel images contained computer-identity fields. Their
public copies cover those values with solid, fully opaque black rectangles.
The remaining desktop/Setup screenshots showed no personal identifiers and
were retained byte for byte.

## What changed

- Computer name, full computer name, description and workgroup values are
  covered in the four System screenshots, including generic values.
- CPU identification, frequency display, RAM, Windows edition, emulator title
  and the rest of each screenshot are unchanged.
- JPEG sources requiring redaction were saved as lossless PNG, retaining the
  decoded pixels rather than recompressing the entire screenshot as JPEG.
- The outputs are flattened raster files. Original identity pixels and image
  thumbnails/EXIF/text metadata are not embedded behind the rectangles.
- No image-generation model was used. The user explicitly selected scripted,
  opaque redaction to preserve the technical screenshots as evidence.

## Verification and provenance

[REDACTION-REPORT.json](REDACTION-REPORT.json) records the original and published
SHA-256, dimensions, mask rectangles and the result of the pixel comparison.
The rectangle format is `x, y, width, height`. The script reloads each saved PNG
and checks both the intended opaque result and equality of all decoded BGRA
pixels outside the masked areas. Public PNGs were checked for embedded EXIF or
text chunks; none were present.

[PROVENANCE.json](PROVENANCE.json) distinguishes the private originals from the
public derivatives. Original image hashes are retained for provenance; original
pixels are not recoverable from those hashes or from the public redactions.

The original screenshots, earlier delivery ZIPs and the previous local Git
history remain **outside the public repository**. A new publication history
must be built from this sanitized tree; publishing the old local commit would
expose the original screenshots through history.

## Reproducing the redactions

On Windows/PowerShell with System.Drawing, use exact originals matching the
plan hashes and choose a new output folder:

```powershell
.\redactar_capturas.ps1 -InputDirectory C:\private\original-screenshots `
  -OutputDirectory C:\work\new-redacted-screenshots -PlanPath .\redaction-plan.json
```

The [script](redactar_capturas.ps1) and [plan](redaction-plan.json) do not contain
the original identity pixels. They never overwrite the inputs. Default palette,
resolution and color-management chunks are not personal image metadata.
