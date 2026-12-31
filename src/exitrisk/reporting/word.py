"""Turn a simple Markdown file into a Word file with real headings, tables and code blocks.

Supported: headings, paragraphs, bullet and numbered lists, tables, fenced code blocks, and
bold, inline code and links inside text. List numbers are kept as written, because Word's
automatic numbering would continue from one list into the next. Nested lists and pictures are
not supported.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

import typer

if TYPE_CHECKING:
    from docx.document import Document as WordDocument
    from docx.text.paragraph import Paragraph

INLINE = re.compile(
    r"\*\*(?P<bold>.+?)\*\*|`(?P<code>[^`]+)`|\[(?P<text>[^\]]+)\]\((?P<url>[^)]+)\)"
)
HEADING = re.compile(r"(#{1,6})\s+(.*)")
BULLET = re.compile(r"[-*]\s+(.*)")
NUMBER = re.compile(r"\d+\.\s+(.*)")
CELL_BREAK = re.compile(r"(?<!\\)\|")


@dataclass
class Block:
    """One piece of the document: heading, text, bullet, number, table or code."""

    kind: str
    text: str = ""
    level: int = 0
    rows: list[list[str]] = field(default_factory=list)

    @property
    def plain(self) -> str:
        """The text without Markdown marks."""
        return "".join(text for text, _ in split_inline(self.text))


def split_inline(text: str) -> list[tuple[str, str]]:
    """Split text into (text, style) parts, where style is '', 'bold' or 'code'."""
    parts: list[tuple[str, str]] = []
    position = 0
    for match in INLINE.finditer(text):
        parts.append((text[position : match.start()], ""))
        if match["bold"]:
            parts += [(inner, style or "bold") for inner, style in split_inline(match["bold"])]
        elif match["code"]:
            parts.append((match["code"], "code"))
        else:
            parts.append((f"{match['text']} ({match['url']})", ""))
        position = match.end()
    parts.append((text[position:], ""))
    return [part for part in parts if part[0]]


def split_row(line: str) -> list[str]:
    """Split one table line into cells."""
    inner = line.strip().removeprefix("|")
    if inner.endswith("|") and not inner.endswith("\\|"):
        inner = inner[:-1]
    return [cell.strip().replace("\\|", "|") for cell in CELL_BREAK.split(inner)]


def parse_table(lines: list[str]) -> Block:
    """Read table lines, leaving out the |---| line."""
    rows = [split_row(line) for line in lines]
    if len(rows) < 2 or any(set(cell) - set("-: ") for cell in rows[1]):
        raise ValueError(f"This table has no |---| line: {lines[0]}")
    return Block("table", rows=[rows[0], *rows[2:]])


def parse_markdown(source: str) -> list[Block]:
    """Turn Markdown text into blocks."""
    lines = source.splitlines()
    blocks: list[Block] = []
    index = 0
    joinable = False  # True when the next plain line continues the last block.
    while index < len(lines):
        line = lines[index].strip()
        index += 1
        if line.startswith("```"):
            start = index
            while index < len(lines) and not lines[index].strip().startswith("```"):
                index += 1
            if index == len(lines):
                raise ValueError("A code block is never closed")
            blocks.append(Block("code", "\n".join(lines[start:index])))
            index += 1
            joinable = False
        elif line.startswith("|"):
            start = index - 1
            while index < len(lines) and lines[index].strip().startswith("|"):
                index += 1
            blocks.append(parse_table(lines[start:index]))
            joinable = False
        elif not line:
            joinable = False
        elif match := HEADING.fullmatch(line):
            blocks.append(Block("heading", match[2], level=len(match[1])))
            joinable = False
        elif match := BULLET.fullmatch(line):
            blocks.append(Block("bullet", match[1]))
            joinable = True
        elif match := NUMBER.fullmatch(line):
            blocks.append(Block("number", line))
            joinable = True
        elif joinable:
            blocks[-1].text += f" {line}"
        else:
            blocks.append(Block("text", line))
            joinable = True
    return blocks


def add_inline(paragraph: "Paragraph", text: str) -> None:
    """Add text to a paragraph, keeping bold and code."""
    for part, style in split_inline(text):
        run = paragraph.add_run(part)
        run.bold = style == "bold" or None
        if style == "code":
            run.font.name = "Consolas"


def add_table(document: "WordDocument", rows: list[list[str]]) -> None:
    """Add a table with a bold header that repeats on every page."""
    from docx.oxml import OxmlElement

    width = len(rows[0])
    table = document.add_table(rows=0, cols=width, style="Table Grid")
    for number, row in enumerate(rows):
        if len(row) != width:
            raise ValueError(f"This table row has {len(row)} cells, expected {width}: {row}")
        cells = table.add_row().cells
        for cell, text in zip(cells, row, strict=True):
            add_inline(cell.paragraphs[0], f"**{text}**" if number == 0 and text else text)
    header = table.rows[0]._tr.get_or_add_trPr()
    header.append(OxmlElement("w:tblHeader"))
    document.add_paragraph()


def build_document(blocks: list[Block]) -> "WordDocument":
    """Create the Word document from blocks."""
    from docx import Document
    from docx.enum.style import WD_STYLE_TYPE
    from docx.shared import Pt

    document = Document()
    document.core_properties.author = ""
    code_style = document.styles.add_style("Code Block", WD_STYLE_TYPE.PARAGRAPH)
    code_style.font.name = "Consolas"
    code_style.font.size = Pt(9)
    for block in blocks:
        if block.kind == "heading":
            add_inline(document.add_heading(level=block.level), block.text)
        elif block.kind == "table":
            add_table(document, block.rows)
        elif block.kind == "code":
            document.add_paragraph(block.text, style="Code Block")
        elif block.kind == "bullet":
            add_inline(document.add_paragraph(style="List Bullet"), block.text)
        else:
            add_inline(document.add_paragraph(), block.text)
    return document


def convert(source: Path) -> Path:
    """Write the Word file next to the Markdown file, and return its path."""
    target = source.with_suffix(".docx")
    build_document(parse_markdown(source.read_text(encoding="utf-8"))).save(str(target))
    return target


def word(
    source: Annotated[Path, typer.Argument(help="For example docs/phases/phase_00.md")],
) -> None:
    """Make a Word file from a Markdown file."""
    typer.echo(f"Wrote {convert(source)}")
