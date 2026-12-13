from fastapi import FastAPI

from app.core.config import settings
from app.api.document import router as document_router
from app.core.database import Base, engine
from app.models.document import Document
app = FastAPI(
    title=settings.APP_NAME
)
Base.metadata.create_all(bind=engine)
app.include_router(document_router)

@app.get("/")
async def home():
    return {"message": "DocExtract is running"}