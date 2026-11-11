from __future__ import annotations

import io
import re
from functools import lru_cache
from pathlib import PurePath

from fastapi import HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_PDF_PAGES = 6
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".png", ".jpg", ".jpeg", ".webp", ".bmp"}


@lru_cache(maxsize=1)
def _ocr_engine():
    try:
        from rapidocr import RapidOCR
    except ImportError as exc:
        raise RuntimeError("OCR 依赖未安装，请执行 pip install -r requirements.txt") from exc
    return RapidOCR()


def _validate_file(filename: str, content: bytes) -> str:
    suffix = PurePath(filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail="仅支持 PDF、DOCX、PNG、JPG、WEBP 和 BMP 文件")
    if not content:
        raise HTTPException(status_code=400, detail="上传文件为空")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="文件不能超过 10 MB")
    signatures = {".pdf": content.startswith(b"%PDF-"), ".png": content.startswith(b"\x89PNG\r\n\x1a\n"), ".jpg": content.startswith(b"\xff\xd8\xff"), ".jpeg": content.startswith(b"\xff\xd8\xff"), ".webp": content.startswith(b"RIFF") and content[8:12] == b"WEBP", ".bmp": content.startswith(b"BM"), ".docx": content.startswith(b"PK\x03\x04")}
    if not signatures[suffix]:
        raise HTTPException(status_code=415, detail="文件内容与扩展名不匹配")
    return suffix


def _ocr_image(image_bytes: bytes) -> tuple[str, float]:
    try:
        import cv2
        import numpy as np
    except ImportError as exc:
        raise RuntimeError("OCR 依赖未安装，请执行 pip install -r requirements.txt") from exc
    image = cv2.imdecode(np.frombuffer(image_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise HTTPException(status_code=400, detail="无法读取图片，请更换清晰的图片")
    h, w = image.shape[:2]
    if w * h > 24_000_000:
        ratio = (24_000_000 / (w * h)) ** 0.5
        image = cv2.resize(image, (int(w * ratio), int(h * ratio)))
    result = _ocr_engine()(image)
    texts = [str(value).strip() for value in (result.txts or []) if str(value).strip()]
    scores = list(result.scores or [])
    confidence = sum(float(value) for value in scores) / len(scores) if scores else 0.0
    return "\n".join(texts), round(confidence, 4)


def _parse_docx(content: bytes) -> str:
    try:
        from docx import Document
        document = Document(io.BytesIO(content))
    except ImportError as exc:
        raise RuntimeError("DOCX 解析依赖未安装，请执行 pip install -r requirements.txt") from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail="DOCX 文件损坏或格式不受支持") from exc
    lines = [p.text.strip() for p in document.paragraphs if p.text.strip()]
    for table in document.tables:
        for row in table.rows:
            values = [re.sub(r"\s+", " ", cell.text).strip() for cell in row.cells]
            if any(values):
                lines.append(" | ".join(value for value in values if value))
    return "\n".join(lines)


def _parse_pdf(content: bytes) -> tuple[str, float, str]:
    try:
        import pymupdf
        document = pymupdf.open(stream=content, filetype="pdf")
    except ImportError as exc:
        raise RuntimeError("PDF 解析依赖未安装，请执行 pip install -r requirements.txt") from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail="PDF 文件损坏或无法读取") from exc
    if document.page_count > MAX_PDF_PAGES:
        raise HTTPException(status_code=413, detail=f"PDF 最多支持 {MAX_PDF_PAGES} 页")
    text = "\n".join(page.get_text("text").strip() for page in document).strip()
    if len(re.sub(r"\s", "", text)) >= 40:
        return text, 1.0, "pdf-text"
    pages, confidences = [], []
    for page in document:
        pixmap = page.get_pixmap(dpi=180, alpha=False)
        page_text, confidence = _ocr_image(pixmap.tobytes("png"))
        if page_text:
            pages.append(page_text)
        if confidence:
            confidences.append(confidence)
    average = sum(confidences) / len(confidences) if confidences else 0.0
    return "\n".join(pages), round(average, 4), "pdf-ocr"


async def parse_resume_upload(upload: UploadFile) -> dict:
    filename = upload.filename or "resume"
    content = await upload.read(MAX_UPLOAD_BYTES + 1)
    await upload.close()
    return await run_in_threadpool(_parse_content, filename, content)


def _parse_content(filename: str, content: bytes) -> dict:
    suffix = _validate_file(filename, content)
    if suffix == ".docx":
        text, source, confidence = _parse_docx(content), "docx-text", 1.0
    elif suffix == ".pdf":
        text, confidence, source = _parse_pdf(content)
    else:
        text, confidence, source = (*_ocr_image(content), "image-ocr")
    if len(text.strip()) < 10:
        raise HTTPException(status_code=422, detail="未识别到足够的简历文字，请上传更清晰的文件或手动粘贴文本")
    return {"filename": filename, "text": text[:30000], "source": source, "confidence": confidence, "truncated": len(text) > 30000, "stored": False, "message": "解析完成，请先检查并修正识别文本，再开始匹配。"}
