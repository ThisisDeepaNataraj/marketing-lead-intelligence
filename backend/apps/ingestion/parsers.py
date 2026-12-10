from dataclasses import dataclass, field
import io
import shutil
from pathlib import Path
from typing import Any
import pandas as pd
import pymupdf
from docx import Document
from PIL import Image
import pytesseract
from django.conf import settings
from .models import UploadedFile


@dataclass
class ParsedDocument:
    file_type: str
    text_blocks: list[str] = field(default_factory=list)
    records: list[dict[str, Any]] = field(default_factory=list)
    preview_text: str = ""
    warnings: list[str] = field(default_factory=list)
    extraction_method: str = "TEXT"


def _clean_dataframe_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    df = df.dropna(how="all")
    records: list[dict[str, Any]] = []
    for _, row in df.iterrows():
        cleaned: dict[str, Any] = {}
        for col in df.columns:
            val = row[col]
            if pd.isna(val):
                cleaned[str(col).strip()] = ""
            else:
                cleaned[str(col).strip()] = str(val).strip()
        if any(v for v in cleaned.values()):
            records.append(cleaned)
    return records


def _row_to_text(row: dict[str, Any]) -> str:
    parts = [f"{k}: {v}" for k, v in row.items() if v]
    return " | ".join(parts)


def _decode_text_bytes(raw_bytes: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("utf-8", errors="replace")


def _configure_tesseract() -> bool:
    cmd = getattr(settings, "TESSERACT_CMD", "").strip()
    if cmd and Path(cmd).exists():
        pytesseract.pytesseract.tesseract_cmd = cmd
        return True
    found = shutil.which("tesseract")
    if found:
        pytesseract.pytesseract.tesseract_cmd = found
        return True
    return False


def parse_document(file_path: str | Path, file_type: str) -> ParsedDocument:
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Stored source file not found: {path}")

    if file_type == UploadedFile.FileType.CSV:
        raw = _decode_text_bytes(path.read_bytes())
        df = pd.read_csv(io.StringIO(raw), dtype=str, keep_default_na=True)
        records = _clean_dataframe_records(df)
        blocks = [_row_to_text(r) for r in records]
        preview = "\n".join(blocks[:15])[:2000]
        return ParsedDocument(
            file_type=file_type,
            text_blocks=blocks,
            records=records,
            preview_text=preview,
            extraction_method="PANDAS",
        )

    if file_type in (UploadedFile.FileType.XLSX, UploadedFile.FileType.XLS):
        engine = "openpyxl" if file_type == UploadedFile.FileType.XLSX else "xlrd"
        sheets = pd.read_excel(path, sheet_name=None, dtype=str, engine=engine)
        all_records: list[dict[str, Any]] = []
        blocks: list[str] = []
        for sheet_name, df in sheets.items():
            recs = _clean_dataframe_records(df)
            for rec in recs:
                rec["_sheet"] = str(sheet_name)
                all_records.append(rec)
                blocks.append(_row_to_text(rec))
        return ParsedDocument(
            file_type=file_type,
            text_blocks=blocks,
            records=all_records,
            preview_text="\n".join(blocks[:15])[:2000],
            extraction_method="PANDAS",
        )

    if file_type == UploadedFile.FileType.PDF:
        blocks: list[str] = []
        warnings: list[str] = []
        used_ocr = False
        tesseract_available = _configure_tesseract()
        with pymupdf.open(path) as doc:
            for page_idx, page in enumerate(doc, start=1):
                page_text = (page.get_text("text") or "").strip()
                if len(page_text) < 20:
                    if tesseract_available:
                        pix = page.get_pixmap(dpi=200)
                        img = Image.open(io.BytesIO(pix.tobytes("png")))
                        ocr_text = (pytesseract.image_to_string(img) or "").strip()
                        if ocr_text:
                            page_text = ocr_text
                            used_ocr = True
                    else:
                        warnings.append(
                            f"Page {page_idx} has minimal selectable text and Tesseract OCR binary is not installed."
                        )
                if page_text:
                    blocks.extend(
                        [chunk.strip() for chunk in page_text.split("\n\n") if chunk.strip()]
                    )
        preview = "\n\n".join(blocks)[:2000]
        return ParsedDocument(
            file_type=file_type,
            text_blocks=blocks,
            records=[],
            preview_text=preview,
            warnings=warnings,
            extraction_method="OCR" if used_ocr else "PYMUPDF",
        )

    if file_type == UploadedFile.FileType.DOCX:
        doc = Document(path)
        blocks: list[str] = []
        for para in doc.paragraphs:
            text = para.text.strip()
            if text:
                blocks.append(text)
        for table in doc.tables:
            headers = [cell.text.strip() for cell in table.rows[0].cells] if table.rows else []
            for row in table.rows[1:] if len(table.rows) > 1 else table.rows:
                vals = [cell.text.strip() for cell in row.cells]
                if any(vals):
                    if headers and len(headers) == len(vals):
                        blocks.append(" | ".join(f"{h}: {v}" for h, v in zip(headers, vals) if v))
                    else:
                        blocks.append(" | ".join(v for v in vals if v))
        return ParsedDocument(
            file_type=file_type,
            text_blocks=blocks,
            records=[],
            preview_text="\n".join(blocks)[:2000],
            extraction_method="DOCX",
        )

    # TXT or pasted TEXT
    text = _decode_text_bytes(path.read_bytes())
    blocks = [b.strip() for b in text.split("\n\n") if b.strip()]
    if len(blocks) == 1 and "\n" in blocks[0]:
        lines = [ln.strip() for ln in blocks[0].splitlines() if ln.strip()]
        if len(lines) > 1:
            blocks = lines
    return ParsedDocument(
        file_type=file_type,
        text_blocks=blocks,
        records=[],
        preview_text=text[:2000],
        extraction_method="TEXT",
    )
