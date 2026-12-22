"""Flag response alignment, numeric and time discrepancies in two Word files."""
import re
import sys
import unicodedata
from collections import Counter
from itertools import zip_longest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
HOURS = re.compile(
    r'(?<!\d)(?:7\s*[*×x/]\s*24|24\s*[*×x/]\s*7)(?!\d)(?:\s*小时)?'
    r'|24\s*(?:hours? a day|horas por dia),?\s*(?:7|seven|sete)\s*(?:days a week|dias por semana)', re.I)
UNITS = {
    '工作日': r'business days?|working days?|dias? úteis|dia útil',
    '自然日': r'calendar days?|dias? corridos?',
    '天|日': r'days?(?!\s+(?:of|after)\s+business)|dias?(?!\s+(?:úteis|útil|corridos?))',
    '小时': r'hours?|horas?|h',
    '分钟': r'minutes?|minutos?|min',
    '个月': r'months?|meses|mês',
    '年': r'years?|anos?',
    '%': r'%|percent|por cento',
}


def facts(text, source):
    text = unicodedata.normalize('NFKC', text).lower()
    text, n = HOURS.subn(' ', text)
    values = Counter(re.findall(r'\d+', text))
    if n:
        values['24/7'] = n
    for unit, pattern in UNITS.items():
        suffix = r'(?:个)?(?:' + unit + ')' if source else r'(?:' + pattern + r')(?!\w)'
        for number in re.findall(r'(?<!\d)(\d+)\s*' + suffix, text):
            values[number + ':' + unit] += 1
    return values


def tables(path):
    with ZipFile(path) as doc:
        root = ET.fromstring(doc.read('word/document.xml'))
    return [[[[t for p in cell.findall(W+'p')
               if (t := ''.join(n.text or '' for n in p.iter(W+'t')).strip())]
              for cell in row.findall(W+'tc')] for row in table.findall(W+'tr')]
            for table in root.iter(W+'tbl')]


def main(source, target):
    count = issues = 0
    left, right = tables(source), tables(target)
    if len(left) != len(right):
        sys.exit('Table count differs. Check alignment manually.')
    for i, (a, b) in enumerate(zip(left, right), 1):
        if not a:
            continue
        for col, header in enumerate(a[0]):
            if not re.search(r'应答|腾讯云回复', re.sub(r'\s+', '', ''.join(header))):
                continue
            print(f'Table {i}, column {col+1}')
            for j, (u, v) in enumerate(zip_longest(a[1:], b[1:], fillvalue=[]), 2):
                if min(len(u), len(v)) <= col:
                    print(i, j, 'check merged or missing cell')
                    issues += 1
                    continue
                for k, (s, t) in enumerate(zip_longest(u[col], v[col], fillvalue=''), 1):
                    count += 1
                    x, y = facts(s, True), facts(t, False)
                    if not s or not t or x != y:
                        print(i, j, k, 'source only', dict(x-y), 'target only', dict(y-x), s, t)
                        issues += 1
    print(f'{count} paragraph pairs, {issues} to review. Check coverage and semantics manually.')
    return int(bool(issues or not count))


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:]))
