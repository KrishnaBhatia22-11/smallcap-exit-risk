"""Turn small tables into Markdown."""

import polars as pl


def format_cell(value: object) -> str:
    """Write one value in a readable way."""
    if value is None:
        return ""
    if isinstance(value, int) and not isinstance(value, bool):
        return f"{value:,}"
    if isinstance(value, float):
        return f"{value:,.6f}".rstrip("0").rstrip(".")
    return str(value).replace("|", "\\|").replace("\n", " ")


def show(value: object) -> str:
    """Write a value, such as an earliest date, as text."""
    return str(value)


def to_markdown(table: pl.DataFrame) -> str:
    """Write a table as Markdown."""
    lines = [f"| {' | '.join(table.columns)} |", f"|{'---|' * table.width}"]
    lines += [f"| {' | '.join(format_cell(cell) for cell in row)} |" for row in table.iter_rows()]
    return "\n".join(lines)


def counts_to_markdown(counts: dict[str, int], name: str, count_name: str = "count") -> str:
    """Write a dictionary of counts as a Markdown table."""
    return to_markdown(pl.DataFrame({name: list(counts), count_name: list(counts.values())}))
