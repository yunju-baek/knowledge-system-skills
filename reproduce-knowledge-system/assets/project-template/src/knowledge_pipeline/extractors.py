from __future__ import annotations

import html
import shutil
import subprocess
import tempfile
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree

from .util import normalize_text


class _TextHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        if data.strip():
            self.parts.append(data)


def _read_text(path: Path) -> str:
    for encoding in ("utf-8", "utf-8-sig", "cp949"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return path.read_text(encoding="utf-8", errors="replace")


def _extract_html(path: Path) -> str:
    parser = _TextHTMLParser()
    parser.feed(_read_text(path))
    return "\n".join(html.unescape(part) for part in parser.parts)


def _extract_docx(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        xml = archive.read("word/document.xml")
    root = ElementTree.fromstring(xml)
    paragraphs = []
    for paragraph in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"):
        text = "".join(node.text or "" for node in paragraph.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"))
        if text.strip():
            paragraphs.append(text)
    return "\n\n".join(paragraphs)


def _extract_pdf(path: Path) -> tuple[str, str]:
    executable = shutil.which("opendataloader-pdf")
    if not executable:
        raise RuntimeError("opendataloader-pdf is not installed")
    result = subprocess.run(
        [executable, str(path), "-f", "markdown", "--to-stdout", "--threads", "1"],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout, "opendataloader-pdf"


def _extract_hwp(path: Path) -> tuple[str, str]:
    executable = shutil.which("unhwp")
    if not executable:
        raise RuntimeError("unhwp is not installed")
    with tempfile.TemporaryDirectory(prefix="knowledge-unhwp-") as temporary:
        output = Path(temporary)
        subprocess.run(
            [executable, "convert", str(path), "-o", str(output), "--formats", "md,txt,json", "--no-images", "-q"],
            check=True,
            capture_output=True,
            text=True,
        )
        markdown = sorted(output.rglob("*.md"))
        text_files = sorted(output.rglob("*.txt"))
        candidates = markdown or text_files
        if not candidates:
            raise RuntimeError("unhwp produced no text output")
        return "\n\n".join(_read_text(candidate) for candidate in candidates), "unhwp"


def extract(path: Path) -> tuple[str, str]:
    suffix = path.suffix.casefold()
    if suffix in {".txt", ".md", ".csv", ".json", ".jsonl", ".xml"}:
        return normalize_text(_read_text(path)), "builtin-text"
    if suffix in {".html", ".htm"}:
        return normalize_text(_extract_html(path)), "builtin-html"
    if suffix == ".docx":
        return normalize_text(_extract_docx(path)), "builtin-docx"
    if suffix == ".pdf":
        text, extractor = _extract_pdf(path)
        return normalize_text(text), extractor
    if suffix in {".hwp", ".hwpx"}:
        text, extractor = _extract_hwp(path)
        return normalize_text(text), extractor
    raise RuntimeError(f"unsupported source format: {suffix or 'no extension'}")
