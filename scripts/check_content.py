#!/usr/bin/env python3
"""Check a question-led selection plan before layout and against a PDF after layout."""
import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

FIELDS = ['编号', '来源', '题干动作', '去向', '必需片段', '取舍理由']
KEEP = {'上表', '双用'}
OTHER = {'考前练', '候补', '不收', '禁放'}


def plan(path):
    with path.open(encoding='utf-8-sig', newline='') as fp:
        rows = csv.DictReader(fp, delimiter='\t')
        if rows.fieldnames != FIELDS:
            raise ValueError('TSV列名应为 ' + ' / '.join(FIELDS))
        found = {}
        for line, r in enumerate(rows, 2):
            if None in r or any(not v or not v.strip() for v in r.values()):
                raise ValueError(f'第{line}行缺字段或有多余制表符')
            key, source, task, route, evidence, why = [r[k].strip() for k in FIELDS]
            if key in found or route not in KEEP | OTHER:
                raise ValueError(f'第{line}行编号重复或去向错误 {key}')
            need = [[frag.strip() for frag in group.split('&&')] for group in evidence.split('//')]
            if route in KEEP or route == '禁放':
                if any(f in ('', '-') for group in need for f in group):
                    raise ValueError(f'{key} 缺少核查片段')
                if route == '禁放' and any(len(group)>1 for group in need):
                    raise ValueError(f'{key} 禁放项用单独的原句，多个原句用 // 隔开')
            elif evidence != '-':
                raise ValueError(f'{key} 未上表项用 - 表示不作文字匹配')
            found[key] = (source, task, route, need, why)
    if not found:
        raise ValueError('选材表没有条目')
    return found


def read_units(args):
    from check_pdf import PdfReader, normalize, read_report
    pages = [normalize(p.extract_text() or '') for p in PdfReader(str(args.pdf)).pages]
    if not pages or any(not p for p in pages):
        raise ValueError('存在空白或图像页，改用逐页人工核对')
    if not args.report:
        return [(f'第{i}面', p) for i, p in enumerate(pages, 1)], pages
    r = read_report(args.report)
    if hashlib.sha256(args.pdf.read_bytes()).hexdigest() != r['pdfSHA256']:
        raise ValueError('PDF和定位报告版本不同')
    units = []
    if r['pages'] != len(pages):
        raise ValueError('报告页数与PDF不一致')
    for i, text in enumerate(pages,1):
        blocks = [b for b in r['blocks'] if b['page'] == i]
        if normalize(''.join(''.join(b['text']) for b in blocks)) != text:
            raise ValueError(f'第{i}面PDF提取次序或内容变化，先核对渲染页')
        for b in blocks:
            units.append((f"第{i}面{b['col']}栏 {b['title']}", normalize(''.join(b['text']))))
    return units, pages


def layout_changes(old, new):
    from check_pdf import read_report
    # Column moves and rewrapping are allowed. Text and indices must not silently change.
    def signature(path):
        blocks = read_report(path)['blocks']
        return {b['id']: (re.sub(r'\s+', '', ''.join(b['text'])),
                          [tag for el in b['structure'] for tag in el[1:]]) for b in blocks}
    a, b = signature(old), signature(new)
    return sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('plan', type=Path)
    ap.add_argument('--pdf', type=Path)
    ap.add_argument('--report', type=Path)
    ap.add_argument('--layout-only-from', type=Path, help='Earlier render report, when only reflow is allowed')
    ap.add_argument('--compare-plan', type=Path, help='Prior selection TSV. Any change requires review.')
    args = ap.parse_args()
    if (args.report and not args.pdf) or (args.layout_only_from and not args.report):
        ap.error('--report needs --pdf, --layout-only-from needs --report')
    items = plan(args.plan)
    result = {'去向':dict(Counter(v[2] for v in items.values())), '需复核':[]}
    issues = result['需复核']
    if args.compare_plan:
        prev = plan(args.compare_plan)
        for k in sorted(items.keys() | prev.keys()):
            if items.get(k) != prev.get(k):
                issues.append([k,'选材变动',prev.get(k),items.get(k)])
    if args.layout_only_from:
        for k in layout_changes(args.layout_only_from, args.report):
            issues.append([k, '仅排版却出现内容、上下标或图注变化'])
    if args.pdf:
        from check_pdf import normalize
        units, pages = read_units(args)
        result['定位级别'] = '知识块' if args.report else '页，需人工确认邻近性'
        result['片段核查'] = {}
        for key, (source, task, route, need, why) in items.items():
            if route == '禁放':
                for group in need:
                    if any(normalize(group[0]) in p for p in pages):
                        issues.append([key, '用户删项重新出现', group[0]])
                continue
            if route not in KEEP:
                continue
            matches = []
            for group in need:
                locations = [loc for loc, txt in units if all(normalize(f) in txt for f in group)]
                matches.append(locations)
                if not locations:
                    missing = [f for f in group if not any(normalize(f) in txt for _,txt in units)]
                    issues.append([key, task, '片段未找到' if missing else '所需片段分散', missing or group])
            result['片段核查'][key] = {'问法':task,'匹配位置':matches}
        result['说明'] = '命中只说明片段存在。直接作答仍需验题，另看数学排版和图。'
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(bool(issues))


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, OSError, KeyError) as err:
        raise SystemExit(str(err))
