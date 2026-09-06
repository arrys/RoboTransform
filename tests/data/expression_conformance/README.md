# Expression translation conformance suite

This handoff contains **93 RoboChart expressions and 507 deterministic input/output
rows**. Open `cases.csv` in a spreadsheet, or use `cases.json` for automation.
Each row contains a stable ID, RoboChart source, actual translated Python source,
input overrides, Python-source output, and Python-AST output.

These are **Python characterization results**, not independently verified
RoboChart answers. The RoboChart review is still pending. Do not infer semantic
equivalence from passing tests or from code coverage.

## Run and regenerate

From the repository root, using the project's Python environment:

```powershell
.venv\Scripts\python.exe -m pytest tests/test_expressions.py tests/test_actions.py tests/test_expression_conformance.py -q
.venv\Scripts\python.exe -m tests.export_expressions --output expression-review
```

The exporter writes both JSON and CSV. It requires an explicit destination and
overwrites `cases.json` and `cases.csv` there: use a separate directory for new
exports so completed reviewer work is preserved. Inputs use fixed Cartesian
products, with no randomness, current time, network access, or external services.

The catalogue is `tests/expression_cases.py`. Add an expression with a unique ID,
handwritten expected Python translation, and input dictionaries. `NUMBERS` covers
negative, zero, positive, equal and unequal pairs; `BOOLS` covers the complete
Boolean truth table; `DOMAINS` covers empty, singleton and multiple-binding cases.
Cases include undefined operations as well as successful results.

After reviewing intentional changes, regenerate the committed baseline:

```powershell
.venv\Scripts\python.exe -m tests.export_expressions --output tests/data/expression_conformance
```

Do not regenerate the baseline merely to silence a regression. Tests check actual
translations against handwritten Python, compare AST and source execution, check
selected independently specified outputs, and compare all exported rows against
the committed baseline. The baseline itself was generated from Python execution.

## Coverage

With `coverage` installed in the project environment:

```powershell
.venv\Scripts\python.exe -m coverage run --rcfile=tests/expression.coveragerc -m pytest tests/test_expressions.py tests/test_actions.py tests/test_expression_conformance.py -q
.venv\Scripts\python.exe -m coverage report --rcfile=tests/expression.coveragerc
```

The coverage command requires **100% statement and branch coverage**, with
no coverage exclusions. The report command fails below 100%. Scope is the whole
`src/robotransform/expressions/syntax.py` module, including its shared action parser.
The exported cases are expressions; action and malformed-input tests are separate.
Every concrete expression AST class is exercised. TypeLiteral's parser branch
requires an isolated mock (explained below), and abstract/defensive paths have
direct unit tests. Thus 100% does not mean every branch is reachable from RoboChart
source. It also does not mean exhaustive coverage of all values or compositions.

The evaluator in `expressions/runtime.py`, full model parsing, code-generation
integration, and all of RoboChart's type semantics are outside this suite's coverage
claim. The component runtime now uses this standalone expression package rather
than a second regex parser. Its existing execution profile uses one-based sequence
indexing and descending set ranges; this source-translation catalogue retains the
explicit Python fixture profile below for independent comparison.

## Reviewer workflow

1. Copy the exported files before editing. Match results using `id`.
2. Declare the variables and fixtures below in the RoboChart test environment,
   then apply the row's `inputs` overrides.
3. Evaluate `robochart`. For a lambda, apply the arguments in `inputs.apply`.
4. Compare the RoboChart result with `python_output` using the tagged JSON format
   described below. Record independent review results separately, keyed by `id`.
5. For real-valued results, agree a tolerance with the reviewer. JSON numbers do
   not encode an integer/real type distinction; compare RoboChart types separately
   when relevant. There is no automatic float tolerance in this suite.

`{"value": ...}` denotes success. `{"error": "ZeroDivisionError"}` (or another
Python exception class) denotes failure, not a RoboChart expected value. Record
the corresponding RoboChart undefined/error condition; exception names need not
match between languages. Sets are unordered, exported with deterministic sorting
as `{"type":"set","items":[...]}`. Tuples use the same structure with type
`tuple`, preserving order. Records use `{"type":"record","fields":{...}}`.
Sequences and vectors use JSON arrays; matrices use nested arrays. Interval
results are descriptors with `start`, `end`, `left_closed`, and `right_closed`.

## Input environment and explicit test assumptions

`tests/expression_support.py` is the executable fixture specification. These
**test-only** helpers supply functions that the translator emits but the package
does not implement under those names. They must be reviewed as assumptions, not
treated as an authoritative RoboChart interpreter.

Every input dictionary overrides this fixed environment:

| Name in RoboChart | Python binding / meaning |
| --- | --- |
| `pkg::value` | `pkg__value = 7` |
| `Color::red` | `Color__red = "red"` (symbolic test value) |
| `result`, `to`, `from` | `3`, `4`, `5` |
| `real` | Python `float` type; exported as `{"type":"type","name":"float"}` |
| `int`, `pkg::Type` | Python `int` type |
| `items` | Sequence `[0, 1, 2]` |
| `grid` | Tuple-indexed mapping with `(0, 1)` mapped to `9` |
| `matrix` | `[[1, 2], [3, 4]]` |
| `obj.value`, `obj.child::value` | `4`, `5` |
| `R` | Record constructor accepting the named fields in the expression |
| `answer()` | Pure function returning `42` |
| `add(a, b)` | Pure function returning `a + b` |
| `timer` | Clock elapsed time fixed at `7.5` |
| `pkg::state` | State elapsed time fixed at `3.0` |

Other names (`a`, `b`, etc.) come from the row. Local declarations bind `x`, `y`.
The support runtime flattens qualified names with `__`, as the translator does.

Helper contracts:

- Quantification and comprehensions enumerate the Cartesian product of finite
  type domains. The default `int` domain is `[-1, 0, 1, 2]`; `inputs.domains`
  replaces it. **This is bounded integer testing, not quantification over all
  mathematical integers.** The reviewer must constrain domains equivalently.
- Filters select bindings before evaluating bodies. `forall` over an empty
  selection is true; `exists` and `exists1` are false. `exists1` counts bindings
  with a true body, not distinct output values.
- `the` requires exactly one filtered binding and evaluates its body there;
  zero or multiple bindings raise `ValueError`.
- Restricted lambdas reject arguments failing their predicate with `ValueError`.
  Unrestricted lambdas behave like Python functions. `apply` is test metadata,
  not an expression variable.
- `let` evaluates all initializers in the outer environment, then calls the body
  with the bindings. Casts use Python constructors; type tests use `isinstance`.
- Set ranges enumerate integers inclusively; descending ranges are empty.
  Ordinary ranges return interval descriptors, including an optional unbounded
  upper endpoint. They do not enumerate elements or normalize reversed bounds.
- Transpose uses rows/columns of a rectangular matrix. Inverse is a test helper
  for 2-by-2 matrices only. Clock outputs are fixed elapsed times.
- Python `/`, `%`, zero-based indexing, truth values, and numeric precision apply.
  Negative modulo, division by zero, and index conventions deserve explicit
  cross-language review. Both `cat` and `^` translate to Python addition.

## Known issues surfaced by the suite

- `from` translates to the reserved Python keyword `from`. Its source output is
  `SyntaxError`; compiling its generated AST directly succeeds and returns `5`.
  Both outcomes are exported. The test records this defect without fixing it.
- `parse_qualified_name` consumes all `::` separators before the type-literal
  branch can see one. `Color::red` therefore becomes `Color__red`, not `Color.red`.
  The TypeLiteral AST contract and branch are tested in isolation with a mocked
  qualified-name parser; this is not end-to-end type-literal support.
- Unbounded ranges and case-insensitive Boolean spellings are accepted by this
  translator; the checked-in RoboChart grammar is narrower. Such cases must be
  reviewed as parser extensions, not assumed legal RoboChart.
- Python-source formatting is pinned by the handwritten catalogue and may need
  review when changing Python versions (for example, empty-set AST unparsing).
