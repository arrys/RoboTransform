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

The detailed components follow the original illustration's perspective,
outlines, shading, and device detail. They replace the simplified redraw.
``refine_documents.py`` refines the three large document diagrams into smooth
geometric paths in the same perspective plane. The small devices retain the
detailed traces, including the robot's wheels, sensors, and body panels.
``assets/detailed-reference.png`` is an intermediate reference sheet produced
with the built-in image editor using ``artwork-prompt.txt``. The delivered SVGs
contain vector paths, not embedded raster images. Exterior glow is excluded
from the object silhouettes, and slide placement preserves each aspect ratio.

To reproduce the vector paths, install Pillow and vtracer 0.6.15 in an isolated
Python environment, make Inkscape available, and run ``trace-assets.py``. It also
runs the document refinement. The image editor is not needed to regenerate SVGs
from the saved reference sheet.

Build on Windows with Microsoft PowerPoint installed:

.. code-block:: powershell

   ./docs/archive/slides/rpio-toolkit/build.ps1

The vector PowerPoint file, preview, loose SVG parts, and a ZIP containing those
parts are written to ``output/presentations/``. Previous slide outputs are
preserved. The original raster artwork remains in ``assets/workflow.png`` as a
reference and is not embedded in the vector slide.
The build creates a hidden presentation and leaves existing presentations open.
