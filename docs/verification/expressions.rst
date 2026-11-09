Expression grammar audit
========================

The authority for this audit is ``docs/reference/language/robochart.xtext``, including its
inherited Xtext terminals. The executable inventory is
``tests/expressions/test_grammar.py`` (``RULE_CASES`` and ``TYPE_FORMS``).

This inventory covers each expression production and each type constructor. It checks
parsing and Python compilation, plus selected independently specified evaluation
results. It is not a proof over arbitrary compositions or a complete RoboChart type
checker. A grammar alone does not specify all evaluation semantics.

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

Gaps fixed by this audit
------------------------

-  A type consumed following expression operators (``x is int and true``). Type parsing
   now stops at the end of the type expression.

-  Relation type spelling was corrupted by replacing ``->`` inside ``<->``.
-  Compound cast/check types were converted to guessed Python identifiers. They now call
   ``robo_type`` with the actual type spelling. A model may provide that resolver; the
   default raises ``TypeResolutionError`` at evaluation.

-  Python keywords in binder names produced invalid lambda source. Compilation now
   renames those binders without capturing surrounding variables.

-  Keyword member names and record fields produced invalid Python syntax.
-  Inherited line/block comments and escaped identifiers were not accepted.

Remaining semantic work
-----------------------

Translation witnesses now exist for all original expression rules. This does not justify
claiming every well-typed model expression has equivalent executable semantics. In
particular:

-  The expression-only API has no model symbol table: reference/enum resolution,
   user-defined types, and operation signatures depend on supplied model bindings.

-  Compound type resolution is explicit, but the runtime does not yet implement a
   structural RoboChart type system. A resolver must enforce the requested type; mapping
   ``Seq(int)`` to Python ``list`` alone does not check its element type.

-  Native Python collection/arithmetic semantics still need a separate semantic audit.
   For example, a set containing another set translates but native mutable Python sets
   cannot serve as its elements. Translation success is insufficient.

-  Infinite domains require an evaluation strategy. Finite test-domain results do not
   establish universal integer/real results.

The conformance export fails on translation errors. Runtime error rows must still be
reviewed to distinguish intentionally undefined expressions from runtime implementation
gaps; they are not evidence of semantic equivalence.
