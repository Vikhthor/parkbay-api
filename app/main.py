from fastapi import FastAPI, Query, Path, Depends, HTTPException, status
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, AfterValidator, Field
from pathlib import Path as FilePath
from enum import Enum
from typing import Annotated, Literal
import random
from contextlib import asynccontextmanager
from fastapi.middleware.cors import CORSMiddleware
from .config import get_settings
from .routers import users, roles, files, parks, payments, reservations, vehicles

from .db import create_db_and_tables

BASE_DIR = FilePath(__file__).resolve().parent.parent

@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    yield

app = FastAPI(root_path="/api", lifespan=lifespan)
app.mount("/file", StaticFiles(directory=BASE_DIR / "public" / "files"), name="file")

# @app.on_event("startup")
# def on_startup():
#     create_db_and_tables()

settings = get_settings()
allow_cors = settings.allow_cors or ["http://localhost:3000"]
if allow_cors and isinstance(allow_cors, str):
    allow_cors = allow_cors.split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_cors,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(users.router)
app.include_router(roles.router)
app.include_router(files.router)
app.include_router(parks.router)
app.include_router(payments.router)
app.include_router(reservations.router)
app.include_router(vehicles.router)
