"""Replay a trusted exported bundle: python -I run_cases.py [cases.json]."""
import argparse
import json
import sys
from pathlib import Path


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from action_fixtures import run_action, run_plain_action

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cases', nargs='?', type=Path, default=Path(__file__).with_name('cases.json'))
    parser.add_argument('--plain-only', action='store_true', help='Replay without loading the runtime package.')
    args = parser.parse_args()
    if not args.plain_only:
        from runtime import components
    records = json.loads(args.cases.read_text(encoding='utf-8'))
    failures = []
    for row in records:
        results = {'plain': run_plain_action(row['python_plain'], row['inputs'])}
        if not args.plain_only:
            results['runtime'] = run_action(row['python'], row['inputs'], components)
        for variant, actual in results.items():
            if actual != row['python_output']:
                failures.append({'id': row['id'], 'variant': variant,
                                 'expected': row['python_output'], 'actual': actual})
        if results['plain'] != row['python_plain_output']:
            failures.append({'id': row['id'], 'variant': 'plain baseline',
                             'expected': row['python_plain_output'], 'actual': results['plain']})
    if failures:
        print(json.dumps(failures, indent=2))
        raise SystemExit(1)
    print(f'Matched {len(records)} action cases.')


if __name__ == '__main__':
    main()
