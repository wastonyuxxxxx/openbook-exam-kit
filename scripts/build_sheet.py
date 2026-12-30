#!/usr/bin/env python3
"""One command for the four-column default. Only a verified result is promoted."""
import argparse
import hashlib
from tempfile import TemporaryDirectory
import shutil
import html
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import mkdtemp

TOOLS=Path(__file__).resolve().parent


def rich(s):
    text=html.escape(s)
    text=re.sub(r'\*\*([^*]+)\*\*',r'<b>\1</b>',text)
    text=re.sub(r'</b> *(?=[一-鿿A-Za-z0-9Δα-ω])','</b> ',text)
    for sig,tag in [('_','sub'),('^','sup')]:
        text=re.sub(re.escape(sig)+r'\{([^{}]+)\}',r'<'+tag+r'>\1</'+tag+'>',text)
    text=re.sub(r'\[\[(.*?)\]\]',r'<span class="keep">\1</span>',text)
    if any(x in text for x in ('**','[[',']]','_{','^{')):
        raise ValueError('未配对标记 '+s[:30])
    return text


def compile_text(text, sides):
    cols=re.split(r'(?m)^---[ \t]*$',text.strip())
    auto=len(cols)==1
    if auto:
        cols+=['']*(4*sides-1)
    if len(cols)!=4*sides:
        raise ValueError(f'目标{sides}面需要{4*sides}栏，用单独一行 --- 隔开，收到{len(cols)}栏')
    result=['<!doctype html><html lang="zh-CN"><meta charset="UTF-8"><body>']
    if auto:
        result[0]=result[0].replace('<body>', '<body data-flow="auto">')
    for j,col in enumerate(cols):
        if j%4==0:
            result.append('<article class="sheet">')
        if not (auto and j) and not col.strip().startswith('## '):
            raise ValueError(f'第{j+1}栏须从 ## 标题开始')
        result.append('<section class="col">')
        body=[]
        def flush():
            if body:
                result.append('<p>'+rich('。'.join(body))+'</p>')
                body.clear()
        for raw in col.splitlines():
            s=raw.strip().rstrip('。')
            if not s:
                continue
            if s.startswith('## '):
                flush()
                title=s[3:].strip()
                result.append('<h2 data-id="'+html.escape(title)+'">'+html.escape(title)+'</h2>')
            elif s.startswith('? '):
                flush()
                result.append('<p data-reserve="yes">'+rich(s[2:])+'</p>')
            elif s.startswith(('! ','> ')):
                flush()
                cls=' class="formula"' if s.startswith('! ') else ''
                result.append('<p'+cls+'>'+rich(s[2:])+'</p>')
            else:
                body.append(s)
        flush()
        result.append('</section>')
        if j%4==3:
            result.append('</article>')
    return ''.join(result)+'</body></html>'


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source', type=Path)
    ap.add_argument('workdir', type=Path, help='Non-delivery working directory')
    ap.add_argument('--publish',type=Path,help='Recheck an inspected checked.pdf in this run, then publish to a new path')
    ap.add_argument('--pages',type=int,default=2)
    ap.add_argument('--plan',type=Path,help='Content checklist TSV, required except with --trial')
    ap.add_argument('--trial',action='store_true',help='Layout-only run. No checked PDF without a plan.')
    args=ap.parse_args()
    if not args.plan and not args.trial:
        ap.error('新制请传 --plan selection.tsv，纯试排加 --trial')
    if args.plan:
        from check_content import plan,KEEP
        if not any(row[2] in KEEP for row in plan(args.plan).values()):
            raise ValueError('选材表没有任何上表或双用项，无法核实交付内容')
    if args.pages<1:
        ap.error('页数必须大于零')
    if args.publish:
        if args.trial or args.publish.suffix.lower()!='.pdf':
            ap.error('正式交付需要 --plan 和目标 PDF 路径，不能使用 --trial')
        from publish import publish
        publish(args.source,args.plan,args.publish,args.pages)
        return
    args.workdir.mkdir(exist_ok=True,parents=True)
    run=Path(mkdtemp(dir=args.workdir.resolve(),prefix='proof-'))
    print('工作目录',run,flush=True)
    if args.source.suffix.lower() in ('.html','.htm'):
        src=args.source.resolve()
    else:
        src=run/'sheet.html'
        raw=args.source.read_text(encoding='utf-8-sig')
        # Optional standalone source markers are retained only in the work files.
        concise=re.sub(r'(?mi)^[ \t]*@src[ \t]+[^\n]+(?:\n|$)','',raw)
        if re.search(r'@src\b|<!--\s*src:',concise,re.I):
            raise ValueError('来源标记混入正文，请将每个 @src 来源移到独立行再排')
        expanded=re.sub(r'(?m)^@src (.+)$',r'*来源 \1*',raw)
        (run/'expanded.md').write_text(expanded,encoding='utf-8')
        (run/'concise.md').write_text(concise,encoding='utf-8')
        src.write_text(compile_text(concise,args.pages),encoding='utf-8')
    layout=run/'layout.json'
    with TemporaryDirectory(dir=run) as tmp:
        build(args,run,src,layout,Path(tmp)/'internal.pdf')


def build(args,run,src,layout,pdf):
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1')
    bundled=Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules'
    if bundled.is_dir():
        env['NODE_PATH']=os.pathsep.join(filter(None,[env.get('NODE_PATH'),str(bundled)]))
    node=shutil.which('node') or str(bundled.parent/'bin/node')
    with layout.open('w') as out:
        status=subprocess.run([node,TOOLS/'render.cjs',src,pdf],stdout=out,env=env)
    if layout.stat().st_size:
        data=json.loads(layout.read_text())
        flow=data.get('flow')
        if flow:
            print(f"共{flow['total']}行，可排{flow['capacity']}行×{len(data['columns'])}栏。按主题实测高度自动分栏")
        for idx,c in enumerate(data['columns']):
            if flow:
                a,b=flow['cuts'][idx:idx+2]
                print(' '.join(str(x['rows'])+'行'+x['title'] for x in flow['rows'][a:b]))
            print(f"P{c['page']} C{c['col']} 剩余{c['spareLines']:.1f}行，短尾{c['shortTails']}处")
        if any(c['spareLines'] < 0 for c in data['columns']):
            print('总量过多先压缩低优先内容。总量未超请把最长主题按独立问法拆成多个 ## 块，保持公式和条件同块')
        spares=[round(c['spareLines']) for c in data['columns']]
        if data.get('reserve'):
            print('已回填',sum(x['included'] for x in data['reserve']),'条，实际取舍见 layout.json 的 reserve')
        if data.get('errors'):
            missing=sum(spares)
            print('全稿净余',missing,'行。', '回原材料补足未覆盖的小问与条件，优先处理空栏。' if missing>3*len(spares) else '检查整块过大或相邻主题长短失衡。')
            if flow:
                print('最长主题',sorted(flow['rows'],key=lambda x:-x['rows'])[:3])
            raise ValueError('请按 layout.json 中的 errors 返工。'+str(data['errors'][:3]))
    status.check_returncode()
    subprocess.run([sys.executable,TOOLS/'check_pdf.py',pdf,'--report',layout,'--pages',str(args.pages),
                    '--dense','--preview',run/'preview','--margin-mm','3.5'],check=True,env=env)
    if args.plan:
        with (run/'evidence.json').open('w') as fp:
            review=subprocess.run([sys.executable,TOOLS/'check_content.py',args.plan,'--pdf',pdf,'--report',layout],
                           check=False,env=env,stdout=fp)
        result=json.loads((run/'evidence.json').read_text() or '{}')
        if review.returncode or result.get('需复核')!=[]:
            raise ValueError('内容核对失败，请看 evidence.json '+str(result.get('需复核',[])[:4]))
    if args.trial:
        print('仅试排，保留图片和报告',run/'preview')
        return
    fingerprint=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    proof={'pdf':fingerprint(pdf),'source':fingerprint(args.source),'plan':fingerprint(args.plan),
           'layout':fingerprint(layout),'evidence':fingerprint(run/'evidence.json'),'pages':args.pages}
    (run/'proof.json').write_text(json.dumps(proof))
    (run/'inputs.json').write_text(json.dumps(dict(source=str(args.source.resolve()))))
    pdf.rename(run/'checked.pdf')
    print('机械检查通过，交付前仍需看图和试题。',run/'checked.pdf')


if __name__=='__main__':
    try:
        main()
    except (subprocess.CalledProcessError,ValueError,OSError) as e:
        raise SystemExit(f'尚未通过，检查本次工作目录与错误后重排。{e}')
