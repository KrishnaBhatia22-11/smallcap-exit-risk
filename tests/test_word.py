"""The Word file must contain every heading, table and code block of its Markdown file."""

from pathlib import Path

import pytest
from docx import Document

from exitrisk.reporting.word import convert, parse_markdown

SAMPLE = """# Title

Some **bold** text with `code` and a [link](https://example.com).

## Tables

| name | value |
|---|---|
| a\\|b | 1 |
| c | |

### Steps

1. First
2. Second

- Dot **one**
- Dot two

```powershell
uv run pytest
# not a heading
| not | a table |
```
"""

# phase_01_brief.md is the owner's text, not a record.
PHASE_RECORDS = [p for p in sorted(Path("docs/phases").glob("*.md")) if "brief" not in p.name]


def test_word_file_has_every_heading_table_and_code_block(tmp_path: Path) -> None:
    source = tmp_path / "sample.md"
    source.write_text(SAMPLE, encoding="utf-8")
    document = Document(str(convert(source)))
    headings = [
        (p.style.name, p.text)
        for p in document.paragraphs
        if p.style is not None and str(p.style.name).startswith("Heading")
    ]
    assert headings == [("Heading 1", "Title"), ("Heading 2", "Tables"), ("Heading 3", "Steps")]
    assert len(document.tables) == 1
    cells = [[cell.text for cell in row.cells] for row in document.tables[0].rows]
    assert cells == [["name", "value"], ["a|b", "1"], ["c", ""]]
    code = [p.text for p in document.paragraphs if p.style and p.style.name == "Code Block"]
    assert code == ["uv run pytest\n# not a heading\n| not | a table |"]
    body = [p.text for p in document.paragraphs]
    assert "Some bold text with code and a link (https://example.com)." in body
    assert "Dot one" in body and "2. Second" in body


@pytest.mark.parametrize("path", PHASE_RECORDS)
def test_real_phase_records_match_their_word_files(path: Path) -> None:
    blocks = parse_markdown(path.read_text(encoding="utf-8"))
    document = Document(str(path.with_suffix(".docx")))
    headings = [
        p.text for p in document.paragraphs if p.style and str(p.style.name).startswith("Heading")
    ]
    assert headings == [block.plain for block in blocks if block.kind == "heading"]
    assert len(document.tables) == sum(block.kind == "table" for block in blocks)
    code = [p.text for p in document.paragraphs if p.style and p.style.name == "Code Block"]
    assert code == [block.text for block in blocks if block.kind == "code"]


def test_unclosed_code_block_is_an_error() -> None:
    with pytest.raises(ValueError, match="code block"):
        parse_markdown("```\nabc")
