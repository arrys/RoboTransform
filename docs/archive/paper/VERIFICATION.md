# Revision checks

Checked on 9 November 2026 against the source at `e5c3da8`.

## Architecture and behaviour

- Parsed all nine top-level RoboChart files in `docs/ignore/obstacle`.
- Confirmed the `Application` and `MoveAndSense` controller processes and the
  five machine threads: `Simple`, `SkillsManager`, `Explore`, `Move`, and
  `Proximity`.
- Compared the selected proximity, gap, velocity, and movement connections
  with their source endpoints and directions.
- Confirmed that native generation rejects the example's clock expressions:
  `SkillsManager::SkillsManager: clock expressions require an rpclpy timer API`.
  The revised paper states this limitation.

The WSL regression run passed 705 tests. The real-client test initially failed
because its import paths omitted the local framework package. After setting
both required import roots, that test passed against rpclpy and Redis. Together,
these checks account for all 706 selected tests. No implementation changes were
needed for this paper revision.

The historical oracle table was checked against
`tests/evidence/combined/results.csv`: 548 expressions and 78 statements,
including 452 expected verdicts confirmed at both bounds, three prepared-only
checks, and 171 cases without an oracle verdict. This was not a fresh FDR run.

## Manuscript and PDF builds

The build checks the original source hashes before applying revised sections.
It compiles the original, revised, and latexdiff versions with the existing
journal class and bibliography. Editable SVGs are rendered to vector PDFs.

The revised manuscript has no undefined references or citations and contains
no occurrence of the excluded transformation name. The original retains its
existing citation placeholders. The marked comparison also retains deleted
placeholders, which can produce citation warnings. Existing typesetting
warnings in unchanged sections are preserved.

All pages were rendered for review. Figure 9, the updated mapping and adaptation
figures, the Plan behaviour, and the testing table were also inspected at a
higher resolution. Additions appear in blue with underlining; deletions appear
in red with strikeout. Replaced graphics are marked in the comparison.

## Diagram corrections

Figure 12 retains the original visual vocabulary: component icons, compartmented
source boxes, green rule groups and arrows, and blue AADL symbols. Each group
uses a single branch bracket. The source, transformation, and target arrows
share the same row coordinates.

Figure 15 preserves every path and symbol reference from the original vector
PDF. This restores both views, the six guarded planning branches, event ports,
the data input, nested action blocks, and completion signals. A note and the
caption distinguish the conceptual action decomposition from the current
single-thread implementation. The original geometry is retained rather than
replaced with a reduced state graph.

The Figure 9 legend was removed. Figure 12 was subsequently rebuilt from the
original PNG's embedded diagrams.net model, retaining its actual icons. Its
nine source and target rows share explicit centre coordinates, and the three
rule brackets meet the source rows. State, action, and transition records are
shown separately from architectural components. Machine-local variables are
distinguished from AADL data components. The diagrams.net source is retained
alongside the publication SVG.
