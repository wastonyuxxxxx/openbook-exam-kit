"""Recheck an inspected run before copying it to a new delivery path."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import os
import subprocess
import sys


def publish(source, plan, dest, pages):
    tools=Path(__file__).resolve().parent
    run=source.resolve()
    if not run.is_dir() or not (run/'proof.json').is_file():
        raise ValueError('需要本次通过检查的工作目录，不能发布草稿或失败版本')
    proof=json.loads((run/'proof.json').read_text())
    pdf=run/'checked.pdf'
    layout=run/'layout.json'
    files={'pdf':pdf,'layout':layout,'source':Path(json.loads((run/'inputs.json').read_text())['source']),
           'plan':plan,'evidence':run/'evidence.json'}
    for key,file in files.items():
        if hashlib.sha256(file.read_bytes()).hexdigest()!=proof[key]:
            raise ValueError(key+' 已变动，请用当前源稿重新生成并复核')
    if pages!=proof['pages'] or dest.exists():
        raise ValueError('请核实页数或选择新路径，保护已有文件')
    with TemporaryDirectory(dir=dest.parent) as tmp:
        candidate=Path(tmp)/'validated.pdf'
        candidate.write_bytes(pdf.read_bytes())
        subprocess.run([sys.executable,tools/'check_pdf.py',candidate,'--pages',str(pages),'--report',layout,
                        '--dense','--preview',tmp,'--margin-mm','3.5'],check=True)
        subprocess.run([sys.executable,tools/'check_content.py',plan,'--report',layout,'--pdf',candidate],
                       check=True,stdout=subprocess.DEVNULL)
        os.link(candidate,dest)
    print('交付文件已复核',dest)
