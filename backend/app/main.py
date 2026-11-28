from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.authentication.router import router as auth_router
from app.departments.router import router as departments_router
from app.users.router import router as users_router

app = FastAPI(title="UMURAGE Prototype", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/api")
app.include_router(users_router, prefix="/api")
app.include_router(departments_router, prefix="/api")


@app.get("/health")
async def health():
    return {"status": "ok"}
