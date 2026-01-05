from fastapi import FastAPI
import asyncio

from app.routes import doubt_routes
from app.core.firebase import init_firebase

app = FastAPI(title="Doubt Q&A API")
app.include_router(doubt_routes.router, prefix="/doubts", tags=["doubts"])


@app.on_event("startup")
async def startup_event():
    # Initialize Firebase/Firestore client (sync initialization)
    init_firebase()
