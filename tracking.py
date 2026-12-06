
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from database import get_db_connection
from dependencies import require_student


router = APIRouter(
    prefix="/api/tracking",
    tags=["Student Tracking"]
)


ORDER_FIELDS = """
    p.job_id,
    p.claim_pin,
    p.job_type,
    p.page_count,
    p.paper_size,
    p.is_color,
    p.page_range,
    p.calculated_cost,
    p.express_fee,
    p.status,
    p.created_at,
    p.queued_at,
    p.completed_at,
    b.payment_method,
    b.payment_status,
    b.amount
"""


def format_order(order):
    if order["status"] is None:
        if order["payment_status"] == "Rejected":
            order["status"] = "Awaiting New Receipt"
        else:
            order["status"] = "Awaiting GCash Receipt"

    order["print_color"] = (
        "Colored" if order["is_color"]
        else "Black & White"
    )

    order["service_type"] = (
        "Express" if order["job_type"] == "Rush"
        else "Regular"
    )

    return order


# VIEW STUDENT'S ACTIVE ORDERS

@router.get("/active")
def get_active_orders(
    user: dict = Depends(require_student)
):

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            f"""
            SELECT {ORDER_FIELDS}
            FROM print_jobs p
            JOIN billing_transactions b
                ON p.job_id = b.job_id
            WHERE p.owner_id = %s
                AND (
                    p.status IS NULL
                    OR p.status != 'Completed'
                )
            ORDER BY p.created_at DESC
            """,
            (user["user_id"],)
        )

        orders = [
            format_order(order)
            for order in cursor.fetchall()
        ]

        return {
            "total_active_orders": len(orders),
            "orders": orders
        }

    finally:
        cursor.close()
        connection.close()


# VIEW COMPLETED ORDER HISTORY

@router.get("/history")
def get_order_history(
    user: dict = Depends(require_student)
):

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            f"""
            SELECT {ORDER_FIELDS}
            FROM print_jobs p
            JOIN billing_transactions b
                ON p.job_id = b.job_id
            WHERE p.owner_id = %s
                AND p.status = 'Completed'
            ORDER BY p.completed_at DESC
            """,
            (user["user_id"],)
        )

        orders = [
            format_order(order)
            for order in cursor.fetchall()
        ]

        return {
            "total_completed_orders": len(orders),
            "orders": orders
        }

    finally:
        cursor.close()
        connection.close()


# VIEW ANONYMOUS QUEUE SUMMARY

@router.get("/queue-summary")
def get_queue_summary(
    user: dict = Depends(require_student)
):

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                COUNT(*) AS total_active,
                COALESCE(SUM(
                    p.status = 'Queued'
                ), 0) AS waiting_orders,
                COALESCE(SUM(
                    p.status = 'Printing In Progress'
                ), 0) AS currently_printing,
                COALESCE(SUM(
                    p.status = 'Queued'
                    AND p.job_type = 'Rush'
                ), 0) AS waiting_express,
                COALESCE(SUM(
                    p.status = 'Queued'
                    AND p.job_type = 'Standard'
                ), 0) AS waiting_regular
            FROM print_jobs p
            JOIN billing_transactions b
                ON p.job_id = b.job_id
            WHERE b.payment_status = 'Paid'
                AND p.status IN (
                    'Queued',
                    'Printing In Progress'
                )
            """
        )

        return cursor.fetchone()

    finally:
        cursor.close()
        connection.close()


# TRACK A SPECIFIC STUDENT ORDER

@router.get("/{job_id}")
def track_order(
    job_id: UUID,
    user: dict = Depends(require_student)
):

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            f"""
            SELECT {ORDER_FIELDS}
            FROM print_jobs p
            JOIN billing_transactions b
                ON p.job_id = b.job_id
            WHERE p.job_id = %s
                AND p.owner_id = %s
            """,
            (str(job_id), user["user_id"])
        )

        order = cursor.fetchone()

        if not order:
            raise HTTPException(
                status_code=404,
                detail="Order not found."
            )

        order = format_order(order)

        queue_position = None
        orders_ahead = None

        if order["status"] in (
            "Queued",
            "Printing In Progress"
        ):
            cursor.execute(
                """
                SELECT p.job_id
                FROM print_jobs p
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

            queue = cursor.fetchall()

            for position, item in enumerate(
                queue, start=1
            ):
                if item["job_id"] == str(job_id):
                    queue_position = position
                    orders_ahead = position - 1
                    break

        return {
            "order": order,
            "queue_position": queue_position,
            "orders_ahead": orders_ahead
        }

    finally:
        cursor.close()
        connection.close()
