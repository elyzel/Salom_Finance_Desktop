from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.core.config import ALLOWED_ORIGIN, SECRET_KEY

if len(SECRET_KEY) < 32:
    raise RuntimeError("Configure SALOM_SECRET_KEY com ao menos 32 caracteres em .env antes de iniciar.")

app = FastAPI(title="Salom Finance API", version="0.1.0", docs_url="/api/docs")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[ALLOWED_ORIGIN],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
)
app.include_router(router)
