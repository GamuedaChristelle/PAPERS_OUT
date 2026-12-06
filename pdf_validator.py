
from io import BytesIO
from pypdf import PdfReader
from fastapi import HTTPException

MAX_FILE_SIZE = 20 * 1024 * 1024


def validate_pdf(filename: str, content: bytes):

    if not filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed."
        )

    if not content:
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is empty."
        )

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail="PDF file must not exceed 20 MB."
        )

    if not content.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=400,
            detail="Invalid PDF file format."
        )

    try:
        reader = PdfReader(BytesIO(content), strict=True)

        if reader.is_encrypted:
            raise HTTPException(
                status_code=400,
                detail="Password-protected PDFs are not allowed."
            )

        page_count = len(reader.pages)

        if page_count == 0:
            raise HTTPException(
                status_code=400,
                detail="PDF must contain at least one page."
            )

        for page in reader.pages:
            page.get_contents()

        return {
            "filename": filename,
            "page_count": page_count,
            "file_size": len(content)
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=400,
            detail="The PDF file is corrupted or unreadable."
        )
