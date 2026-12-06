
from typing import Literal
from pydantic import BaseModel, Field
from fastapi import HTTPException
from pricing import StandardPrintJob, RushPrintJob


class PrintSpecifications(BaseModel):
    paper_size: Literal["Letter", "A4", "Legal"]
    is_color: bool = False
    job_type: Literal["Standard", "Rush"] = "Standard"
    page_range: str = Field(default="all", max_length=255)


def get_selected_pages(page_range, total_pages):

    page_range = page_range.strip().lower()

    if page_range == "all":
        return list(range(1, total_pages + 1))

    selected = set()

    try:
        for part in page_range.split(","):
            part = part.strip()

            if "-" in part:
                start, end = map(int, part.split("-"))

                if start < 1 or end > total_pages or start > end:
                    raise ValueError()

                selected.update(range(start, end + 1))

            else:
                page = int(part)

                if page < 1 or page > total_pages:
                    raise ValueError()

                selected.add(page)

        if not selected:
            raise ValueError()

        return sorted(selected)

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid page range."
        )


def calculate_quotation(specs, total_pages):

    selected_pages = get_selected_pages(
        specs.page_range,
        total_pages
    )

    page_count = len(selected_pages)

    job_class = (
        RushPrintJob
        if specs.job_type == "Rush"
        else StandardPrintJob
    )

    job = job_class(
        page_count,
        specs.paper_size,
        specs.is_color
    )

    subtotal = job.calculate_subtotal()
    total = job.calculate_cost()

    return {
        "paper_size": specs.paper_size,
        "print_color": "Colored" if specs.is_color else "Black & White",
        "job_type": specs.job_type,
        "document_pages": total_pages,
        "selected_pages": selected_pages,
        "page_count": page_count,
        "price_per_page": float(job.get_rate()),
        "subtotal": float(subtotal),
        "express_fee": float(total - subtotal),
        "total_amount": float(total)
    }
