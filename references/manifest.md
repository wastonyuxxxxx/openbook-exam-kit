# 拼版清单格式

三种用法共用同一清单，所有 `refs.pages` 都从原 PDF 第一张物理页按 1 起算。

- 开卷材料索引加 `--index-only`。多文件时左栏为编号、来源标题和原件页数，右栏如 1:3-5  2:4 表示第一个文件第 3 至 5 页、第二个文件第 4 页。若已合订，直接使用该 PDF，省去文件编号。核对书签与原目录后，可在清单顶层填写 `"sections": [{"title":"章节甲","pages":[2,8]},{"title":"章节乙","pages":[9,15]}]`，对应从 1 起算的原 PDF 起止页，按顺序列出且不得重叠。目录能排进一栏时仅在首页列一次，续页整页排列词条。单独打印索引，不重排原件。
- 教材索引加 `--textbook-index`。只列指定版本教材的词条与页码，跳过课件、章节目录和正文。多册用各册唯一的简短 `directory_title` 区分。在每个教材 source 内填写 `"printed_pages": [[5, 24, 1], [26, 45, 21]]`，每段为 [PDF 起页, PDF 末页, 对应印刷起页]，末页含在内。此例表示从 PDF 第 5 页开始印刷第 1 页，第 25 页是无页码插页。必须按实物或页面图像核对每段起止和断点，不直接套用示例。映射缺口被引用时脚本报错。若印刷页码确实无法核实，全部省略该字段并在交付时说明使用 PDF 物理页码。
- 合订材料不加上述参数，完整列入来源，脚本按目录实际占页和拼版重算正文定位。

在 Windows PowerShell 中，若使用本机隔离依赖，先设置以下环境变量。其他环境按需安装 PyMuPDF，cheatsheet 另需 pypdf、pypdfium2、Pillow、Node.js、Playwright 和 Chromium 或 Chrome。

```powershell
$env:PYTHONUTF8='1'
$env:PYTHONPATH="$HOME/.cache/openbook-exam-kit/python"
$env:NODE_PATH="$HOME/.cache/openbook-exam-kit/node_modules"
if (Test-Path 'C:\Program Files\Google\Chrome\Application\chrome.exe') { $env:CHROME_PATH='C:\Program Files\Google\Chrome\Application\chrome.exe' }
```

调用 `python scripts/build_print_pdf.py manifest.json --output "开卷材料.pdf" --preview-dir "临时预览目录"`。脚本依赖 PyMuPDF（`import pymupdf`）。请使用可实际运行的 Python 解释器；Windows 的 Store alias 不一定可用。已有 PDF 从磁盘以矢量形式导入。

## 示例

```json
{
  "title": "课程名开卷材料",
  "sources": [
    {
      "id": "intro",
      "title": "第一章 主题甲",
      "path": "第一章.pdf",
      "layout": [2, 2]
    },
    {
      "id": "case",
      "title": "第一章 应用案例",
      "directory_title": "案例 应用分析",
      "footer": "第一章 应用案例",
      "path": "案例资料.zip",
      "member": "资料/案例讲义.pdf"
    }
  ],
  "keywords": [
    {
      "term": "概念甲",
      "sort_key": "gainnianjia",
      "refs": [
        {"source": "intro", "pages": [[3, 8]]},
        {"source": "case", "pages": [2, 4]}
      ]
    },
    {
      "term": "术语乙",
      "sort_key": "shuyuyi",
      "refs": [
        {"source": "case", "pages": [5]}
      ]
    }
  ]
}
```

- `sources` 的顺序即整册顺序。每个 source 有唯一 `id`、`title`、`path`；路径相对于 manifest 文件夹（或使用绝对路径）。标题宽度有限时指定简洁的 `directory_title` 和 `footer`；缺省采用 title。ZIP 文件额外填写精确的 `member`。不要预先把整份 ZIP 解压。
- `layout` 是 [列数, 行数]。缺省对横向 PDF 使用 [2,2]，纯竖向 PDF 使用 [2,1]；可在确认更密集仍清晰时使用 [3,2] 等。每个来源从独立打印页开始，末页未占槽位可留白。
- `keywords` 每项含可检索的 `term`、英文或拼音 `sort_key`（用小写 ASCII，例如 “主题甲” → zhutijia）及一个或多个 `refs`。每个 refs 使用 source id、1 基的原件页码数组 `pages`。数组中的整数是单页，[起始, 结束] 是闭区间。引用所选原件中有实际依据的页码。脚本按 sort_key 排序，按模式映射定位并合并相邻页码。
- 可选 `fonts`: {"cjk":"C:/Windows/Fonts/simsun.ttc","latin":"C:/Windows/Fonts/calibri.ttf"}。缺省即这两个 Windows 字体。其它环境可提供实际字体文件。
- 可选 `margin_mm`、`gap_mm` 默认分别是 3.5、1.4。可选 `footer_clearance_mm` 默认 0，页脚直接叠印在原件留白上。只有样页中叠印遮挡实质内容时才增加很小的 clearance。不缩放或裁掉源页内容以图凑满版面。
- `--plan` 输出索引页数、总页数、双面纸张数及来源信息，无文件输出。生成需 `--output` 或 manifest 的 `output` 字段。确需更新现有最终文件时使用 `--replace`。
- 索引按实际条目量自动分页，页数无上限。单条过宽时精简标题或拆分过长的页码串，保留完整定位。不得因目录空间不足删减合订本内容。
- `--preview-dir` 只在需要渲染校验时指定到临时目录，预览不是交付件。输出完成后仍需检查文字密集页与原始比例差异大的页面，确保打印时可读。

