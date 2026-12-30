// Static local HTML only. Redirect stdout to a working JSON report.
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {createHash} = require('node:crypto');
const args = process.argv.slice(2);
const portrait = args.includes('--portrait');
const customArg=args.find(x=>x.startsWith('--custom-layout='));
const custom=customArg ? customArg.slice('--custom-layout='.length).trim() : '';
if(customArg && !custom) throw Error('请注明实际版式要求');
const files = args.filter(x => x !== '--portrait' && x!==customArg);
if (files.length !== 2 || !/\.html?$/i.test(files[0]) || !/\.pdf$/i.test(files[1])) {
  console.error('node render.cjs sheet.html draft.pdf [--portrait] [--custom-layout=reason] > layout.json');
  process.exit(2);
}
const [source,dest] = files.map(x => path.resolve(x));
const css = fs.readFileSync(path.join(__dirname,'../assets/dense.css'),'utf8') +
  (portrait ? '\n@page{size:A4 portrait;margin:0}:root{--paper-w:209.8mm;--paper-h:296.8mm;--cols:repeat(3,minmax(0,1fr))}' : '');
const digest = data => createHash('sha256').update(data).digest('hex');
async function main() {
  const {chromium} = require('playwright');
  const exe = process.env.CHROME_PATH ||
    [chromium.executablePath(),'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
     '/usr/bin/chromium','/usr/bin/google-chrome'].find(p => fs.existsSync(p));
  const browser = await chromium.launch({headless:true, executablePath:exe});
  try {
    const page = await browser.newPage({javaScriptEnabled:false});
    await page.route(/^https?:/i, route => route.abort());
    await page.emulateMedia({media:'print'});
    await page.goto(pathToFileURL(source).href);
    const report = await page.evaluate(async style => {
      const tag = document.createElement('style');
      tag.textContent = style;
      document.head.prepend(tag);
      const errors=[], columns=[], blocks=[], ids=new Set(), images=[];
      const sheets = [...document.querySelectorAll('body > .sheet')];
      if (!sheets.length || sheets.length !== document.body.children.length) errors.push('Expected one .sheet per side directly in body');
      await Promise.all([...document.images].map(img => img.decode().catch(() => errors.push('Image failed: '+img.alt))));
      await document.fonts.ready;
      const mm = px => +(px*25.4/96).toFixed(2);
      const font = getComputedStyle(document.body);
      const line = parseFloat(font.lineHeight);
      const pt = px => +(parseFloat(px)*.75).toFixed(3);
      const norm = str => str.replace(/\s+/g,' ').trim();
      // Reflow complete topics in reading order using actual rendered heights.
      // Only the text compiler opts in. Hand-positioned HTML stays fixed.
      // Optional paragraphs stay with their own topic. Never remove required text.
      const reserve=[];
      const candidates=[...document.querySelectorAll('p[data-reserve]')];
      const heights=candidates.map(el=>el.getBoundingClientRect().height/line);
      for(const el of candidates) el.style.display='none';
      let flow=null;
      if(document.body.dataset.flow==='auto'){
        const cols=sheets.flatMap(s=>[...s.querySelectorAll(':scope > .col')]);
        const units=[];
        for(const col of cols) for(const el of [...col.children]){
          if(el.matches('h2')) units.push([]);
          units.at(-1).push(el);
        }
        const n=units.length, k=cols.length, limit=cols[0].getBoundingClientRect().height/line;
        if(n<k) throw Error('只有'+n+'个主题，分成'+k+'栏前请按独立问法拆块');
        function layout(){
        const sum=[0],rows=[];
        for(const group of units){
          const h=group.reduce((h,e)=>h+e.getBoundingClientRect().height/line,0);
          sum.push(sum.at(-1)+h);
          rows.push({title:group[0].innerText,rows:Math.round(h)});
        }
        const dp=Array.from({length:k+1},()=>Array(n+1).fill(Infinity));
        const prev=dp.map(a=>a.map(()=>-1));
        dp[0][0]=0;
        for(let c=1;c<=k;c++) for(let end=c;end<=n;end++){
          for(let start=c-1;start<end;start++){
            const height=sum[end]-sum[start],excess=Math.max(0,height-limit-.03);
            const cost=dp[c-1][start]+excess*excess*1e5+(height-sum[n]/k)**2;
            if(cost<dp[c][end]) {dp[c][end]=cost; prev[c][end]=start;}
          }
        }
        const cuts=[n];
        for(let c=k;c>=1;c--) cuts.unshift(prev[c][cuts[0]]);
        return {rows,cuts,capacity:Math.floor(limit+.03),total:Math.round(sum[n]),cost:dp[k][n]};
        }
        flow=layout();
        for(const el of candidates){
          el.style.display='';
          const attempt=layout();
          if(attempt.cost<1e4) flow=attempt;
          else el.style.display='none';
        }
        for(let i=0;i<k;i++) cols[i].replaceChildren(...units.slice(flow.cuts[i],flow.cuts[i+1]).flat());
      }
      for(const [j,el] of candidates.entries()){
        const col=el.parentElement;
        if(!flow){
          el.style.display='';
          if(col.lastElementChild.getBoundingClientRect().bottom>col.getBoundingClientRect().bottom+.5) el.style.display='none';
        }
        const included=el.style.display!=='none';
        reserve.push({text:el.textContent,rows:Math.round(heights[j]),included});
        if(!included) el.remove();
      }
      for (const [i, sheet] of sheets.entries()) {
        const cols = [...sheet.querySelectorAll(':scope > .col')];
        const sb = sheet.getBoundingClientRect();
        if (!cols.length || cols.length !== sheet.children.length) errors.push('Missing .col on page '+(i+1));
        for (const [j,c] of cols.entries()) {
          const box=c.getBoundingClientRect(), loc={page:i+1,col:j+1};
          const where = 'P'+loc.page+' C'+loc.col+' ';
          const warn = (reason, el) => errors.push(where+reason+' '+norm(el.innerText).slice(0,30));
          let bottom=box.top, block=null, tails=0, waste=0;
          if (!c.children.length || !c.firstElementChild.matches('h2')) warn('Expected a heading',c);
          if (box.right>sb.right+.5 || box.bottom>sb.bottom+.5 || Math.abs(box.top-cols[0].getBoundingClientRect().top)>.5) warn('Grid exceeded',c);
          for (const el of c.children) {
            const rect=el.getBoundingClientRect(), st=getComputedStyle(el);
            bottom = Math.max(bottom,rect.bottom);
            if (rect.height<1 || st.visibility==='hidden' || st.display==='none') warn('Hidden content',el);
            if (el.matches('p,h2') && (st.fontSize!==font.fontSize || st.lineHeight!==font.lineHeight)) warn('Mixed size/leading',el);
            if (el.matches('h2')) {
              if (!el.nextElementSibling || el.nextElementSibling.matches('h2')) warn('Empty topic',el);
              const title=norm(el.innerText), id=el.dataset.id || title;
              if (!id || ids.has(id)) warn('Empty or duplicate heading ID',el);
              ids.add(id);
              block={id,title,...loc,text:[],structure:[]};
              blocks.push(block);
            }
            if (!block) continue;
            block.text.push(norm(el.innerText));
            block.structure.push([el.tagName, ...[...el.querySelectorAll('sub,sup,img')].map(x =>
              x.tagName==='IMG' ? ['IMG',x.alt] : [x.tagName,x.innerText])]);
            for (const im of el.querySelectorAll('img')) {
              const w=im.getBoundingClientRect().width;
              images.push({...loc,id:block.id,alt:im.alt,widthMm:mm(w),widthFraction:+(w/box.width).toFixed(3),ppi:w?Math.round(im.naturalWidth*96/w):0});
              if (w<1 || !im.naturalWidth || w>box.width+.5) warn('Invalid image size',el);
            }
            const r=document.createRange();
            r.selectNodeContents(el);
            const rects=[...r.getClientRects()].filter(x => x.width>.01 && x.height>0);
            if (rects.some(t => t.right>box.right+1 || t.left<box.left-1) || el.scrollWidth>el.clientWidth+1) warn('Horizontal overflow',el);
            if (el.matches('p,h2') && rects.length && Math.abs(rects[0].left-box.left)>.5) warn('Text indent',el);
            if (el.matches('p') && rect.height>line*1.5 && rects.length) {
              const fill=Math.min(1,Math.max(0,(rects.at(-1).right-box.left)/box.width));
              if (fill<.30) tails++;
              waste+=1-fill;
            }
          }
          if (bottom>box.bottom+.5 || c.scrollHeight>c.clientHeight+1) warn('Vertical overflow',c);
          for (const el of c.querySelectorAll('.keep,b,sub,sup')) {
            const r=[...el.getClientRects()];
            if (r.length>1 && r.at(-1).top-r[0].top>line*.55) warn('Broken token',el);
          }
          columns.push({...loc,widthMm:mm(box.width),rows:+((bottom-box.top)/line).toFixed(2),
            spareLines:+((box.bottom-bottom)/line).toFixed(2),shortTails:tails,unusedTailLines:+waste.toFixed(2)});
        }
      }
      return {flow,reserve,pages:sheets.length,fontPt:pt(font.fontSize),leadingPt:pt(font.lineHeight),columns,images,blocks,errors};
    },css);
    report.orientation=portrait?'portrait':'landscape';
    // Both the CLI and the Python workflow must check real content at the default size.
    report.layoutReason=custom || (portrait ? 'portrait' : null);
    report.charsByPage=Array.from({length:report.pages},(_,i)=>
      report.blocks.filter(b=>b.page===i+1).reduce((n,b)=>n+[...b.text.join('').replace(/\s/g,'')].length,0));
    for(const b of report.blocks) if(/@src\b|<!--\s*src:|\.html?#|\/Users\/|file:\/\//i.test(b.text.join('')))
      report.errors.push('P'+b.page+' C'+b.col+' '+b.title+' 源稿标记或内部路径混入正文');
    if(!report.layoutReason){
      const {fontPt,leadingPt,columns,errors}=report;
      if(fontPt<8.3 || fontPt>9 || leadingPt<10.4 || leadingPt>11.6)
        errors.push('字号或行距偏离默认范围。请先恢复8.6pt/10.78pt，按原字号实测余量，补充可答题的课程内容');
      for(const [i,count] of report.charsByPage.entries()){
        const cols=columns.filter(c=>c.page===i+1);
        if(cols.length!==4) errors.push('P'+(i+1)+' 默认需要四栏');
        if(count<3000) errors.push('P'+(i+1)+' 只有'+count+'个非空白字符，请查未收录的知识、例外和解法');
        for(const c of cols) if(c.spareLines>5)
          errors.push('P'+c.page+' C'+c.col+' 余'+c.spareLines+'行，先重分栏再补高价值内容');
      }
      for(const b of report.blocks){
        if(/考前(?:必须练|必练|练习计划|复习计划|先练|冲刺建议)|复习时间安排|临考建议|考场时间分配/.test(b.text.join('')))
          errors.push('P'+b.page+' C'+b.col+' '+b.title+' 含学习安排，请换成可直接查用的课程内容');
      }
    }
    if (report.errors.length===0) {
      const pdf=await page.pdf({preferCSSPageSize:true,printBackground:true,omitBackground:true,displayHeaderFooter:false});
      fs.writeFileSync(dest,pdf,{flag:'wx'});
      report.pdfSHA256=digest(pdf);
    }
    console.log(JSON.stringify(report,null,2));
    if (report.errors.length) {
      console.error(report.errors.slice(0,10).join('\n'));
      process.exitCode=1;
    }
  } finally { await browser.close(); }
}
main().catch(e=>{console.error(e.message); process.exitCode=1;});
