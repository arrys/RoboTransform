"""Export changed paper sections and their PDF figures for Overleaf."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile


def changed_sections(archive: Path) -> list[Path]:
    baseline = json.loads((archive / 'baseline-sha256.json').read_text(encoding='utf-8'))
    return sorted(
        path for path in (archive / 'revised').rglob('*.tex')
        if hashlib.sha256(path.read_bytes()).hexdigest()
        != baseline.get(path.relative_to(archive / 'revised').as_posix())
    )


def figure_names(sections: list[Path]) -> set[str]:
    return {
        name for section in sections
        for name in re.findall(r'\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}',
                               section.read_text(encoding='utf-8'))
    }


def export_updates(archive: Path, built: Path, destination: Path) -> None:
    baseline = json.loads((archive / 'baseline-sha256.json').read_text(encoding='utf-8'))
    sections = changed_sections(archive)
    files = {path.relative_to(archive / 'revised'): path for path in sections}
    for name in sorted(figure_names(sections)):
        figure = built / name
        # Only replacement figures belong in the update, not unchanged references.
        if figure.is_file() and hashlib.sha256(figure.read_bytes()).hexdigest() != baseline.get(name):
            files[Path(name)] = figure
    expected_figures = {
        Path(name) for name in figure_names(sections)
        if (archive / 'revised' / Path(name).with_suffix('.svg')).is_file()
    }
    missing = expected_figures - files.keys()
    if missing:
        raise FileNotFoundError(f'Build the replacement figures first: {sorted(missing)}')
    if destination.exists():
        extras = {p.relative_to(destination) for p in destination.rglob('*') if p.is_file()} - files.keys()
        if extras:
            raise ValueError(f'Export directory contains unrelated files: {sorted(extras)}')
    destination.mkdir(parents=True, exist_ok=True)
    for name, source in sorted(files.items()):
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    zipped = destination.with_suffix('.zip')
    with ZipFile(zipped, 'w', compression=ZIP_DEFLATED) as bundle:
        for name in sorted(files):
            bundle.write(destination / name, name.as_posix())
    print(f'Overleaf update: {destination} ({len(files)} files)')
    print(zipped)


def main() -> None:
    archive = Path(__file__).resolve().parent
    root = archive.parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=root / 'output/overleaf-updates')
    args = parser.parse_args()
    work = root / 'tmp/pdfs/paper-overleaf'
    sections = changed_sections(archive)
    for name in sorted(figure_names(sections)):
        svg = archive / 'revised' / Path(name).with_suffix('.svg')
        if svg.is_file():
            target = work / name
            target.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(['inkscape', str(svg), '--export-type=pdf',
                            f'--export-filename={target}'], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    export_updates(archive, work, args.output)


if __name__ == '__main__':
    main()
