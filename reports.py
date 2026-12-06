
from datetime import datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends

from database import get_db_connection
from dependencies import require_operator


router = APIRouter(
    prefix="/api/reports",
    tags=["Operator Dashboard and Reports"]
)


# OPERATOR DASHBOARD

@router.get("/dashboard")
def get_operator_dashboard(
    user: dict = Depends(require_operator)
):

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                COUNT(*) AS total_orders,

                COALESCE(SUM(
                    p.status = 'Pending Verification'
                ), 0) AS pending_verification,

                COALESCE(SUM(
                    p.status = 'Pending Cash'
                ), 0) AS pending_cash,

                COALESCE(SUM(
                    p.status = 'Queued'
                    AND b.payment_status = 'Paid'
                ), 0) AS queued_orders,

                COALESCE(SUM(
                    p.status = 'Printing In Progress'
                ), 0) AS printing_orders,

                COALESCE(SUM(
                    p.status = 'Ready for Pickup'
                ), 0) AS ready_for_pickup,

                COALESCE(SUM(
                    p.status = 'Completed'
                ), 0) AS completed_orders,

                COALESCE(SUM(
                    b.payment_status = 'Rejected'
                ), 0) AS rejected_payments,

                COALESCE(SUM(
                    CASE
                        WHEN b.payment_status = 'Paid'
                        THEN b.amount
                        ELSE 0
                    END
                ), 0) AS total_revenue

            FROM print_jobs p
            JOIN billing_transactions b
                ON p.job_id = b.job_id
            """
        )

        summary = cursor.fetchone()

        cursor.execute(
            """
            SELECT COUNT(*) AS total_students
            FROM users
            WHERE role = 'Student'
            """
        )

        summary["total_students"] = (
            cursor.fetchone()["total_students"]
        )

        return {
            "message": "Dashboard loaded successfully!",
            "summary": summary
        }

    finally:
        cursor.close()
        connection.close()


# DAILY AND WEEKLY SALES REPORTS

@router.get("/sales")
def get_sales_report(
    period: Literal["daily", "weekly"] = "daily",
    user: dict = Depends(require_operator)
):

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        # Use Philippine calendar dates
        cursor.execute(
            "SET time_zone = '+08:00'"
        )

        cursor.execute(
            "SELECT CURRENT_DATE() AS today"
        )

        today = cursor.fetchone()["today"]

        if period == "daily":
            start_date = today
            end_date = today + timedelta(days=1)

        else:
            start_date = today - timedelta(
                days=today.weekday()
            )

            end_date = start_date + timedelta(days=7)

        cursor.execute(
            """
            SELECT
                COUNT(*) AS paid_orders,

                COALESCE(SUM(
                    b.amount
                ), 0) AS gross_revenue,

                COALESCE(SUM(
                    CASE
                        WHEN b.payment_method = 'GCash'
                        THEN b.amount
                        ELSE 0
                    END
                ), 0) AS gcash_revenue,

                COALESCE(SUM(
                    CASE
                        WHEN b.payment_method = 'Cash'
                        THEN b.amount
                        ELSE 0
                    END
                ), 0) AS cash_revenue,

                COALESCE(SUM(
                    p.express_fee
                ), 0) AS express_fee_revenue,

                COALESCE(SUM(
                    p.job_type = 'Rush'
                ), 0) AS express_orders,

                COALESCE(SUM(
                    p.job_type = 'Standard'
                ), 0) AS regular_orders,

                COALESCE(SUM(
                    p.page_count
                ), 0) AS total_ordered_pages,

                COALESCE(SUM(
                    CASE
                        WHEN p.is_color = TRUE
                        THEN p.page_count
                        ELSE 0
                    END
                ), 0) AS colored_pages,

                COALESCE(SUM(
                    CASE
                        WHEN p.is_color = FALSE
                        THEN p.page_count
                        ELSE 0
                    END
                ), 0) AS black_and_white_pages

            FROM billing_transactions b
            JOIN print_jobs p
                ON b.job_id = p.job_id

            WHERE b.payment_status = 'Paid'
                AND b.verified_at >= %s
                AND b.verified_at < %s
            """,
            (start_date, end_date)
        )

        sales = cursor.fetchone()

        cursor.execute(
            """
            SELECT
                COUNT(*) AS completed_orders,

                COALESCE(SUM(
                    page_count
                ), 0) AS completed_pages

            FROM print_jobs
            WHERE status = 'Completed'
                AND completed_at >= %s
                AND completed_at < %s
            """,
            (start_date, end_date)
        )

        completion = cursor.fetchone()

        cursor.execute(
            """
            SELECT
                DATE(b.verified_at) AS sale_date,
                COUNT(*) AS paid_orders,
                SUM(b.amount) AS revenue

            FROM billing_transactions b

            WHERE b.payment_status = 'Paid'
                AND b.verified_at >= %s
                AND b.verified_at < %s

            GROUP BY DATE(b.verified_at)
            ORDER BY sale_date ASC
            """,
            (start_date, end_date)
        )

        daily_breakdown = cursor.fetchall()

        return {
            "message": "Sales report generated successfully!",
            "period": period,
            "start_date": start_date,
            "end_date": end_date - timedelta(days=1),
            "currency": "PHP",
            "sales": sales,
            "completion": completion,
            "daily_breakdown": daily_breakdown
        }

    finally:
        cursor.close()
        connection.close()


# OPERATOR VIEW OF ALL ORDERS

@router.get("/orders")
def get_all_orders(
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
                b.amount,
                b.verified_at

            FROM print_jobs p
            JOIN users u
                ON p.owner_id = u.user_id
            JOIN billing_transactions b
                ON p.job_id = b.job_id

            ORDER BY p.created_at DESC
            """
        )

        orders = cursor.fetchall()

        for order in orders:
            if order["status"] is None:
                if order["payment_status"] == "Rejected":
                    order["status"] = "Awaiting New Receipt"
                else:
                    order["status"] = "Awaiting GCash Receipt"

            order["service_type"] = (
                "Express"
                if order["job_type"] == "Rush"
                else "Regular"
            )

            order["print_color"] = (
                "Colored"
                if order["is_color"]
                else "Black & White"
            )

        return {
            "total_orders": len(orders),
            "orders": orders
        }

    finally:
        cursor.close()
        connection.close()
