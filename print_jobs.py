
from fastapi import APIRouter, UploadFile, File, Depends
from pathlib import Path
from uuid import uuid4
from dependencies import require_student
from pdf_validator import validate_pdf, MAX_FILE_SIZE

router = APIRouter(
    prefix="/api/print-jobs",
    tags=["Print Jobs"]
)

UPLOAD_DIR = Path(__file__).resolve().parent / "uploads" / "documents"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@router.post("/upload", status_code=201)
def upload_document(
    file: UploadFile = File(...),
    user: dict = Depends(require_student)
):
    content = file.file.read(MAX_FILE_SIZE + 1)

    metadata = validate_pdf(file.filename or "", content)

    document_id = str(uuid4())

    student_folder = UPLOAD_DIR / user["user_id"]
    student_folder.mkdir(parents=True, exist_ok=True)

    file_path = student_folder / f"{document_id}.pdf"

    file_path.write_bytes(content)

    return {
        "message": "PDF uploaded successfully!",
        "document_id": document_id,
        "filename": metadata["filename"],
        "page_count": metadata["page_count"],
        "file_size": metadata["file_size"],
        "owner_id": user["user_id"]
    }


from fastapi import HTTPException
from uuid import UUID
from print_specs import PrintSpecifications, calculate_quotation


@router.post("/{document_id}/quote")
def get_print_quotation(
    document_id: UUID,
    specs: PrintSpecifications,
    user: dict = Depends(require_student)
):

    file_path = (
        UPLOAD_DIR
        / user["user_id"]
        / f"{document_id}.pdf"
    )

    if not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )

    content = file_path.read_bytes()

    metadata = validate_pdf(
        file_path.name,
        content
    )

    quotation = calculate_quotation(
        specs,
        metadata["page_count"]
    )

    return {
        "message": "Quotation calculated successfully!",
        "document_id": str(document_id),
        **quotation
    }
