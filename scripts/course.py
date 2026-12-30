#!/usr/bin/env python3
"""Combine one or more annotated course files. Count distinct exams, not mentions."""
import argparse
import csv
from collections import defaultdict, Counter
from pathlib import Path
from tempfile import mkdtemp

HEADER='类别 来源编号 位置 主题 题号 关键步骤或条件'.split()
KINDS='讲义 复习 作业 真题 模拟 规则 补充 留出'.split()


def collect(files):
    topics=defaultdict(list)
    inventory=Counter()
    seen=set()
    for path in files:
        with path.open(encoding='utf-8-sig',newline='') as fp:
            table=csv.DictReader(fp,delimiter='\t')
            if table.fieldnames!=HEADER:
                raise ValueError('列名须为 '+ ' / '.join(HEADER))
            for i,row in enumerate(table,2):
                if None in row or any(not x or not x.strip() for x in row.values()):
                    raise ValueError(f'{path}:{i} 缺字段或多余制表符')
                data=tuple(row[k].strip() for k in HEADER)
                role,src,loc,key,q,body=data
                if role not in KINDS or (role in ['作业','真题','模拟'] and q=='-'):
                    raise ValueError(f'{path}:{i} 检查类别或题号')
                if data in seen:
                    continue
                seen.add(data)
                inventory[(role,src)]+=1
                if role!='留出':
                    topics[key].append(data)
    if not topics:
        raise ValueError('无可用的课程记录')
    return topics,inventory


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('notes',type=Path,nargs='+')
    a=p.parse_args()
    topics,inventory=collect(a.notes)
    a.work.mkdir(parents=True,exist_ok=True)
    out=Path(mkdtemp(dir=a.work.resolve(),prefix='topics-'))
    with (out/'master.md').open('w',encoding='utf-8') as md,(out/'frequency.tsv').open('w',encoding='utf-8',newline='') as fp:
        w=csv.writer(fp,delimiter='\t')
        w.writerow(['主题','独立真题卷','真题小问','作业题','模拟题','真题定位'])
        for key,items in topics.items():
            print('##',key,file=md)
            def qs(kind):
                return {(src,q) for k,src,loc,t,q,b in items if k==kind}
            exams=qs('真题')
            w.writerow([key,len({s for s,q in exams}),len(exams),len(qs('作业')),len(qs('模拟')),
                        '、'.join(' '.join(x) for x in sorted(exams)) or '-'])
            for kind,src,loc,t,q,b in items:
                print('-',kind,src,loc,'' if q=='-' else q,b,file=md)
            print(file=md)
    print(out)
    for (kind,src),count in inventory.items():
        print(kind,src,count,'条')
    if not any(k=='真题' for k,s in inventory):
        print('无可统计真题，按课件与现有练习选材，勿将零次当作不考')


if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError) as exc:
        raise SystemExit(str(exc))
