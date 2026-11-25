Expression grammar audit
========================

An expression is a piece of a design that gives a value. For example,
``speed > 0`` gives true or false. These tests check that RoboTransform
can read and translate examples of each expression and type rule. Some
tests also check the value the Python code gives.

The rules come from the :doc:`RoboChart grammar </reference/grammar>`.
The examples are in ``tests/expressions/test_grammar.py``, under
``RULE_CASES`` and ``TYPE_FORMS``.

.. list-table::
   :header-rows: 1

   * - Original rules
     - Parser / representation
     - Python translation
   * - Expression, LambdaExp, DefiniteDescription
     - Quantifier, Lambda, DefiniteDescription
     - Typed runtime calls retain declarations, condition, and body
   * - Iff, Implies, Or, And, Not
     - BinaryOp, UnaryOp
     - Comparisons and short-circuit Boolean operations
   * - Comp
     - Compare
     - Comparison and membership operations
   * - Declaration, LetExpression
     - Let
     - Lexically bound lambda and values
   * - IfExpression
     - Conditional
     - Lazy conditional expression
   * - TypedExpression
     - CastOrTypeCheck, TypeName
     - Cast/check against a bound type or explicit compound-type provider
   * - PlusMinus, MultDivMod, CatExp, Neg
     - BinaryOp, UnaryOp
     - Arithmetic, concatenation, and negation
   * - Selection, ArrayExp, CallExp
     - Attribute, Index, Call
     - Member access, one-based index helper, call
   * - RecordExp, FieldDefinition
     - RecordExpr
     - Named constructor arguments
   * - Atomic, RefExp
     - Literal, Name, collections
     - Literals, bound references, collections, typed comprehensions
   * - Row, VectorOrMatrixExp
     - VectorExpr, MatrixUnary
     - Lists and matrix helpers
   * - StateClockExp, ClockExp
     - ClockExpr
     - Named clock helper calls
   * - RangeAndParExp
     - RangeExpr or nested expression
     - Interval descriptors or grouped expression
   * - Type, RelationType, FunctionType, ProductType
     - TypeName
     - Preserve relation/function/product spelling
   * - VectorType, TypeRef
     - TypeName
     - Preserve vector, matrix, Set, Seq, qualified, variable, and
       parenthesized types

What these tests tell us
------------------------

- A successful translation shows that the tool could write Python for
  that example. Checking the answer is a separate step.
- To test a single expression, supply any names, types, or functions it
  gets from the model. For example, checking ``Seq(int)`` needs a rule
  that checks that every item is an integer.
- Some values work differently in Python. For example, an ordinary
  Python set cannot hold another ordinary set.
- Trying a few numbers can find mistakes. It cannot show that the answer
  is right for every number.

If an exported example gives an error, check whether the expression was
meant to give an error or whether the generated code has a bug.
