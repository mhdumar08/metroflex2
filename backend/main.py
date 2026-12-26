
from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from database import engine

app = FastAPI(
    title="MetroFlex API",
    description="Intelligent Flexible Metro Ticketing System",
    version="1.0.0"
)

@app.get("/")
def home():
    return {
        "project": "MetroFlex",
        "message": "Welcome to MetroFlex API",
        "status": "running"
    }

@app.get("/health")
def health_check():
    return {"status": "healthy"}

@app.get("/health/database")
def database_health():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "database": "metroflex",
            "status": "connected"
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed"
        )

from fares_api import router as fares_router

app.include_router(fares_router)

from auth_api import router as auth_router

app.include_router(auth_router)

from tickets_api import router as tickets_router

app.include_router(tickets_router)

from gates_api import router as gates_router

app.include_router(gates_router)

from modifications_api import router as modifications_router

app.include_router(modifications_router)

from payments_api import router as payments_router
app.include_router(payments_router)

from admin_api import router as admin_router

app.include_router(admin_router)

from network_api import router as network_router

app.include_router(network_router)

from notifications_api import router as notifications_router
from receipts_api import router as receipts_router

app.include_router(notifications_router)
app.include_router(receipts_router)

from security_middleware import install_security
from security_api import router as security_router

app.include_router(security_router)
install_security(app)

# Optional exact-origin CORS and fail-fast deployment configuration.
from deployment_config import configure_deployment
configure_deployment(app)
