RPIO toolkit slide
==================

A single-slide replacement for the supplied toolkit overview. It retains the
RoboChart-to-AADL-to-code workflow, code skeleton generation, deployment package
generation, distributed deployment, and the link to RAP.

The text remains editable. The workflow has eight independent SVG components:
behaviour, architecture, code, package, laptop, edge computer, board, and robot.
They have transparent backgrounds, no drop shadows, and no links between parts.
The internal lines in the behaviour and architecture diagrams are retained.

Native PowerPoint connectors join the components. Their endpoints are attached
to the pictures, so the links follow when a component is moved. Use PowerPoint's
Selection Pane to select each SVG or connector. The SVG source files can also be
edited in a vector editor. The illustration is conceptual, rather than a
screenshot of the modelling tools. Project branding is retained.

Build on Windows with Microsoft PowerPoint installed:

.. code-block:: powershell

   ./docs/archive/slides/rpio-toolkit/build.ps1

The vector PowerPoint file, preview, loose SVG parts, and a ZIP containing those
parts are written to ``output/presentations/``. Previous slide outputs are
preserved. The original raster artwork remains in ``assets/workflow.png`` as a
reference and is not used in the vector slide.
The build creates a hidden presentation and leaves existing presentations open.
