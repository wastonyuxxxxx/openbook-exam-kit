# OpenBook Exam Kit

`$openbook-exam-kit` 是一个给 Codex 用的开卷考试资料制作技能。它能把一门课的资料压缩成限页 **cheatsheet**，给已有教材或讲义编一份**独立索引**，也能将分散的课件和案例排成可直接打印的**开卷合订本**。

## 我该选哪一种？

| 你的情况 | 选择 | 提供什么 | 拿到什么 |
| --- | --- | --- | --- |
| 只允许带一两张纸，需要把关键知识写全 | Cheatsheet | 课件、笔记、习题或真题，以及纸张数和单双面要求 | 限页 PDF，保留定义、公式、取数方法、适用条件和案例分析依据 |
| 可以带教材，想按概念快速翻到原文 | 索引 → 教材 | 本次使用的教材版本，最好有可核对书页的 PDF | 按拼音和字母排序的关键词、概念与书页，只取自该版教材 |
| 已经打印了讲义或合订本，翻找太慢 | 索引 → 开卷材料 | 与手头纸本一致的 PDF，或多份原文件 | 可单独打印的章节目录与关键词索引，沿用原页码，无需重印正文 |
| 允许带完整课件，文件分散、版本混杂 | 开卷合订材料 | 课件、讲义、案例、习题、解答及有用的补充资料 | 一份含目录、索引、章节页脚和连续页码的合订 PDF |

**只有 cheatsheet 默认需要确认篇幅。** 索引根据词条量和可读性自然分页。合订本优先收齐有独立价值的材料，默认不限制张数。实际可带的资料以课程规定为准。

## 直接这样用

在 Codex 中附上文件、指定本机课程目录或提供可访问的云盘链接。只输入 `$openbook-exam-kit` 时，技能会先问你要制作哪种资料。已经明确的要求会直接沿用。

**限页浓缩**

```text
用 $openbook-exam-kit 把这门课做成一张 A4 双面的 cheatsheet。
保留老师使用的英文缩写和中文解释，结合习题检查计算步骤和容易混淆的条件。
```

**给教材做索引**

```text
用 $openbook-exam-kit 只给这版教材做概念索引。书前有封面和前言，
请核对正文印刷页码，不要混入讲义或其他版本的内容。
```

**给已有资料做索引**

```text
用 $openbook-exam-kit 给这份已经打印好的合订本做独立索引。
沿用现有章节和页码，按拼音和字母排序，只交付索引 PDF。
```

**从零制作合订本**

```text
用 $openbook-exam-kit 把文件夹里的课件、案例和讲义按课程顺序合订。
核对新旧版本，保留各自独有内容。结合课堂转写挑选索引词，输出可双面打印的 PDF。
```

还可以只查漏、定位或局部修订。例如「用附件里的题目检查现有 cheatsheet，逐问标出在哪一面、哪一栏，哪些条件还缺，先别改稿。」

## 页码怎样对应？

- **教材**优先使用书上印刷的页码，核对封面、前言和插页造成的偏移。无法核实时明确标注 PDF 物理页码。
- **独立资料索引**沿用原 PDF 的物理页码，从 1 开始。多文件用文件编号区分，单本直接显示页码。单独打印的索引不改变原书分页。
- **新合订本**按最终打印页定位。横向课件通常每面四张，竖向讲义通常每面两张。目录增页或拼版调整时，重新计算所有定位。

## Cheatsheet 样张

![横向 A4 四栏速查表，深蓝标题、蓝色术语和浅蓝公式](assets/dense-reference.png)

样张仅展示排版。每次从本课资料重新确定知识范围，先完成内容初稿再参照样张排版。课件、转写、试题、答案和制作底稿保留在对应课程工作区。

## 安装

保留原 GitHub 仓库地址，技能名和本地安装目录已改为 `openbook-exam-kit`。旧版用户请先保存本地改动，更新已有克隆后将技能目录改为新名称，避免同时加载两份。

**Windows PowerShell**

```powershell
New-Item -ItemType Directory -Force "$HOME/.codex/skills" | Out-Null
git clone https://github.com/wastonyuxxxxx/biz-cheatsheet-creator.git "$HOME/.codex/skills/openbook-exam-kit"
```

**macOS / Linux**

```bash
mkdir -p "$HOME/.codex/skills"
git clone https://github.com/wastonyuxxxxx/biz-cheatsheet-creator.git "$HOME/.codex/skills/openbook-exam-kit"
```

使用有仓库读取权限的 Git 账号。安装后在新的 Codex 会话中输入 `$openbook-exam-kit`。

### 本地 PDF 环境

- **索引与合订本**需要 Python 3.10+ 和 PyMuPDF。默认使用 Windows 的宋体与 Calibri，其他系统请在[清单](references/manifest.md)中指定可用字体文件。PPT 请先用演示软件保留版式导出为 PDF。
- **Cheatsheet** 需要 Python、pypdf、pypdfium2、Pillow、Node.js、Playwright、Chrome 或 Chromium，以及中文字体。

在准备运行脚本的 Python 环境里按需安装依赖。以下命令适用于安装全部功能的情况。

```sh
python -m pip install pymupdf pypdf pypdfium2 Pillow
npm install --prefix "$HOME/.cache/openbook-exam-kit" playwright
```

将 `NODE_PATH` 设为上述安装目录下的 `node_modules`。设置 `CHROME_PATH` 指向本机浏览器，或用该目录下的 Playwright 安装 Chromium。Windows 设置示例见[环境与清单](references/manifest.md)。

### 手动生成索引与合订本

在仓库根目录按[清单格式](references/manifest.md)准备来源、词条和原页码。以下命令是三种独立用法，各自使用对应的清单。

```sh
python scripts/build_print_pdf.py textbook.json --textbook-index --output "教材索引.pdf"
python scripts/build_print_pdf.py materials.json --index-only --output "资料索引.pdf"
python scripts/build_print_pdf.py materials.json --output "开卷合订本.pdf"
```

加 `--plan` 可先核对预计页数和纸张数。脚本负责排版和页码映射，选词、版本判断和出处复核由 Codex 结合本课资料完成。

## Cheatsheet 选材与验证

| 题目要求 | 纸上保留什么 | 怎样检查 |
| --- | --- | --- |
| 判断与选择 | 适用对象、成立条件、容易混淆的区别 | 只换一个条件，还能判断正误吗？ |
| 综合计算 | 取数位置、变量口径、公式、分支、最后所求和验算 | 换一组数据，能从第一步算到最后一问吗？ |
| 分析讨论 | 现象、机制、另一种解释、验证依据 | 遮住案例名，能独立写出理由吗？ |
| 图表与流程 | 坐标、单位、方向、关键节点和例外 | 看见陌生图表，能分清事实与推断吗？ |

保留教师使用的术语和英文缩写，紧邻简短中文释义。易错条件放回对应知识块。默认省去完整例题、孤立答案、学习提醒和已经掌握的常识。能多放几行时，优先补足会改变答案的条件和推理。

### 从选材到发布

1. **盘点资料**　区分当次要求、官方课件、往年题和个人整理。无法访问的文件单独标明。
2. **按题选材**　按小问记录来源、必要步骤和取舍理由。长课程逐份整理，保留可复用的底稿。
3. **测量排版**　浏览器测量每个主题的实际高度，按阅读顺序分栏。优先保留必需内容，再尝试放入同主题的候补句。
4. **检查成品**　核对页数、溢出、栏底留白、来源标记、必需片段和禁放内容。查看彩色与灰度预览，再拿题干反查。
5. **发布 PDF**　重新核对源稿、选材清单和成品版本。默认只交付 `课程名-cheatsheet.pdf`。

默认每面四栏，正文 8.6 pt，行距约 10.78 pt。两面采用同一套样式。深蓝标题定位主题，亮蓝文字定位概念和缩写，浅蓝底突出核心公式或关键判断。

> 自动检查能发现漏字、溢出或指定片段缺失。公式含义、知识准确性和题目能否完整作答仍需结合原材料复核。数字预览也不能代替实际打印。

<details>
<summary><strong>手动运行排版与发布脚本</strong></summary>

常规使用时由 Codex 完成这些步骤。手动运行前，先按照[短稿语法](references/print.md)和[选材清单格式](references/content-check.md)准备 `sheet.txt`、`selection.tsv`。脚本接收整理后的稿件，不能直接输入整门课的课件目录。

```bash
SKILL="$HOME/.codex/skills/openbook-exam-kit"
WORK="$PWD"
python "$SKILL/scripts/build_sheet.py" "$WORK/sheet.txt" "$WORK/proof" \
  --plan "$WORK/selection.tsv"
```

从输出中找到本次工作目录，检查其中的 `layout.json`、`evidence.json`、`preview/` 和 `checked.pdf`。完成目检和验题后，将下面的 RUN 替换为该目录，目标文件名须未被占用。

```bash
RUN="$WORK/proof/proof-替换为本次目录名"
python "$SKILL/scripts/build_sheet.py" "$RUN" "$WORK/proof" \
  --plan "$WORK/selection.tsv" --publish "$WORK/课程名-cheatsheet.pdf"
```

仅试排可用 `--trial` 替代 `--plan`，不会生成可发布的 PDF。单面加 `--pages 1`，两张双面加 `--pages 4`，构建和发布时页数保持一致。

</details>

## 常见问题

**只有复习笔记，没有真题，能做吗？**  
可以。会根据现有材料整理，说明哪些范围无法核实。自拟检查题与真实考题分开标注。

**为什么某一栏溢出，另一栏却有空白？**  
默认按完整主题移动，过长的主题可能限制分栏。先把能独立检索的子问题拆开，保持公式与适用条件相邻。总量不足时回查遗漏的材料和题目分支。

**为什么试排没有输出 PDF？**  
先看终端报错和本轮 `layout.json`。若版面通过但内容核对失败，再看 `evidence.json`。修正后重新构建，避免把旧稿当作本次成品。

**怎样打印？**  
默认使用 A4 横向、实际大小、每面一页。左右翻阅通常选择短边翻转，先用打印机预览核对方向、裁边和底纹。

## 进一步阅读

[技能入口](SKILL.md) · [索引与合订清单](references/manifest.md) · [Cheatsheet 制作](references/cheatsheet.md) · [资料搜集](references/course.md) · [提问与决策](references/decisions.md) · [选材与压缩](references/selection.md) · [按题验收](references/exam-checks.md) · [内容核对](references/content-check.md) · [排版与印前检查](references/print.md)
