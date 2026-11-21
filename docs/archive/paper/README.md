# Journal paper revision

This revision corrects the obstacle-avoidance AADL example, aligns the
transformation diagrams with the implemented mapping, and adds testing after
the transformation descriptions. The paper retains its journal class,
section order, notation, and bibliography.

## Build the three versions

Run in WSL with Python 3, TeX Live, latexmk, latexdiff, and Inkscape:

```console
python3 docs/archive/paper/build.py
```

The build reads the reference sources in `docs/ignore/paper/src`. Those sources
and their third-party figures remain local. The baseline directory preserves
the original versions of edited sections; the SHA-256 manifest checks every
remaining reference file before building the original. The revised directory
contains replacement sections and editable SVG diagrams.

Figure 12 also has an editable diagrams.net source. Its icons were recovered
from the original PNG's embedded diagram. To regenerate the publication SVG,
export that source to a cropped PDF with diagrams.net, then import the PDF
with Inkscape's Poppler option and export plain SVG. This retains the native
layout and avoids HTML text rendering differences in the LaTeX build.

The build writes three PDFs to `output/pdf`: the original, the revision, and
the revision with additions and deletions marked by latexdiff. Changed graphics
are marked as well. Build files and logs are kept in `tmp/pdfs/paper-revision`.

The original retains its existing empty citation placeholders and stale section
reference. The revision removes the placeholders and corrects the reference
without inventing bibliographic references. Deleted placeholders can still
produce citation warnings in the marked comparison.

## Copy changes to Overleaf

The build also writes `output/overleaf-updates/` and a matching ZIP archive.
They contain only changed LaTeX sections and replacement PDF figures, with
paths relative to the original paper's source directory. Copy these files
into the existing Overleaf project and replace the matching files. Keep
`paper.tex` as the main document.

To refresh this folder without rebuilding the three manuscripts, run:

```console
python3 docs/archive/paper/overleaf.py
```

The update excludes unchanged sources, editable diagram files, build logs,
and the original and highlighted manuscripts. The PDF figures are ready for
Overleaf; SVG conversion is not needed there.

## Scope of the evidence

The 626-case FDR campaign is historical evidence from 26 October 2026, rather
than a fresh verification of the current node-based generator. Its table
separates completed checks, timeouts, unsupported forms, and oracle errors.
Current regression and real-client checks are reported separately. Neither
campaign constitutes a proof of semantic preservation.
