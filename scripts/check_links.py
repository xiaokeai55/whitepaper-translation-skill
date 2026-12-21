"""Compare Word hyperlinks and hyperlink fields using approved English destinations."""
import json
import re
import sys
from itertools import zip_longest
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
RID = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
MAP = Path(__file__).resolve().parents[1] / 'references' / 'english-links.json'


def links(path):
    result = {}
    with ZipFile(path) as z:
        for part in z.namelist():
            if not re.fullmatch(r'word/(document|header\d+|footer\d+|footnotes|endnotes)\.xml', part):
                continue
            rel = 'word/_rels/' + part.split('/')[-1] + '.rels'
            targets = {e.get('Id'): e.get('Target') for e in ET.fromstring(z.read(rel))} if rel in z.namelist() else {}
            items = result.setdefault(part, [])
            stack = []

            def field(code):
                if not re.match(r'^\s*HYPERLINK\b', code, re.I):
                    return
                values = re.findall(r'"([^"]*)"|(\S+)', code.strip())
                args = [a or b for a, b in values[1:]]
                url = args.pop(0) if args and not args[0].startswith('\\') else ''
                items.append(('field', url, tuple(args)))

            for node in ET.fromstring(z.read(part)).iter():
                if node.tag == W+'hyperlink':
                    rid = node.get(RID)
                    url = targets.get(rid, 'MISSING:'+rid) if rid else ''
                    items.append(('native', url, node.get(W+'anchor',''), node.get(W+'docLocation','')))
                elif node.tag == W+'fldSimple':
                    field(node.get(W+'instr',''))
                elif node.tag == W+'fldChar':
                    kind = node.get(W+'fldCharType')
                    if kind == 'begin':
                        stack.append([])
                    elif kind in ('separate','end') and stack:
                        field(''.join(stack[-1]))
                        stack[-1].clear()
                        if kind == 'end':
                            stack.pop()
                elif node.tag == W+'instrText' and stack:
                    stack[-1].append(node.text or '')
    return result


if __name__ == '__main__':
    left, right = map(links, sys.argv[1:3])
    mapping = json.loads(MAP.read_text(encoding='utf-8')) if '--exact' not in sys.argv else {}
    count = 0
    for part in sorted(left.keys() | right.keys()):
        a, b = left.get(part, []), right.get(part, [])
        if a or b:
            print(part, len(a), len(b))
        for i, (x, y) in enumerate(zip_longest(a, b), 1):
            expected = (x[0], mapping.get(x[1], x[1]), *x[2:]) if x else None
            if expected != y or (y and (y[1].startswith('MISSING:') or
                    (mapping and 'tencentcloud.com/' in y[1] and re.search(r'/zh(?:-cn)?/|[?&]lang=zh\b', y[1], re.I)))):
                count += 1
                print(part, i, expected, y)
    print('Differences or unresolved references:', count)
    sys.exit(int(bool(count)))
