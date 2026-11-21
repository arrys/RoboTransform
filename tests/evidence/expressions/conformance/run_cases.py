"""Run inside an exported expression bundle: python run_cases.py [cases.json]."""
import json
import sys
from pathlib import Path


def main():
    # Explicitly allow this bundle even when Python is run in isolated mode.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from expression_fixtures import run_expression
    from runtime.expressions import _EXPRESSION_FUNCTIONS

    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name('cases.json')
    rows = json.loads(path.read_text(encoding='utf-8'))
    failures, rejected = [], 0
    for row in rows:
        if row['python'] is None:
            rejected += 1
            continue
        actual = run_expression(row['python'], row['inputs'], _EXPRESSION_FUNCTIONS)
        if actual != row['python_output']:
            failures.append({'id': row['id'], 'expected': row['python_output'], 'actual': actual})
    if failures:
        print(json.dumps(failures, indent=2))
        raise SystemExit(1)
    print(f"Matched {len(rows) - rejected} rows; {rejected} compile-rejected rows have no executable Python.")


if __name__ == '__main__':
    main()
