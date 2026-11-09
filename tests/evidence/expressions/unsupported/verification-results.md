# Testsuite verification

This report is generated from [verification-results.csv](verification-results.csv). The source cases are [expressions](source-data/cases.csv) and [statements](source-data/statement_cases.csv).

## Summary

| Measure | Count |
| --- | ---: |
| Expression source cases | 7 |
| Statement source cases | 0 |
| Report rows | 7 |
| Distinct reported IDs | 7 |

Source coverage: **complete**. Each case gets the best context the generator can supply, including the shared fixtures. An unsupported case still has an entry here, with the evidence for its attribution.

## Outcomes

| Status | Meaning | Cases |
| --- | --- | ---: |
| `pass` | FDR's result matched the case's expected status, including deliberate mismatch tests. | 6 |
| `translator_defect` | FDR refuted the recorded Python observation of a supported case: evidence of a translator defect. | 1 |
| `unsupported_case` | The case expression is not valid RoboChart, even with the best context: a likely error in the case specification. | 0 |
| `unsupported_robotool` | The case is valid RoboChart, but a RoboTool defect or limitation prevents a verdict. | 0 |
| `failure` | The harness could not reach a verdict; not attributed to the case, RoboTool or the translator. | 0 |

## Categories of cases that did not pass

| Status | Category | Cases |
| --- | --- | ---: |
| `translator_defect` | `fdr_mismatch` | 1 |

## Cases that did not pass

### `translator_defect`: `fdr_mismatch` (1)

| Case | Reason | Log |
| --- | --- | --- |
| [audit/transpose_renamed](cases/expressions/audit/transpose_renamed.rct) | FDR reported mismatch, expected pass; same verdict with core_int {-5..7} | [log](verification-logs/0006_expression_audit_transpose_renamed.log) |

## Passing cases

| Case | Expected FDR result | Model |
| --- | --- | --- |
| audit/attribute_dots | `pass` | [model](cases/expressions/audit/attribute_dots.rct) |
| audit/boolean_lowercase | `pass` | [model](cases/expressions/audit/boolean_lowercase.rct) |
| audit/matrix_index_renamed | `pass` | [model](cases/expressions/audit/matrix_index_renamed.rct) |
| audit/postfix_parenthesized | `pass` | [model](cases/expressions/audit/postfix_parenthesized.rct) |
| audit/since_entry_renamed | `pass` | [model](cases/expressions/audit/since_entry_renamed.rct) |
| audit/type_primitive | `pass` | [model](cases/expressions/audit/type_primitive.rct) |
