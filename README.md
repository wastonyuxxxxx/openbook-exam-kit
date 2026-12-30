# biz-cheatsheet-creator

把商科课件、课堂笔记、作业和真题浓缩成一份考场上能直接查用的 **cheatsheet**。这是一个面向 Codex 的技能，默认交付一张横向 A4 双面 PDF。

选材时先问一句：**删掉这句话，拿到题的人会在哪一步卡住？** 如果读者能找到公式，却不知道该取哪一列数，有限的空间就应该优先留给取数规则。

[快速开始](#快速开始) · [安装](#安装) · [选材原则](#选材原则) · [制作与验证](#制作与验证) · [常见问题](#常见问题)

## 成品预览

![横向 A4 单面样张，四栏连续正文，深蓝标题、蓝色术语和浅蓝公式](assets/dense-reference.png)

*成品的一面。点击图片可放大。样张仅供参考排版，新课程的知识和考试范围从本次材料重新提取。*

## 快速开始

已安装技能时，在 Codex 中附上资料、指向本地文件夹，或提供可访问的 Google Drive 链接，然后输入：

```text
用 $biz-cheatsheet-creator 根据这个文件夹做一份 cheatsheet。
老师允许一张 A4 双面打印。我还没系统复习，英文缩写请保留并就地标中文。
以本学期课件为准，结合往年题检查有没有漏掉关键步骤。
```

只想检查或修改现有文件，也可以直接说：

- **查漏**　「用附件里的试卷逐小问检查这份 PDF。标出在哪一面、哪一栏，区分能直接作答、缺条件和完全缺失。先别改文件。」
- **修订**　「把缺失的判断条件补回对应知识块，告诉我挤掉了什么。」
- **改善打印**　「黑字印出来太粗，浅蓝底纹看不清。只改排版，核对文字和公式有没有变化。」

### 需要提供哪些信息？

先给能定位到课程的材料即可。若有本次考试通知、老师划定的范围、打印限制或题型分值，建议一起提供。**一张 A4 双面是制作默认值，是否允许带入以本次考试规定为准。**

技能先在指定范围内盘点可访问的资料，合并重复件，配对题目和答案。需要补充时，提问框会列出已找到的材料种类、数量和关键缺口。影响制作的未知项集中问一次，已知项跳过。无需自己挑选章节和公式。

## 安装

以下命令适用于 macOS 或 Linux。克隆私有仓库需要当前 Git 账号有读取权限。若本地已安装同名技能，请先保存本地修改，避免覆盖。

```bash
mkdir -p "$HOME/.codex/skills"
git clone https://github.com/wastonyuxxxxx/biz-cheatsheet-creator.git \
  "$HOME/.codex/skills/biz-cheatsheet-creator"
```

在新的 Codex 会话里输入 `$biz-cheatsheet-creator` 调用。若使用自定义技能目录，请调整安装路径。

<details>
<summary><strong>本地生成 PDF 所需环境</strong></summary>

需要 Python 3、Node.js、Playwright、Chrome 或 Chromium，以及支持中文的字体。已有可用依赖时可直接使用。以下示例把依赖装在技能目录外：

```bash
ENV_DIR="$HOME/.local/share/biz-cheatsheet-creator"
python3 -m venv "$ENV_DIR/venv"
source "$ENV_DIR/venv/bin/activate"
python -m pip install pypdf pypdfium2 Pillow
npm install --prefix "$ENV_DIR" playwright
export NODE_PATH="$ENV_DIR/node_modules"
"$ENV_DIR/node_modules/.bin/playwright" install chromium
```

确保执行脚本的进程也能使用上述 Python 环境和 `NODE_PATH`。已安装 Chrome 时可省略最后一行，必要时将 `CHROME_PATH` 指向浏览器可执行文件。中文排版优先使用苹方，也可用 Noto Sans CJK SC。换字体后应重新检查断行。

</details>

## 选材原则

| 题目要求 | 纸上保留什么 | 怎样检查 |
| --- | --- | --- |
| 判断与选择 | 适用对象、成立条件、容易混淆的区别 | 只换一个条件，还能判断正误吗？ |
| 综合计算 | 取数位置、变量口径、公式、分支、最后所求和验算 | 换一组数据，能从第一步算到最后一问吗？ |
| 分析讨论 | 现象、机制、另一种解释、验证依据 | 遮住案例名，能独立写出理由吗？ |
| 图表与流程 | 坐标、单位、方向、关键节点和例外 | 看见陌生图表，能分清事实与推断吗？ |

保留教师使用的术语和英文缩写，紧邻简短中文释义。易错条件放回对应知识块。默认省去完整例题、孤立答案、学习提醒和已经掌握的常识。能多放几行时，优先补足会改变答案的条件和推理。

## 制作与验证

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
SKILL="$HOME/.codex/skills/biz-cheatsheet-creator"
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

[技能入口](SKILL.md) · [资料搜集](references/course.md) · [提问与决策](references/decisions.md) · [选材与压缩](references/selection.md) · [按题验收](references/exam-checks.md) · [内容核对](references/content-check.md) · [排版与印前检查](references/print.md)
