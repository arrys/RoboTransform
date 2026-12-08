Expressions
===========

An expression calculates a value. You can try one on its own with ``robotransform.expressions``:

.. code-block:: python

   from robotransform.expressions import compile_expression, evaluate_expression

   translated = compile_expression("if ready then 1 else 2 end")
   result = evaluate_expression("if ready then 1 else 2 end", {"ready": True})
   assert result == 1

``compile_expression`` returns the code for a short Python function. The
function takes a dictionary of names and values. ``evaluate_expression`` turns
your expression into Python and runs it. Put any names, functions, or record
builders your expression uses in the dictionary.

Rules and limits
--------------------

- The first item in a sequence or matrix has index 1.
- A set range includes both ends. If the start is above the end, the set is empty.
- Tests such as “for all” and “there exists” use ``false`` and ``true`` by default. For other types,
  give the test a finite set of values to check.
- Give the dictionary a value for each name from your model.
- Test the results to check that the Python code follows the RoboChart rules.

The generated Python functions run the translated expressions when signals
arrive. For actions such as sending a signal, see :doc:`/reference/pipeline`.

See :doc:`/development/setup` for how to run the tests and check which
parts of the expression parser they cover.
