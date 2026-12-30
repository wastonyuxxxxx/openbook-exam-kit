"""Audit the actual A4 landscape print, independently of the source renderer."""
import re
import sys
from pathlib import Path
from statistics import mean

import pypdfium2 as pdfium
from pypdf import PdfReader


def color_share(im, rgb):
    # Tolerate small renderer / colour-management differences in page colours.
    mask = None
    from PIL import ImageChops
    for channel, ref in zip(im.split(),rgb):
        part = channel.point([255 if abs(n-ref)<=6 else 0 for n in range(256)])
        mask = part if mask is None else ImageChops.darker(mask, part)
    return mask.histogram()[255] / (im.width * im.height)


def audit(path, report=None):
    import PIL.Image as Image
    pdf = PdfReader(str(path))
    doc = pdfium.PdfDocument(str(path))
    problems, stats = [], []
    if not len(doc):
        problems.append('没有页面')
    for i, page in enumerate(doc, 1):
        if page.get_width() <= page.get_height():
            problems.append(f'P{i} 默认版需要横向')
        paper = page.render(scale=2).to_pil().convert('RGB')
        w,h = paper.size
        text = re.sub(r'\s+', '', pdf.pages[i-1].extract_text() or '')
        for phrase in ('考前必须练','考前必练','考前练习计划','考前复习计划','考前先练','考前冲刺建议','复习时间安排','临考建议','考场时间分配'):
            if phrase in text:
                problems.append(f'P{i} 含学习安排「{phrase}」，请改成能直接答题的内容')
        cols = [c for c in (report or {}).get('columns', []) if c['page']==i]
        if report and len(cols)!=4:
            problems.append(f'P{i} 预期四栏，收到{len(cols)}栏')
        if len(cols)!=4:
            cols = [{'widthMm':69.1} for _ in range(4)]
        x=5.3
        levels=[]
        for j,c in enumerate(cols,1):
            width=c['widthMm']
            left,right=round((x+width*.07)*w/297),round((x+width*.93)*w/297)
            x+=width+3.2
            column=paper.crop((left,round(4*h/210),right,round(206*h/210)))
            # Ink in an actual line, not just the bounding box or last line.
            ink=column.convert('L').point([255 if n<165 else 0 for n in range(256)])
            profile=list(ink.resize((1,53),Image.Resampling.BOX).tobytes())
            used=sum(n>=4 for n in profile)/len(profile)
            levels.append(used)
            if used<.88:
                problems.append(f'P{i} 第{j}栏明显空缺，实际有内容的行带仅{used:.0%}')
            if c.get('spareLines',0)>5:
                problems.append(f'P{i} 第{j}栏余{c["spareLines"]:.1f}行，回填有来源的遗漏或重排')
            if color_share(column,(25,57,83))<.006:
                problems.append(f'P{i} 第{j}栏缺深蓝标题条')
            if color_share(column,(0,95,189))<.0007:
                problems.append(f'P{i} 第{j}栏缺可辨的蓝色检索词')
        if mean(levels)<.94 or max(levels)-min(levels)>.10:
            problems.append(f'P{i} 栏间未平衡或本面空置过多')
        shades={k:round(color_share(paper,clr)*100,3) for k,clr in
                [('标题',(25,57,83)),('锚词',(0,95,189)),('重点',(191,217,242))]}
        if shades['锚词']<.40:
            problems.append(f'P{i} 检索词太少，检查每个知识块能否从题目原词定位')
        if shades['重点']<.3:
            problems.append(f'P{i} 缺浅蓝公式或核心判断底纹')
        if len(text)<3000:
            problems.append(f'P{i} 仅{len(text)}个非空白字符，检查是否过度摘要或文字转成图片')
        stats.append(dict(page=i,chars=len(text),used=[round(z*100) for z in levels],colors=shades))
        page.close()
    doc.close()
    if report:
        if not (8.3 <= report['fontPt'] <= 9.0 and 10.4 <= report['leadingPt'] <= 11.6):
            problems.append('字号或行距偏离常用实印规格，请检查是否用大字或拉行距补空')
    return stats,problems


if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('python dense_audit.py input.pdf')
    stats,errors=audit(Path(sys.argv[1]))
    for s in stats:
        print(s)
    for err in errors:
        print(err)
    sys.exit(int(bool(errors)))
