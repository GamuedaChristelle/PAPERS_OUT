
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from rate_limiter import limiter
from users import router as users_router
from print_jobs import router as print_jobs_router
from orders import router as orders_router
from payments import router as payments_router
from queue_manager import router as queue_router
from claims import router as claims_router
from tracking import router as tracking_router
from reports import router as reports_router
from records_api import router as records_router


BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"


app = FastAPI(
    title="PAPER'S OUT",
    description="Programmed Academic Printing & Express Request System: Online Upload & Tracking",
    version="1.0.0"
)


# SECURITY CONFIGURATION

app.state.limiter = limiter

app.add_exception_handler(
    RateLimitExceeded,
    _rate_limit_exceeded_handler
)


# BACKEND API ROUTES

app.include_router(users_router)
app.include_router(print_jobs_router)
app.include_router(orders_router)
app.include_router(payments_router)
app.include_router(queue_router)
app.include_router(claims_router)
app.include_router(tracking_router)
app.include_router(reports_router)
app.include_router(records_router)


# FRONTEND STATIC FILES

app.mount(
    "/static",
    StaticFiles(directory=str(STATIC_DIR)),
    name="static"
)


# BACKEND HEALTH CHECK

@app.get("/api/health")
def health_check():
    return {
        "message": "Welcome to PAPER'S OUT!",
        "status": "Backend is running successfully."
    }


# FRONTEND PAGES

@app.get("/", include_in_schema=False)
def home():
    return FileResponse(TEMPLATES_DIR / "login.html")


@app.get("/login", include_in_schema=False)
def login_page():
    return FileResponse(TEMPLATES_DIR / "login.html")


@app.get("/register", include_in_schema=False)
def register_page():
    return FileResponse(TEMPLATES_DIR / "register.html")


@app.get("/student", include_in_schema=False)
def student_page():
    return FileResponse(TEMPLATES_DIR / "student.html")


@app.get("/operator", include_in_schema=False)
def operator_page():
    return FileResponse(TEMPLATES_DIR / "operator.html")
