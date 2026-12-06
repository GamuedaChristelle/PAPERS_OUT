
from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid4
from typing import Literal

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    UploadFile,
    File,
    Request
)

from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from PIL import Image

from database import get_db_connection
from dependencies import require_student, require_operator
from rate_limiter import limiter


router = APIRouter(
    prefix="/api/payments",
    tags=["Payments"]
)


RECEIPT_DIR = (
    Path(__file__).resolve().parent
    / "uploads"
    / "receipts"
)

RECEIPT_DIR.mkdir(
    parents=True,
    exist_ok=True
)

MAX_RECEIPT_SIZE = 5 * 1024 * 1024


class PaymentVerification(BaseModel):
    decision: Literal["Paid", "Rejected"]


class CashConfirmation(BaseModel):
    claim_pin: str = Field(pattern=r"^[0-9]{4}$")


# VALIDATE GCASH RECEIPT IMAGE

def validate_receipt(content):

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Receipt image is empty."
        )

    if len(content) > MAX_RECEIPT_SIZE:
        raise HTTPException(
            status_code=400,
            detail="Receipt image exceeds the 5 MB limit."
        )

    try:
        with Image.open(BytesIO(content)) as image:

            image_format = image.format

            if image_format not in ("JPEG", "PNG"):
                raise HTTPException(
                    status_code=400,
                    detail="Only JPEG and PNG receipts are allowed."
                )

            if image.width * image.height > 25000000:
                raise HTTPException(
                    status_code=400,
                    detail="Receipt image dimensions are too large."
                )

            image.verify()

            return (
                ".jpg" if image_format == "JPEG"
                else ".png"
            )

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Invalid or corrupted receipt image."
        )


# UPLOAD GCASH RECEIPT

@router.post("/{job_id}/receipt")
def upload_receipt(
    job_id: UUID,
    file: UploadFile = File(...),
    user: dict = Depends(require_student)
):

    content = file.file.read(
        MAX_RECEIPT_SIZE + 1
    )

    extension = validate_receipt(content)

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    receipt_path = None
    committed = False

    try:
        cursor.execute(
            """
            SELECT
                p.status,
                b.payment_status
            FROM print_jobs p
            JOIN billing_transactions b
                ON p.job_id = b.job_id
            WHERE p.job_id = %s
                AND p.owner_id = %s
                AND b.payment_method = 'GCash'
            FOR UPDATE
            """,
            (str(job_id), user["user_id"])
        )

        order = cursor.fetchone()

        if not order:
            raise HTTPException(
                status_code=404,
                detail="GCash order not found."
            )

        if order["payment_status"] == "Paid":
            raise HTTPException(
                status_code=409,
                detail="Order is already paid."
            )

        if (
            order["status"] is not None
            and order["payment_status"] != "Rejected"
        ):
            raise HTTPException(
                status_code=409,
                detail="Receipt is already awaiting verification."
            )

        receipt_path = RECEIPT_DIR / (
            f"{uuid4()}{extension}"
        )

        receipt_path.write_bytes(content)

        cursor.execute(
            """
            UPDATE billing_transactions
            SET
                receipt_image_path = %s,
                payment_status = 'Pending',
                verified_at = NULL
            WHERE job_id = %s
            """,
            (str(receipt_path), str(job_id))
        )

        cursor.execute(
            """
            UPDATE print_jobs
            SET status = 'Pending Verification'
            WHERE job_id = %s
            """,
            (str(job_id),)
        )

        connection.commit()
        committed = True

        return {
            "message": "Receipt submitted successfully!",
            "payment_status": "Pending",
            "order_status": "Pending Verification"
        }

    finally:
        try:
            if not committed:
                connection.rollback()

                if receipt_path is not None:
                    receipt_path.unlink(missing_ok=True)

        finally:
            cursor.close()
            connection.close()


# VIEW PENDING PAYMENTS

@router.get("/pending")
def get_pending_payments(
    user: dict = Depends(require_operator)
):

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                p.job_id,
                u.username,
                p.claim_pin,
                p.status,
                b.amount,
                b.payment_method,
                b.payment_status
            FROM print_jobs p
            JOIN users u
                ON p.owner_id = u.user_id
            JOIN billing_transactions b
                ON p.job_id = b.job_id
            WHERE b.payment_status = 'Pending'
                AND p.status IN (
                    'Pending Verification',
                    'Pending Cash'
                )
            ORDER BY p.created_at ASC
            """
        )

        return cursor.fetchall()

    finally:
        cursor.close()
        connection.close()


# VIEW GCASH RECEIPT

@router.get("/{job_id}/receipt")
def view_receipt(
    job_id: UUID,
    user: dict = Depends(require_operator)
):

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT receipt_image_path
            FROM billing_transactions
            WHERE job_id = %s
                AND payment_method = 'GCash'
            """,
            (str(job_id),)
        )

        receipt = cursor.fetchone()

        if not receipt or not receipt["receipt_image_path"]:
            raise HTTPException(
                status_code=404,
                detail="Receipt not found."
            )

        receipt_path = Path(
            receipt["receipt_image_path"]
        ).resolve()

        if (
            not receipt_path.is_relative_to(
                RECEIPT_DIR.resolve()
            )
            or not receipt_path.is_file()
        ):
            raise HTTPException(
                status_code=404,
                detail="Receipt file not found."
            )

        return FileResponse(receipt_path)

    finally:
        cursor.close()
        connection.close()


# APPROVE OR REJECT GCASH PAYMENT

@router.post("/{job_id}/verify")
def verify_payment(
    job_id: UUID,
    payload: PaymentVerification,
    user: dict = Depends(require_operator)
):

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                p.status,
                b.payment_status,
                b.receipt_image_path
            FROM print_jobs p
            JOIN billing_transactions b
                ON p.job_id = b.job_id
            WHERE p.job_id = %s
                AND b.payment_method = 'GCash'
            FOR UPDATE
            """,
            (str(job_id),)
        )

        order = cursor.fetchone()

        if not order:
            raise HTTPException(
                status_code=404,
                detail="GCash order not found."
            )

        if (
            order["status"] != "Pending Verification"
            or order["payment_status"] != "Pending"
            or not order["receipt_image_path"]
        ):
            raise HTTPException(
                status_code=409,
                detail="Order is not awaiting payment verification."
            )

        if payload.decision == "Paid":

            cursor.execute(
                """
                UPDATE billing_transactions
                SET
                    payment_status = 'Paid',
                    verified_at = NOW()
                WHERE job_id = %s
                """,
                (str(job_id),)
            )

            cursor.execute(
                """
                UPDATE print_jobs
                SET
                    status = 'Queued',
                    queued_at = NOW(6)
                WHERE job_id = %s
                """,
                (str(job_id),)
            )

            new_status = "Queued"

        else:

            cursor.execute(
                """
                UPDATE billing_transactions
                SET
                    payment_status = 'Rejected',
                    verified_at = NULL
                WHERE job_id = %s
                """,
                (str(job_id),)
            )

            cursor.execute(
                """
                UPDATE print_jobs
                SET status = NULL
                WHERE job_id = %s
                """,
                (str(job_id),)
            )

            new_status = "Awaiting New Receipt"

        connection.commit()

        return {
            "message": "Payment verification completed.",
            "payment_status": payload.decision,
            "order_status": new_status
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()


# CONFIRM CASH PAYMENT

@router.post("/cash/confirm")
@limiter.limit("5/minute")
def confirm_cash_payment(
    request: Request,
    payload: CashConfirmation,
    user: dict = Depends(require_operator)
):

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                p.job_id,
                b.amount
            FROM print_jobs p
            JOIN billing_transactions b
                ON p.job_id = b.job_id
            WHERE p.active_pin = %s
                AND p.status = 'Pending Cash'
                AND b.payment_method = 'Cash'
                AND b.payment_status = 'Pending'
            FOR UPDATE
            """,
            (payload.claim_pin,)
        )

        order = cursor.fetchone()

        if not order:
            raise HTTPException(
                status_code=404,
                detail="Pending cash order not found."
            )

        cursor.execute(
            """
            UPDATE billing_transactions
            SET
                payment_status = 'Paid',
                verified_at = NOW()
            WHERE job_id = %s
            """,
            (order["job_id"],)
        )

        cursor.execute(
            """
            UPDATE print_jobs
            SET
                status = 'Queued',
                queued_at = NOW(6)
            WHERE job_id = %s
            """,
            (order["job_id"],)
        )

        connection.commit()

        return {
            "message": "Cash payment confirmed!",
            "job_id": order["job_id"],
            "amount": float(order["amount"]),
            "payment_status": "Paid",
            "order_status": "Queued"
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()
