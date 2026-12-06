
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from database import get_db_connection
from dependencies import require_operator
from rate_limiter import limiter
from claim_rules import BusinessRuleViolation, validate_claim, validate_handover


router = APIRouter(
    prefix="/api/claims",
    tags=["Order Claims"]
)


class ClaimVerification(BaseModel):
    claim_pin: str = Field(pattern=r"^[0-9]{4}$")


class ClaimCompletion(ClaimVerification):
    job_id: UUID
    handover_confirmed: bool


# VERIFY CLAIM PIN

@router.post("/verify")
@limiter.limit("5/minute")
def verify_claim(
    request: Request,
    payload: ClaimVerification,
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
                p.status,
                b.amount,
                b.payment_method,
                b.payment_status
            FROM print_jobs p
            JOIN users u
                ON p.owner_id = u.user_id
            JOIN billing_transactions b
                ON p.job_id = b.job_id
            WHERE p.active_pin = %s
            """,
            (payload.claim_pin,)
        )

        order = cursor.fetchone()

        validate_claim(order)

        return {
            "message": "Claim PIN successfully verified!",
            "eligible_for_claim": True,
            "order": order
        }

    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except BusinessRuleViolation as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    finally:
        cursor.close()
        connection.close()


# CONFIRM HANDOVER AND COMPLETE ORDER

@router.post("/complete")
@limiter.limit("5/minute")
def complete_claim(
    request: Request,
    payload: ClaimCompletion,
    user: dict = Depends(require_operator)
):

    try:
        validate_handover(payload.handover_confirmed)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                p.job_id,
                p.status,
                b.payment_status
            FROM print_jobs p
            JOIN billing_transactions b
                ON p.job_id = b.job_id
            WHERE p.job_id = %s
                AND p.active_pin = %s
            FOR UPDATE
            """,
            (
                str(payload.job_id),
                payload.claim_pin
            )
        )

        order = cursor.fetchone()

        validate_claim(order)

        cursor.execute(
            """
            UPDATE print_jobs
            SET
                status = 'Completed',
                completed_at = NOW()
            WHERE job_id = %s
            """,
            (order["job_id"],)
        )

        connection.commit()

        return {
            "message": "Order successfully claimed!",
            "job_id": order["job_id"],
            "claim_pin": payload.claim_pin,
            "payment_status": "Paid",
            "order_status": "Completed"
        }

    except LookupError as exc:
        connection.rollback()
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except BusinessRuleViolation as exc:
        connection.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()
