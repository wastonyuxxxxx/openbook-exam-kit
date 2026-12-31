"""Build a print-ready, vector PDF from ordered lecture PDF sources.

Run with a JSON manifest. See references/manifest.md for the schema.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import tempfile
import unicodedata
import zipfile
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path

import pymupdf as pdf


MM = 72 / 25.4
WIDTH, HEIGHT = 297 * MM, 210 * MM
INK = (0.09, 0.11, 0.14)
MUTED = (0.30, 0.34, 0.39)
ACCENT = (0.09, 0.24, 0.39)
RULE = (0.78, 0.81, 0.84)
WHITE = (1, 1, 1)
SECTION_ROWS = 1 + int((HEIGHT - 37 - 88) / 14)
INDEX_ROWS = 1 + int((HEIGHT - 31 - 84) / 13.5)


@dataclass
class Source:
    id: str
    title: str
    directory_title: str
    footer: str
    path: Path
    document: pdf.Document
    columns: int
    rows: int
    start: int

    @property
    def slots(self) -> int:
        return self.columns * self.rows

    @property
    def sheets(self) -> int:
        return math.ceil(len(self.document) / self.slots)

    @property
    def end(self) -> int:
        return self.start + self.sheets - 1

    def print_page(self, original: int) -> int:
        if not 1 <= original <= len(self.document):
            raise ValueError(f"{self.id}: original page {original} is out of range")
        return self.start + (original - 1) // self.slots


class Typography:
    def __init__(self, cjk_path: Path, latin_path: Path):
        for path in (cjk_path, latin_path):
            if not path.is_file():
                raise FileNotFoundError(f"Font file not found: {path}")
        self.names = ("Song", "Calibri")
        self.paths = (cjk_path, latin_path)
        self.faces = tuple(pdf.Font(fontfile=str(path)) for path in self.paths)

    def runs(self, text: str) -> list[tuple[int, str]]:
        runs: list[tuple[int, str]] = []
        for char in str(text):
            latin = ord(char) < 128 or char in "–—" or unicodedata.name(char, "").startswith("LATIN")
            preferred = int(latin)
            if not self.faces[preferred].has_glyph(ord(char)) and not char.isspace():
                preferred = 1 - preferred
                if not self.faces[preferred].has_glyph(ord(char)):
                    raise ValueError(f"Neither supplied font supports {char!r}")
            if runs and runs[-1][0] == preferred:
                runs[-1] = (preferred, runs[-1][1] + char)
            else:
                runs.append((preferred, char))
        return runs

    def measure(self, text: str, size: float) -> float:
        return sum(self.faces[i].text_length(run, fontsize=size) for i, run in self.runs(text))

    def draw(self, page: pdf.Page, x: float, y: float, text: str,
             size: float, color=INK) -> None:
        for index, run in self.runs(text):
            page.insert_text(
                (x, y), run, fontsize=size, fontname=self.names[index],
                fontfile=str(self.paths[index]), color=color, overlay=True,
            )
            x += self.faces[index].text_length(run, fontsize=size)

    def fit(self, text: str, width: float, preferred: float, minimum: float) -> float:
        if self.measure(text, minimum) > width:
            raise ValueError(f"Directory text too long at readable size: {text!r}; shorten it")
        measured = self.measure(text, preferred)
        return preferred if measured <= width else max(minimum, preferred * width / measured)


def absolute(base: Path, value: str) -> Path:
    path = Path(value).expanduser()
    return (path if path.is_absolute() else base / path).resolve()


def load_sources(specs: list[dict], base: Path, stack: ExitStack, first_page: int) -> list[Source]:
    if not specs:
        raise ValueError("Provide at least one source PDF")
    sources = []
    seen = set()
    start = first_page
    for spec in specs:
        identifier = spec["id"]
        if identifier in seen:
            raise ValueError(f"Duplicate source id: {identifier}")
        seen.add(identifier)
        path = absolute(base, spec["path"])
        if "member" in spec:
            with zipfile.ZipFile(path) as archive:
                content = archive.read(spec["member"])
            source = stack.enter_context(pdf.open(stream=content, filetype="pdf"))
        else:
            source = stack.enter_context(pdf.open(path))
        if not source.is_pdf or source.needs_pass or not len(source):
            raise ValueError(f"Unreadable, encrypted or empty PDF: {path}")
        default = [2, 1] if all(page.rect.width < page.rect.height for page in source) else [2, 2]
        layout = spec.get("layout", default)
        if (not isinstance(layout, list) or len(layout) != 2 or
                any(type(n) is not int or n <= 0 for n in layout)):
            raise ValueError(f"{identifier}: layout must be [positive columns, positive rows]")
        section = Source(
            identifier, spec["title"], spec.get("directory_title", spec["title"]),
            spec.get("footer", spec["title"]), path, source, *layout, start,
        )
        sources.append(section)
        start = section.end + 1
    return sources


def ranges(pages: set[int]) -> str:
    ordered = sorted(pages)
    if not ordered:
        raise ValueError("Index item must refer to at least one original page")
    groups = []
    first = last = ordered[0]
    for n in ordered[1:]:
        if n == last + 1:
            last = n
        else:
            groups.append(str(first) if first == last else f"{first}–{last}")
            first = last = n
    groups.append(str(first) if first == last else f"{first}–{last}")
    return "  ".join(groups)


def source_range(source: Source) -> str:
    return str(source.start) if source.start == source.end else f"{source.start}–{source.end}"


def book_pages(specs: list[dict], sources: list[Source]) -> dict[str, dict[int, int]]:
    """Map verified physical PDF ranges to printed textbook pages."""
    maps = {}
    for spec, source in zip(specs, sources):
        if "printed_pages" not in spec:
            continue
        pages = {}
        for segment in spec["printed_pages"]:
            if (not isinstance(segment, list) or len(segment) != 3 or
                    any(type(n) is not int or n < 1 for n in segment)):
                raise ValueError("printed_pages requires [PDF first, PDF last, printed first] ranges")
            first, last, printed = segment
            if first > last or last > len(source.document):
                raise ValueError(f"{source.id}: invalid PDF range {segment}")
            for n in range(first, last + 1):
                if n in pages:
                    raise ValueError(f"{source.id}: overlapping PDF ranges at {n}")
                pages[n] = printed + n - first
        if not pages or len(set(pages.values())) != len(pages):
            raise ValueError(f"{source.id}: missing or ambiguous printed page numbers")
        maps[source.id] = pages
    if maps and len(maps) != len(sources):
        raise ValueError("Use the same page numbering system for all textbooks")
    return maps


def map_keywords(specs: list[dict], sources: list[Source], original=False,
                 books: dict[str, dict[int, int]] | None = None) -> list[tuple[str, str]]:
    by_id = {source.id: source for source in sources}
    mapped = []
    for spec in specs:
        key = spec["sort_key"]
        if not key or not key.isascii():
            raise ValueError(f"Provide an ASCII pinyin or Latin sort_key for {spec['term']}")
        groups: dict[int, set[int]] = {}
        for ref in spec["refs"]:
            source = by_id[ref["source"]]
            for item in ref["pages"]:
                if type(item) is int:
                    first = last = item
                elif (isinstance(item, list) and len(item) == 2 and
                      all(type(n) is int for n in item)):
                    first, last = item
                else:
                    raise ValueError(f"Invalid original page or range: {item!r}")
                if first > last:
                    raise ValueError(f"Reversed original page range: {item!r}")
                # A contiguous original range maps to contiguous printed pages.
                start, end = source.print_page(first), source.print_page(last)
                number = sources.index(source) + 1 if original else 0
                if original:
                    start, end = first, last
                target = groups.setdefault(number, set())
                if books:
                    for n in range(start, end + 1):
                        if n not in books[source.id]:
                            raise ValueError(f"{source.id}: no verified printed page for PDF page {n}")
                        target.add(books[source.id][n])
                else:
                    target.update(range(start, end + 1))
        term = spec["term"].replace("、", "  ")
        if not groups:
            raise ValueError("Missing keyword references")
        def prefix(n):
            if books is not None:
                return f"{sources[n-1].directory_title} " if len(sources) > 1 else ""
            return f"{n}:" if n and len(sources) > 1 else ""
        span = "  ".join(prefix(n) + ranges(groups[n]) for n in sorted(groups))
        mapped.append((key.casefold(), term, span))
    mapped.sort(key=lambda item: (item[0], item[1]))
    return [(term, pages) for _, term, pages in mapped]


def footer(page: pdf.Page, typography: Typography, chapter: str,
           number: int, total: int, margin: float) -> None:
    size = 8.6
    y = HEIGHT - max(10, margin)
    text = f"{number} / {total}"
    right = WIDTH - margin - typography.measure(text, size)
    if chapter:
        width = typography.measure(chapter, size)
        if margin + width + 10 >= right:
            raise ValueError(f"Chapter footer too long: {chapter!r}")
        page.draw_rect(pdf.Rect(margin - 1, y - 8, margin + width + 2, y + 2),
                       color=None, fill=WHITE, overlay=True)
        typography.draw(page, margin, y, chapter, size, MUTED)
    page.draw_rect(pdf.Rect(right - 2, y - 8, WIDTH - margin + 1, y + 2),
                   color=None, fill=WHITE, overlay=True)
    typography.draw(page, right, y, text, size, MUTED)


def index_sections(sections, source):
    entries = []
    last = 0
    for spec in sections:
        start, end = spec["pages"]
        if (type(start) is not int or type(end) is not int or
                not last < start <= end <= len(source.document)):
            raise ValueError("Sections must be ordered, non-overlapping PDF page ranges")
        entries.append((spec["title"], str(start) if start == end else f"{start}–{end}"))
        last = end
    return entries


def directory(doc: pdf.Document, typography: Typography, sources: list[Source],
              keywords: list[tuple[str, str]], total: int, count: int,
              original=False, books=None, sections=None) -> None:
    multi = original and len(sources) > 1
    entries = []
    if books is None:
        if sections:
            entries = sections
        elif multi:
            entries = [(f"{i}  {s.directory_title}", str(len(s.document)))
                       for i, s in enumerate(sources, 1)]
        elif not original:
            entries = [(s.directory_title, source_range(s)) for s in sources]
    # Single-volume references need the chapter list only once. Each continuation
    # page can use the former chapter column for another column of keywords.
    compact = bool(sections) and len(entries) <= SECTION_ROWS
    for i in range(count):
        # Keep the file key on each side when it fits. Otherwise continue numbering.
        first, last = 0, len(entries)
        if compact and i:
            last = 0
        elif len(entries) > SECTION_ROWS:
            first, last = i * len(entries) // count, (i + 1) * len(entries) // count
        if compact:
            width = 3 * count - 1
            terms = keywords[max(0, 3*i-1) * len(keywords) // width:(3*i+2) * len(keywords) // width]
        else:
            terms = keywords[i * len(keywords) // count:(i + 1) * len(keywords) // count]
        directory_page(doc, typography, entries[first:last], terms, total, i + 1, multi, books)


def directory_page(doc, typography, entries, keywords, total, number, multi, books):
    page = doc.new_page(width=WIDTH, height=HEIGHT)
    left = 17
    split = 306 if keywords else WIDTH - 17
    title = "目录与关键词索引" if keywords else "目录"
    if not entries:
        title = "教材关键词与概念索引" if books is not None else "关键词索引"
    typography.draw(page, left, 37, title, 22, ACCENT)
    if total > 1 and len(keywords) > 1:
        guide = f"{keywords[0][0]}  —  {keywords[-1][0]}"
        if typography.measure(guide, 11) < WIDTH - 310:
            typography.draw(page, WIDTH - 17 - typography.measure(guide, 11), 36, guide, 11, MUTED)
    page.draw_line((left, 49), (WIDTH - 17, 49), color=RULE, width=0.5)
    if entries:
        typography.draw(page, left, 65, "文件编号及名称（原件页数）" if multi else "章节目录", 12.5, ACCENT)

    row_height = min(28.6, (HEIGHT - 37 - 88) / max(1, len(entries) - 1))
    if row_height < 14:
        raise ValueError("Section pagination exceeds available row capacity")
    for index, (label, span) in enumerate(entries):
        y = 88 + index * row_height
        right = split - 9 - typography.measure(span, 10.8)
        size = typography.fit(label, right - left - 8, 11.6, 9.5)
        typography.draw(page, left, y, label, size)
        typography.draw(page, right, y, span, 10.8, ACCENT)
        page.draw_line((left, y + min(10, row_height - 3)), (split - 9, y + min(10, row_height - 3)),
                       color=RULE, width=0.45)

    if keywords:
        right_x = split + 13 if entries else left
        right_end = WIDTH - 17
        heading = "关键词索引（文件编号:原页码）" if multi else "关键词索引（拼音及字母顺序）"
        if books is not None:
            heading = "拼音及字母顺序（教材印刷页码）" if books else "拼音及字母顺序（PDF 物理页码）"
        typography.draw(page, right_x, 65, heading, 12.5, ACCENT)
        if entries:
            page.draw_line((split, 58), (split, HEIGHT - 21), color=RULE, width=0.6)
        columns = math.ceil(len(keywords) / INDEX_ROWS)
        rows_per_column = math.ceil(len(keywords) / columns)
        spacing = min(18, (HEIGHT - 31 - 84) / max(1, rows_per_column - 1))
        if spacing < 13.5:
            raise ValueError("Keyword pagination exceeds available row capacity")
        gap = 15
        width = (right_end - right_x - gap * (columns - 1)) / columns
        for index, (term, span) in enumerate(keywords):
            col, row = divmod(index, rows_per_column)
            x = right_x + col * (width + gap)
            y = 84 + row * spacing
            page_size = 9.5
            page_x = x + width - typography.measure(span, page_size)
            size = typography.fit(term, page_x - x - 8, 10.2, 9.0)
            typography.draw(page, x, y, term, size)
            typography.draw(page, page_x, y, span, page_size, ACCENT)
    footer(page, typography, "", number, total, 17)


def build(doc: pdf.Document, typography: Typography, sources: list[Source],
          keywords: list[tuple[str, str]], config: dict) -> list[int]:
    total = sources[-1].end
    margin = float(config.get("margin_mm", 3.5)) * MM
    gap = float(config.get("gap_mm", 1.4)) * MM
    clearance = float(config.get("footer_clearance_mm", 0)) * MM
    if not all(math.isfinite(n) and n >= 0 for n in (margin, gap, clearance)):
        raise ValueError("Margins, gaps and footer clearance must be finite and nonnegative")
    directory(doc, typography, sources, keywords, total, sources[0].start - 1)
    placements = []
    expected_counts = [0] * len(doc)

    for source in sources:
        width = (WIDTH - 2 * margin - gap * (source.columns - 1)) / source.columns
        height = (HEIGHT - 2 * margin - clearance - gap * (source.rows - 1)) / source.rows
        if width <= 0 or height <= 0:
            raise ValueError(f"{source.id}: layout has no printable area")
        for offset in range(0, len(source.document), source.slots):
            page = doc.new_page(width=WIDTH, height=HEIGHT)
            number = page.number + 1
            footer(page, typography, source.footer, number, total, margin)
            count = min(source.slots, len(source.document) - offset)
            expected_counts.append(count)
            for slot in range(count):
                row, col = divmod(slot, source.columns)
                x = margin + col * (width + gap)
                y = margin + row * (height + gap)
                rect = pdf.Rect(x, y, x + width, y + height)
                placements.append((page.number, source.document, offset + slot, rect))

    # Subset just our own fonts before adding the original PDF content.
    # Import the source forms UNDER the existing footer so page labels overlay the source.
    doc.subset_fonts()
    for target, source, original, rect in placements:
        doc[target].show_pdf_page(rect, source, original, keep_proportion=True, overlay=False)
    doc.set_toc([[1, "目录", 1]] + [[1, s.title, s.start] for s in sources])
    doc.set_metadata({"title": config.get("title", "开卷考试材料")})
    doc.xref_set_key(doc.pdf_catalog(), "ViewerPreferences",
                     "<< /Duplex /DuplexFlipShortEdge /PrintScaling /None >>")
    return expected_counts


def verify(path: Path, expected: list[int], sources: list[Source],
           preview_dir: Path | None) -> None:
    with pdf.open(path) as result:
        total = len(expected)
        if len(result) != total or len(result.get_toc()) != 1 + len(sources):
            raise ValueError("Output page or bookmark count differs from plan")
        for page, count in zip(result, expected):
            if abs(page.rect.width - WIDTH) > 0.02 or abs(page.rect.height - HEIGHT) > 0.02:
                raise ValueError(f"Page {page.number + 1} is not A4 landscape")
            forms = [obj for obj in page.get_xobjects() if obj[2] == 0]
            if len(forms) != count:
                raise ValueError(f"Page {page.number + 1}: expected {count} original pages, found {len(forms)}")
            text = " ".join(page.get_text().split())
            if f"{page.number + 1} / {total}" not in text:
                raise ValueError(f"Missing final page number on page {page.number + 1}")
        for source in sources:
            if " ".join(source.footer.split()) not in " ".join(result[source.start - 1].get_text().split()):
                raise ValueError(f"Missing chapter footer on {source.start}: {source.title}")
        if preview_dir:
            preview_dir.mkdir(parents=True, exist_ok=True)
            sample_pages = set(range(1, sources[0].start if sources else total + 1))
            if sources:
                longest = max(sources, key=lambda s: s.sheets)
                portrait = next((s for s in sources if s.rows == 1), sources[-1])
                sample_pages.update([sources[0].start, (longest.start + longest.end) // 2, portrait.start, total])
            for number in sorted(sample_pages):
                result[number - 1].get_pixmap(matrix=pdf.Matrix(1.5, 1.5), alpha=False).save(
                    preview_dir / f"preview-{number:04d}.png"
                )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--preview-dir", type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--index-only", action="store_true", help="index original files and PDF pages")
    modes.add_argument("--textbook-index", action="store_true", help="index textbook concepts only")
    parser.add_argument("--plan", action="store_true")
    parser.add_argument("--replace", action="store_true", help="allow replacing the explicit output file")
    args = parser.parse_args()
    manifest = args.manifest.resolve()
    config = json.loads(manifest.read_text(encoding="utf-8-sig"))
    with ExitStack() as stack:
        standalone = args.index_only or args.textbook_index
        terms = config.get("keywords", [])
        sections = config.get("sections", [])
        if sections and not (args.index_only and len(config["sources"]) == 1):
            parser.error("sections requires --index-only with a single PDF")
        if standalone and not terms:
            parser.error("standalone index requires keywords")
        single = args.index_only and len(config["sources"]) == 1
        if single and len(sections) <= SECTION_ROWS:
            term_pages = math.ceil((len(terms) + (INDEX_ROWS if sections else 0)) / (3 * INDEX_ROWS))
        else:
            term_pages = math.ceil(len(terms) / ((3 if args.textbook_index else 2) * INDEX_ROWS))
        directory_count = max(1, term_pages,
                              0 if args.textbook_index else math.ceil(len(sections or config["sources"]) / SECTION_ROWS))
        sources = load_sources(config["sources"], manifest.parent, stack, directory_count + 1)
        entries = index_sections(sections, sources[0])
        books = book_pages(config["sources"], sources) if args.textbook_index else None
        keywords = map_keywords(terms, sources, standalone, books)
        total = directory_count if standalone else sources[-1].end
        plan = {
            "pages": total,
            "index_pages": directory_count,
            "duplex_sheets": math.ceil(total / 2),
            "original_pages": sum(len(s.document) for s in sources),
            "keywords": len(keywords),
            "sections": [{"id": s.id, "title": s.title, "start": s.start,
                          "end": s.end, "original_pages": len(s.document)} for s in sources],
        }
        if standalone:
            plan["sections"] = [{"id": s.id, "file": i, "original_pages": len(s.document)}
                                for i, s in enumerate(sources, 1)]
        if args.plan:
            print(json.dumps(plan, ensure_ascii=False, indent=2))
            return

        if args.output is not None:
            output = args.output.resolve()
        elif "output" in config:
            output = absolute(manifest.parent, config["output"])
        else:
            parser.error("provide --output or a manifest output field")
        if output.suffix.lower() != ".pdf":
            raise ValueError("Output filename must end in .pdf")
        if output in {s.path for s in sources}:
            raise ValueError("Output must be distinct from input files")
        if output.exists() and not args.replace:
            raise FileExistsError(f"Output exists: {output}; choose another path or use --replace")
        fonts = config.get("fonts", {})
        cjk = absolute(manifest.parent, fonts.get("cjk", r"C:\Windows\Fonts\simsun.ttc"))
        latin = absolute(manifest.parent, fonts.get("latin", r"C:\Windows\Fonts\calibri.ttf"))
        typography = Typography(cjk, latin)

        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=output.parent, prefix=".print-", suffix=".pdf", delete=False) as fp:
            stage = Path(fp.name)
        try:
            with pdf.open() as doc:
                if standalone:
                    directory(doc, typography, sources, keywords, total, directory_count, True, books, entries)
                    doc.subset_fonts()
                    doc.set_toc([[1, "索引", 1]])
                    expected = [0] * total
                else:
                    expected = build(doc, typography, sources, keywords, config)
                doc.save(stage, garbage=3, deflate=True)
            verify(stage, expected, [] if standalone else sources, args.preview_dir)
            if output.exists() and not args.replace:
                raise FileExistsError(f"Output appeared during build: {output}")
            os.replace(stage, output)
        finally:
            stage.unlink(missing_ok=True)
        plan["output"] = str(output)
        print(json.dumps(plan, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

