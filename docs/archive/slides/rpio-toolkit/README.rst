RPIO toolkit slide
==================

A single-slide replacement for the supplied toolkit overview. It retains the
RoboChart-to-AADL-to-code workflow, code skeleton generation, deployment package
generation, distributed deployment, and the link to RAP.

The text remains editable. The central illustration is a conceptual image,
rather than a screenshot of the modelling tools. The project mascot and funding
details are retained from the supplied material.

Build on Windows with Microsoft PowerPoint installed:

.. code-block:: powershell

   ./docs/archive/slides/rpio-toolkit/build.ps1

The PowerPoint file and preview are written to ``output/presentations/``.
The build creates a hidden presentation and leaves existing presentations open.
