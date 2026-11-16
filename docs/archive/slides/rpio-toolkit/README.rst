RPIO toolkit slide
==================

A single-slide replacement for the supplied toolkit overview. It retains the
RoboChart-to-AADL-to-code workflow, code skeleton generation, deployment package
generation, distributed deployment, and the link to RAP.

The text remains editable. The central illustration is split into seven named
picture objects: four stages and three connecting links. Select them in
PowerPoint's Selection Pane to move, resize, crop, recolour, or replace a part.
The images remain raster artwork; their internal lines are not vector objects.
The illustration is conceptual, rather than a screenshot of the modelling tools.
The project mascot and funding details are retained from the supplied material.

Build on Windows with Microsoft PowerPoint installed:

.. code-block:: powershell

   ./docs/archive/slides/rpio-toolkit/build.ps1

The composable PowerPoint file, preview, loose PNG parts, and a ZIP containing
those parts are written to ``output/presentations/``. The original slide output
is preserved. The full original illustration remains embedded behind each
PowerPoint crop, so the crop boundaries can be adjusted later.
The build creates a hidden presentation and leaves existing presentations open.
