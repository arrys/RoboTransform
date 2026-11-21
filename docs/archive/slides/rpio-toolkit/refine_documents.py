"""Refine the document planes and linework after tracing the detailed artwork."""

from pathlib import Path
import subprocess
import xml.etree.ElementTree as E

OUT = Path(__file__).resolve().parent / 'assets/vector'
DEFS = '''<defs>
<linearGradient id="paper" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#FFFFFF"/><stop offset="1" stop-color="#E8F2F9"/></linearGradient>
<linearGradient id="fold" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#A0E3E2"/><stop offset="1" stop-color="#45B5C1"/></linearGradient>
<linearGradient id="blue" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#D2EDF8"/><stop offset="1" stop-color="#87BFDE"/></linearGradient>
<linearGradient id="teal" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#9AE0DE"/><stop offset="1" stop-color="#45B0BD"/></linearGradient>
<linearGradient id="gold" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#FFF7D2"/><stop offset="1" stop-color="#FFD363"/></linearGradient>
<linearGradient id="root" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#80B7D6"/><stop offset="1" stop-color="#417EA6"/></linearGradient>
<linearGradient id="group" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#DCF5F4"/><stop offset="1" stop-color="#B5E2E5"/></linearGradient>
<linearGradient id="lower" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#F5F8EB"/><stop offset="1" stop-color="#E4EEDB"/></linearGradient>
<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto" markerUnits="userSpaceOnUse"><path d="M0 0 10 5 0 10 2 5Z" fill="#143E5B"/></marker>
</defs>'''


def paper(width=280, height=358):
    fold=36
    return f'''<path d="M12 1H{width-fold}L{width} {fold}V{height-12}Q{width} {height} {width-12} {height}H12Q0 {height} 0 {height-12}V13Q0 1 12 1Z" fill="url(#paper)" stroke="#285E85" stroke-width="3"/>
<path d="M12 3Q3 3 3 14V{height-14}Q3 {height-4} 13 {height-3}" fill="none" stroke="#70A6C8" stroke-width="3"/>
<path d="M{width-fold} 1V{fold-3}Q{width-fold} {fold+3} {width-fold+6} {fold+1}L{width} {fold}Z" fill="url(#fold)" stroke="#3BA7B4" stroke-width="2"/>'''


def save(name, width, height, content):
    svg=f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<desc>Original-style isometric document with refined vector contours; transparent background and no shadow.</desc>
{DEFS}
{content}
</svg>\n'''
    target=OUT/name
    target.write_text(svg, encoding='utf-8', newline='\n')
    x,y,w,h=map(float,subprocess.check_output([
        'inkscape','--query-x','--query-y','--query-width','--query-height',str(target)
    ],text=True).split())
    E.register_namespace('','http://www.w3.org/2000/svg')
    document=E.fromstring(svg)
    document.set('viewBox',f'{x-2:g} {y-2:g} {w+4:g} {h+4:g}')
    document.set('width',f'{w+4:g}')
    document.set('height',f'{h+4:g}')
    E.indent(document)
    target.write_bytes(E.tostring(document,encoding='utf-8',xml_declaration=True)+b'\n')


def write_documents():
    machine=['<g transform="translate(18 105) matrix(1 -0.27 0 1 0 0)" stroke-linecap="round" stroke-linejoin="round">',paper()]
    for d in ['M120 79Q60 84 60 147','M170 77Q238 63 235 127',
              'M145 103V140','M84 176 114 172','M172 167 204 160',
              'M145 252V201','M235 183Q228 254 174 278','M119 280Q60 265 60 207']:
        machine.append(f'<path d="{d}" fill="none" stroke="#143E5B" stroke-width="3" marker-end="url(#arrow)"/>')
    for x,y,r,fill,stroke in [(145,77,25,'gold','#E3A100'),(60,177,24,'blue','#285E85'),
                             (145,171,27,'teal','#1D6679'),(235,157,24,'blue','#285E85'),
                             (145,280,25,'gold','#E3A100')]:
        machine.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="url(#{fill})" stroke="{stroke}" stroke-width="3"/>')
        machine.append(f'<path d="M{x-r+5} {y-2}Q{x-r+5} {y-r+4} {x+2} {y-r+4}" fill="none" stroke="#FFFFFF" stroke-opacity="0.6" stroke-width="2"/>')
    machine.append('</g>')
    save('01-behaviour.svg',320,470,'\n'.join(machine))

    architecture=['<g transform="translate(18 105) matrix(1 -0.27 0 1 0 0)" stroke-linecap="round" stroke-linejoin="round">',paper()]
    architecture += ['''<path d="M82 76H51Q29 76 29 98V310Q29 330 51 330H234Q256 330 256 310V86Q256 66 237 66H209" fill="none" stroke="#4C8AB4" stroke-width="3"/>
<rect x="43" y="115" width="194" height="113" rx="15" fill="url(#group)" stroke="#35A2B0" stroke-width="3"/>
<rect x="43" y="245" width="194" height="78" rx="15" fill="url(#lower)" stroke="#7FAFA7" stroke-width="2"/>
<path d="M147 92V146M79 146H214M79 146V165M147 146V165M214 146V165M147 196V261M92 261H208M92 261V277M208 261V277" fill="none" stroke="#143E5B" stroke-width="2.5"/>
<rect x="95" y="58" width="105" height="34" rx="7" fill="url(#root)" stroke="#285E85" stroke-width="3"/>''']
    for x in [56,124,191]:
        architecture.append(f'<rect x="{x}" y="165" width="46" height="31" rx="5" fill="url(#blue)" stroke="#285E85" stroke-width="2.5"/>')
    for x in [64,180]:
        architecture.append(f'<rect x="{x}" y="277" width="57" height="29" rx="5" fill="url(#gold)" stroke="#285E85" stroke-width="2.5"/>')
    architecture.append('</g>')
    save('02-architecture.svg',320,470,'\n'.join(architecture))

    code=[]
    for x,y,w,h,rows in [(18,104,210,300,10),(137,165,190,247,8)]:
        code.append(f'<g transform="translate({x} {y}) matrix(1 -0.27 0 1 0 0)" stroke-linecap="round" stroke-linejoin="round">')
        code.append(paper(w,h))
        for row in range(rows):
            line_y=48+row*23
            if line_y>h-21: break
            dark=[52,27,43,22,58,36,47,24,48,30][row]
            teal=[30,49,24,43,26,52,23,42,26,40][row]
            code.append(f'<path d="M28 {line_y}h{dark}" fill="none" stroke="#1B5577" stroke-width="5.8"/>')
            code.append(f'<path d="M{39+dark} {line_y}h{teal}" fill="none" stroke="#35AAB4" stroke-width="5.8"/>')
            if row%3==0:
                code.append(f'<path d="M{50+dark+teal} {line_y}h20" fill="none" stroke="#EAAF16" stroke-width="5.8"/>')
            code.append(f'<path d="M15 {line_y-2}v4" fill="none" stroke="#7CB1CE" stroke-width="2.4"/>')
        code.append('</g>')
    save('03-code.svg',350,450,'\n'.join(code))


if __name__ == '__main__':
    write_documents()
