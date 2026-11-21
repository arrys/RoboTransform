Expressions
===========

The expression API compiles and evaluates RoboChart expressions independently of a
complete model. Import it from ``robotransform.expressions``:

.. code-block:: python

   from robotransform.expressions import compile_expression, evaluate_expression

   translated = compile_expression("if ready then 1 else 2 end")
   result = evaluate_expression("if ready then 1 else 2 end", {"ready": True})
   assert result == 1

``compile_expression`` returns Python lambda source accepting an explicit environment
dictionary. ``evaluate_expression`` uses the same compiler and shared mathematical
helpers. Supply model-specific names, functions, and record constructors through the
environment.

Semantics and limits
--------------------

- Sequence and matrix indexing is one-based.
- Set ranges include both bounds; descending ranges produce the empty set.
- Boolean quantifiers use ``false`` and ``true`` by default. For other types,
  give the quantifier a finite set of values to check.
- Model-specific symbols and compound types need appropriate environment bindings.
- Successful translation alone does not establish equivalence with RoboChart.

Generated rpclpy callbacks contain compiled expressions. They do not depend on a
deployed parser or AST interpreter. Statements follow the model parser and structured
AADL action path described in :doc:`/reference/pipeline`.

Verification
------------

See :doc:`/verification/expressions` for grammar coverage, :doc:`/verification/results`
for the recorded expression and statement campaign, and :doc:`/verification/unsupported`
for the analysis of unsupported oracle cases. These reports describe their recorded
campaign and tool versions.

The current regression and coverage commands are in :doc:`/development/setup`.
