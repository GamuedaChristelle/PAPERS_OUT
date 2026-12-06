
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from database import get_db_connection
from dependencies import require_operator


router = APIRouter(
    prefix="/api/queue",
    tags=["Printing Queue"]
)

DOCUMENT_DIR = (
    Path(__file__).resolve().parent
    / "uploads"
    / "documents"
)


# VIEW ACTIVE PRINTING QUEUE

@router.get("/")
def get_printing_queue(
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
                p.job_type,
                p.page_count,
                p.paper_size,
                p.is_color,
                p.page_range,
                p.calculated_cost,
                p.status,
                p.queued_at,
                b.payment_status
            FROM print_jobs p
            JOIN users u
                ON p.owner_id = u.user_id
            JOIN billing_transactions b
                ON p.job_id = b.job_id
            WHERE b.payment_status = 'Paid'
                AND p.status IN (
                    'Queued',
                    'Printing In Progress'
                )
            ORDER BY
                CASE
                    WHEN p.status = 'Printing In Progress'
                    THEN 0 ELSE 1
                END,
                CASE
                    WHEN p.job_type = 'Rush'
                    THEN 0 ELSE 1
                END,
                p.queued_at ASC,
                p.job_id ASC
            """
        )

        orders = cursor.fetchall()

        for position, order in enumerate(orders, start=1):
            order["queue_position"] = position

        return {
            "total_orders": len(orders),
            "orders": orders
        }

    finally:
        cursor.close()
        connection.close()


# START NEXT PRINTING JOB

@router.post("/next")
def start_next_order(
    user: dict = Depends(require_operator)
):

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    lock_acquired = False

    try:
        cursor.execute(
            "SELECT GET_LOCK('papers_out_printing_queue', 5) AS acquired"
        )

        lock_acquired = cursor.fetchone()["acquired"] == 1

        if not lock_acquired:
            raise HTTPException(
                status_code=503,
                detail="Queue is busy. Please try again."
            )

        connection.start_transaction()

        cursor.execute(
            """
            SELECT job_id
            FROM print_jobs
            WHERE status = 'Printing In Progress'
            LIMIT 1
            FOR UPDATE
            """
        )

        if cursor.fetchone():
            raise HTTPException(
                status_code=409,
                detail="A printing job is already in progress."
            )

        cursor.execute(
            """
            SELECT
                p.job_id,
                p.claim_pin,
                p.job_type,
                p.page_count,
                p.paper_size,
                p.is_color,
                p.page_range
            FROM print_jobs p
            JOIN billing_transactions b
                ON p.job_id = b.job_id
            WHERE p.status = 'Queued'
                AND b.payment_status = 'Paid'
            ORDER BY
                CASE
                    WHEN p.job_type = 'Rush'
                    THEN 0 ELSE 1
                END,
                p.queued_at ASC,
                p.job_id ASC
            LIMIT 1
            FOR UPDATE
            """
        )

        order = cursor.fetchone()

        if not order:
            raise HTTPException(
                status_code=404,
                detail="No paid orders in the printing queue."
            )

        cursor.execute(
            """
            UPDATE print_jobs
            SET status = 'Printing In Progress'
            WHERE job_id = %s
            """,
            (order["job_id"],)
        )

        connection.commit()

        return {
            "message": "Next printing job started!",
            **order,
            "order_status": "Printing In Progress"
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        try:
            if lock_acquired:
                cursor.execute(
                    "SELECT RELEASE_LOCK('papers_out_printing_queue')"
                )
                cursor.fetchone()
        finally:
            cursor.close()
            connection.close()


# DOWNLOAD PDF FOR PRINTING

@router.get("/{job_id}/download")
def download_document(
    job_id: UUID,
    user: dict = Depends(require_operator)
):

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT p.file_path, p.claim_pin
            FROM print_jobs p
            JOIN billing_transactions b
                ON p.job_id = b.job_id
            WHERE p.job_id = %s
                AND b.payment_status = 'Paid'
                AND p.status = 'Printing In Progress'
            """,
            (str(job_id),)
        )

        order = cursor.fetchone()

        if not order:
            raise HTTPException(
                status_code=404,
                detail="Active printing document not found."
            )

        file_path = Path(order["file_path"]).resolve()

        if (
            not file_path.is_relative_to(DOCUMENT_DIR.resolve())
            or not file_path.is_file()
        ):
            raise HTTPException(
                status_code=404,
                detail="PDF file not found."
            )

        return FileResponse(
            path=file_path,
            media_type="application/pdf",
            filename=f"Print-{order['claim_pin']}.pdf"
        )

    finally:
        cursor.close()
        connection.close()


# MARK ORDER AS READY FOR PICKUP

@router.post("/{job_id}/ready")
def mark_ready_for_pickup(
    job_id: UUID,
    user: dict = Depends(require_operator)
):

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT p.status, b.payment_status
            FROM print_jobs p
            JOIN billing_transactions b
                ON p.job_id = b.job_id
            WHERE p.job_id = %s
            FOR UPDATE
            """,
            (str(job_id),)
        )

        order = cursor.fetchone()

        if not order:
            raise HTTPException(
                status_code=404,
                detail="Order not found."
            )

        if (
            order["status"] != "Printing In Progress"
            or order["payment_status"] != "Paid"
        ):
            raise HTTPException(
                status_code=409,
                detail="Only paid orders currently printing can be marked ready."
            )

        cursor.execute(
            """
            UPDATE print_jobs
            SET status = 'Ready for Pickup'
            WHERE job_id = %s
            """,
            (str(job_id),)
        )

        connection.commit()

        return {
            "message": "Order is ready for pickup!",
            "job_id": str(job_id),
            "order_status": "Ready for Pickup"
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()
