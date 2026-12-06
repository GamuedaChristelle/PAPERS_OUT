
import secrets

from uuid import UUID, uuid4
from typing import Literal
from decimal import Decimal
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from mysql.connector import IntegrityError

from database import get_db_connection
from dependencies import require_student
from pdf_validator import validate_pdf
from print_specs import PrintSpecifications, calculate_quotation


router = APIRouter(
    prefix="/api/orders",
    tags=["Orders"]
)

UPLOAD_DIR = (
    Path(__file__).resolve().parent
    / "uploads"
    / "documents"
)


class OrderConfirmation(PrintSpecifications):
    document_id: UUID
    payment_method: Literal["GCash", "Cash"]


def generate_claim_pin():
    return str(secrets.randbelow(9000) + 1000)


@router.post("/confirm", status_code=201)
def confirm_order(
    order: OrderConfirmation,
    user: dict = Depends(require_student)
):

    document_id = str(order.document_id)
    owner_id = user["user_id"]

    file_path = (
        UPLOAD_DIR
        / owner_id
        / f"{document_id}.pdf"
    )

    if not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )

    metadata = validate_pdf(
        file_path.name,
        file_path.read_bytes()
    )

    quotation = calculate_quotation(
        order,
        metadata["page_count"]
    )

    total_amount = Decimal(
        str(quotation["total_amount"])
    )

    express_fee = Decimal(
        str(quotation["express_fee"])
    )

    initial_status = (
        "Pending Cash"
        if order.payment_method == "Cash"
        else None
    )

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:

        for attempt in range(20):

            cursor.execute(
                """
                SELECT job_id
                FROM print_jobs
                WHERE job_id = %s
                """,
                (document_id,)
            )

            if cursor.fetchone():
                raise HTTPException(
                    status_code=409,
                    detail="This document has already been submitted."
                )

            claim_pin = generate_claim_pin()

            try:

                cursor.execute(
                    """
                    INSERT INTO print_jobs (
                        job_id,
                        owner_id,
                        job_type,
                        page_count,
                        is_color,
                        paper_size,
                        page_range,
                        file_path,
                        calculated_cost,
                        express_fee,
                        claim_pin,
                        status
                    )
                    VALUES (
                        %s, %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s
                    )
                    """,
                    (
                        document_id,
                        owner_id,
                        order.job_type,
                        quotation["page_count"],
                        order.is_color,
                        order.paper_size,
                        order.page_range,
                        str(file_path),
                        total_amount,
                        express_fee,
                        claim_pin,
                        initial_status
                    )
                )

                cursor.execute(
                    """
                    INSERT INTO billing_transactions (
                        transaction_id,
                        job_id,
                        amount,
                        payment_method,
                        payment_status
                    )
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        str(uuid4()),
                        document_id,
                        total_amount,
                        order.payment_method,
                        "Pending"
                    )
                )

                connection.commit()

                return {
                    "message": "Order confirmed successfully!",
                    "job_id": document_id,
                    "claim_pin": claim_pin,
                    "payment_method": order.payment_method,
                    "payment_status": "Pending",
                    "order_status": (
                        initial_status
                        or "Awaiting GCash Receipt"
                    ),
                    "quotation": quotation
                }

            except IntegrityError as error:

                connection.rollback()

                if error.errno != 1062:
                    raise

        raise HTTPException(
            status_code=503,
            detail="Unable to generate a unique claim PIN. Please try again."
        )

    finally:
        cursor.close()
        connection.close()
