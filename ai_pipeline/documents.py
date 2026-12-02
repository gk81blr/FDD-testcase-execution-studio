"""Read the requirement document (Word FDD, Markdown or text) into plain text with headings kept.

Headings become Markdown '#' lines so the AI can cite the section a case comes from.
Tables become '|' rows so field lists and validation rules in tables are not lost.
"""

import re
from pathlib import Path

SUPPORTED = (".docx", ".md", ".txt")


def _docx_to_text(path: Path) -> str:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    doc = Document(str(path))
    lines: list[str] = []
    for block in doc.iter_inner_content():
        if isinstance(block, Paragraph):
            text = block.text.strip()
            if not text:
                continue
            style = (block.style.name if block.style is not None else "") or ""
            m = re.match(r"Heading (\d)", style)
            if style == "Title":
                lines.append(f"# {text}")
            elif m:
                lines.append(f"{'#' * int(m.group(1))} {text}")
            elif "List" in style:
                lines.append(f"- {text}")
            else:
                lines.append(text)
        elif isinstance(block, Table):
            for row in block.rows:
                cells, seen = [], set()
                for cell in row.cells:  # merged cells repeat; keep each once
                    if id(cell._tc) not in seen:
                        seen.add(id(cell._tc))
                        cells.append(cell.text.strip().replace("\n", " "))
                if any(cells):
                    lines.append("| " + " | ".join(cells) + " |")
            lines.append("")
    return "\n".join(lines)


def read_document(path: str | Path) -> str:
    path = Path(path)
    if not path.exists():
        raise SystemExit(f"Document not found: {path}")
    suffix = path.suffix.lower()
    if suffix == ".doc":
        raise SystemExit("Old .doc format is not supported. Open it in Word and Save As .docx.")
    if suffix not in SUPPORTED:
        raise SystemExit(f"Unsupported file type {suffix}. Use one of: {', '.join(SUPPORTED)}")
    text = _docx_to_text(path) if suffix == ".docx" else path.read_text(encoding="utf-8")
    if not text.strip():
        raise SystemExit(f"No text found in {path}")
    return text


def split_sections(text: str, max_chars: int) -> list[str]:
    """Whole document if it fits; otherwise split at the top heading level and pack sections up to max_chars."""
    if len(text) <= max_chars:
        return [text]
    levels = [len(m.group(1)) for m in re.finditer(r"^(#+) ", text, re.M)]
    if not levels:
        return [text[i:i + max_chars] for i in range(0, len(text), max_chars)]
    top = min(levels)
    parts = re.split(rf"(?m)^(?=#{{{top}}} )", text)
    chunks, current = [], ""
    for part in parts:
        if current and len(current) + len(part) > max_chars:
            chunks.append(current)
            current = ""
        current += part
    if current:
        chunks.append(current)
    return chunks
