"""Trace the detailed reference sheet into eight transparent SVG components.

Requires Pillow and vtracer 0.6.15. The alpha threshold removes the image
editor's faint exterior glow; only opaque object silhouettes are traced.
"""

from io import BytesIO
from pathlib import Path
import xml.etree.ElementTree as E

from PIL import Image
import vtracer
from refine_documents import write_documents


HERE = Path(__file__).resolve().parent
NAMES = [
    '01-behaviour.svg', '02-architecture.svg', '03-code.svg', '04-package.svg',
    '05-laptop.svg', '06-edge-computer.svg', '07-board.svg', '08-robot.svg',
]


def main() -> None:
    sheet = Image.open(HERE / 'assets/detailed-reference.png').convert('RGBA')
    cell_width, cell_height = sheet.width // 4, sheet.height // 2
    namespace = 'http://www.w3.org/2000/svg'
    E.register_namespace('', namespace)
    for index, name in enumerate(NAMES):
        x, y = (index % 4) * cell_width, (index // 4) * cell_height
        cell = sheet.crop((x, y, x + cell_width, y + cell_height))
        alpha = cell.getchannel('A').point(lambda value: 255 if value >= 230 else 0)
        bounds = alpha.getbbox()
        if bounds is None:
            raise ValueError(f'No object silhouette for {name}')
        cell.putalpha(alpha)
        cell = cell.crop(bounds)
        # Keep a transparent gutter, including around paths touching the edge.
        padded = Image.new('RGBA', (cell.width + 8, cell.height + 8), (0, 0, 0, 0))
        padded.paste(cell, (4, 4))
        buffer = BytesIO()
        padded.save(buffer, format='PNG')
        document_diagram = index < 3
        svg = vtracer.convert_raw_image_to_svg(
            buffer.getvalue(), img_format='png', colormode='color',
            hierarchical='stacked', mode='spline',
            filter_speckle=8 if document_diagram else 2,
            color_precision=6 if document_diagram else 8,
            layer_difference=24 if document_diagram else 6,
            corner_threshold=100 if document_diagram else 60,
            length_threshold=8 if document_diagram else 3,
            max_iterations=10, splice_threshold=90 if document_diagram else 45,
            path_precision=3,
        )
        document = E.fromstring(svg)
        document.set('viewBox', f'0 0 {padded.width} {padded.height}')
        description = E.Element(f'{{{namespace}}}desc')
        description.text = 'Detailed reference artwork traced to vector paths; transparent background, no shadow or inter-part link.'
        document.insert(0, description)
        if any(element.tag.rsplit('}', 1)[-1] in {'image', 'filter'} for element in document.iter()):
            raise ValueError(f'Unexpected raster content or filter in {name}')
        E.indent(document)
        target = HERE / 'assets/vector' / name
        target.write_bytes(E.tostring(document, encoding='utf-8', xml_declaration=True) + b'\n')
        print(f'{name}: {len(list(document.iter()))} vector elements, {target.stat().st_size} bytes')
    # Refine large document outlines and their planar perspective. The smaller
    # device components retain the detailed reference traces.
    write_documents()


if __name__ == '__main__':
    main()
