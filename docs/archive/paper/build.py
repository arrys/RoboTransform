"""Build the original, revised, and marked journal manuscripts with TeX Live."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from overleaf import export_updates


def run(*command: str, cwd: Path, log: Path) -> None:
    with log.open('w', encoding='utf-8') as stream:
        result = subprocess.run(command, cwd=cwd, stdout=stream, stderr=subprocess.STDOUT)
    if result.returncode:
        raise SystemExit(f'Command failed; see {log}')


def main() -> None:
    archive = Path(__file__).resolve().parent
    root = archive.parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=root / 'docs/ignore/paper/src')
    parser.add_argument('--work', type=Path, default=root / 'tmp/pdfs/paper-revision')
    parser.add_argument('--output', type=Path, default=root / 'output/pdf')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    original = args.work / 'original'
    revised = args.work / 'revised'
    manifest = json.loads((archive / 'baseline-sha256.json').read_text(encoding='utf-8'))
    for name, checksum in manifest.items():
        baseline = archive / 'baseline' / name
        source = baseline if baseline.exists() else args.source / name
        if hashlib.sha256(source.read_bytes()).hexdigest() != checksum:
            raise SystemExit(f'Original source changed: {name}')
        target = original / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    shutil.copytree(original, revised, dirs_exist_ok=True)
    shutil.copytree(archive / 'revised', revised, dirs_exist_ok=True)
    for svg in sorted((revised / 'figures').glob('*-aadl.svg')) + [revised / 'figures/transformation-rules.svg']:
        subprocess.run(['inkscape', str(svg), '--export-type=pdf',
                        f'--export-filename={svg.with_suffix(".pdf")}'], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    latex = ('latexmk', '-pdf', '-interaction=nonstopmode', '-halt-on-error')
    run(*latex, 'paper.tex', cwd=original, log=args.work / 'original-build.log')
    run(*latex, 'paper.tex', cwd=revised, log=args.work / 'revised-build.log')
    with (revised / 'changes.tex').open('w', encoding='utf-8') as diff:
        subprocess.run(['latexdiff', '--flatten', '--graphics-markup=both',
                        '--type=UNDERLINE', str(original / 'paper.tex'), str(revised / 'paper.tex')],
                       cwd=revised, stdout=diff, check=True)
    # Old and new graphics share a float in the comparison. Allow a float page
    # so a tall replacement does not hold all subsequent figures until the end.
    comparison = revised / 'changes.tex'
    marked = comparison.read_text(encoding='utf-8')
    marked = marked.replace(r'\begin{figure*}[t]', r'\begin{figure*}[tp]')
    marked = marked.replace(r'\begin{figure}[t]', r'\begin{figure}[tp]')
    comparison.write_text(marked, encoding='utf-8')
    run(*latex, 'changes.tex', cwd=revised, log=args.work / 'changes-build.log')
    for build, name, output in [(original, 'paper', 'paper-original.pdf'),
                                (revised, 'paper', 'paper-revised.pdf'),
                                (revised, 'changes', 'paper-changes.pdf')]:
        shutil.copyfile(build / f'{name}.pdf', args.output / output)
        print(args.output / output)
    export_updates(archive, revised, args.output.parent / 'overleaf-updates')


if __name__ == '__main__':
    main()
