#!/usr/bin/env python3
"""Check actual A4 pages against the authoring report. Keep report files in the work directory."""
import argparse
import difflib
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

from pypdf import PdfReader


def normalize(text):
    # PDF CMaps may emit CJK radicals. Normalize only for search, never rewrite the PDF.
    text = unicodedata.normalize("NFKC", text)
    text = text.translate(str.maketrans("⺠⻅⻉⻓⻛⻋⻔⻆⻰⻢⻬⻥⻩⻦⻨⻜⻐⻝⻚⻄", "民见贝长风车门角龙马齐鱼黄鸟麦飞钅食页西"))
    return re.sub(r"\s+", "", text)


def read_report(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("errors") or not data.get("pdfSHA256") or not data.get("blocks"):
        raise SystemExit(f"布局报告无效或包含错误 {path}")
    return data


def compare(before, after):
    old, new = ({k["id"]: k for k in data["blocks"]} for data in (before, after))
    for key in ("fontPt", "leadingPt", "orientation", "pages"):
        if before[key] != after[key]:
            print(key, before[key], "→", after[key])
    for key in sorted(old.keys() - new.keys()):
        print("移除块", key)
    for key in sorted(new.keys() - old.keys()):
        print("新增块", key)
    for key in sorted(old.keys() & new.keys()):
        a, b = old[key], new[key]
        if (a["page"], a["col"]) != (b["page"], b["col"]):
            print("移动", key, f"{a['page']}面{a['col']}栏 → {b['page']}面{b['col']}栏")
        if a["text"] != b["text"]:
            print("文字或分段变动", key)
            for line in difflib.unified_diff(a["text"], b["text"], n=0, lineterm=""):
                if line[:1] in ("-", "+") and line not in ("--- ", "+++ "):
                    print(line)
        if a["structure"] != b["structure"]:
            print("复查结构、上下标或图注", key)
    if before["images"] != after["images"]:
        print("复查图位与尺寸", after["images"])


def preview(path, out, margin, errors):
    import pypdfium2 as pdfium
    from PIL import Image
    out.mkdir(parents=True, exist_ok=True)
    doc = pdfium.PdfDocument(str(path))
    for i, page in enumerate(doc, 1):
        im = page.render(scale=3, fill_color=(0, 0, 0, 0)).to_pil().convert("RGBA")
        bbox = im.getchannel("A").getbbox()
        if not bbox:
            errors.append(f"第{i}面空白")
            continue
        l, t, r, b = bbox
        edges = [round(d * 25.4 / 216, 2) for d in (l, t, im.width-r, im.height-b)]
        print(f"第{i}面可见内容到纸边mm (左上右下)", edges)
        if min(edges) < margin:
            errors.append(f"第{i}面未满足{margin}mm安全边距或整页存在底色，请查预览")
        paper = Image.new("RGB", im.size, "white")
        paper.paste(im, mask=im.getchannel("A"))
        paper.save(out / f"page-{i}.png")
        paper.convert("L").save(out / f"gray-{i}.png")
        page.close()
    doc.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pdf", type=Path)
    ap.add_argument("--pages", type=int, required=True, help="Expected number of printed sides")
    ap.add_argument("--orientation", choices=("landscape", "portrait"))
    ap.add_argument("--report", type=Path, help="render.cjs JSON for this exact PDF")
    ap.add_argument("--before", type=Path, help="Earlier render.cjs report for an itemized comparison")
    ap.add_argument("--terms", type=Path, help="UTF-8, one required fragment per line")
    ap.add_argument("--preview", type=Path, help="Working directory for color and gray PNGs")
    ap.add_argument("--margin-mm", type=float, default=0, help="Minimum ink margin, requires --preview")
    profile=ap.add_mutually_exclusive_group()
    profile.add_argument('--dense', action='store_true', help='Use the default four-column print profile')
    profile.add_argument('--custom-layout',metavar='REASON',help='Specific non-default print requirement')
    args = ap.parse_args()
    if args.before and not args.report:
        ap.error("--before requires --report")
    if args.margin_mm and not args.preview:
        ap.error("--margin-mm requires --preview")
    report = read_report(args.report) if args.report else None
    orientation = args.orientation or (report or {}).get("orientation", "landscape")
    pdf = PdfReader(str(args.pdf))
    texts, errors = [], []
    if len(pdf.pages) != args.pages or args.pages <= 0:
        errors.append(f"页数 {len(pdf.pages)}，预期 {args.pages}")
    if report:
        if hashlib.sha256(args.pdf.read_bytes()).hexdigest() != report["pdfSHA256"]:
            errors.append("PDF与报告的文件指纹不匹配")
        if (report["pages"], report["orientation"]) != (args.pages, orientation):
            errors.append("布局与指定页数或方向不符")
        print("块数", len(report["blocks"]), "字号/行距pt", report["fontPt"], report["leadingPt"])
        print("各栏剩余行", [c["spareLines"] for c in report["columns"]])
    target = (297, 210) if orientation == "landscape" else (210, 297)
    for i, page in enumerate(pdf.pages, 1):
        for box in (page.mediabox, page.cropbox):
            wh = [float(n) * float(page.user_unit) * 25.4 / 72 for n in (box.width, box.height)]
            if page.rotation % 180:
                wh.reverse()
            if max(abs(x-y) for x,y in zip(wh, target)) > 0.5:
                errors.append(f"第{i}面纸张、方向或裁切框不符 {wh}")
                break
        text = page.extract_text() or ""
        actual = normalize(text)
        if re.search(r'@src|\.html?#|/(?:Users|home)/|file://',actual,re.I):
            errors.append(f'第{i}面有内部来源标记或路径泄漏')
        texts.append(actual)
        if not actual or "\ufffd" in text or "\x00" in text:
            errors.append(f"第{i}面无可提取文字或有缺字标记")
        if report:
            expected = normalize("".join("".join(b["text"]) for b in report["blocks"] if b["page"] == i))
            if actual != expected:
                first = next((j for j, (a,b) in enumerate(zip(actual, expected)) if a!=b), min(len(actual),len(expected)))
                errors.append(f"第{i}面提取文字或次序有差异，首处预期「{expected[first:first+26]}」，实际「{actual[first:first+26]}」")
    if args.custom_layout is not None and not args.custom_layout.strip():
        ap.error('非默认版式请注明具体理由')
    if args.custom_layout:
        print('按特殊版式检查，未验默认密度。理由',args.custom_layout)
    if args.dense or (orientation=='landscape' and not args.custom_layout):
        from dense_audit import audit
        stats, issues = audit(args.pdf,report)
        errors.extend(issues)
        for row in stats:
            print('成品密度与配色',row)
    if args.terms:
        terms = [q.strip() for q in args.terms.read_text(encoding="utf-8-sig").splitlines() if q.strip()]
        missing = [q for q in terms if not any(normalize(q) in t for t in texts)]
        print("片段命中", len(terms)-len(missing), "/", len(terms))
        if missing:
            errors.append("未直接匹配，请复核等价写法或缺项 " + " | ".join(missing))
    if args.before:
        compare(read_report(args.before), report)
    if args.preview:
        preview(args.pdf, args.preview, args.margin_mm, errors)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print("已通过所选机械检查。另查公式含义、图片与纸面可读性")
    return 0


if __name__ == "__main__":
    sys.exit(main())
