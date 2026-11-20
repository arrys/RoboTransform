Benchmarks
==========

The benchmark measures RoboChart-to-AADL conversion for the screw and TurtleBot input
models. It does not measure generated node execution or Redis delivery.

Run it from the repository root:

.. code-block:: console

   uv run --locked --no-dev python docs/development/benchmark.py --runs 250 --out-dir output/benchmarks --save-last --save-results

The output includes the mean, standard deviation, minimum, maximum, and outliers for
each model. Saved JSON files include individual results and a combined summary.
``--save-last`` also writes the final AADL output.

Compare runs on the same machine with the same inputs and tool versions. The
:download:`0.0.7-dev results <../archive/benchmarks-0.0.7.rst>` are a historical record,
not a measurement of the current generator.
