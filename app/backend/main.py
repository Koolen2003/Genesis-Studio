
from pathlib import Path
from uuid import uuid4
from io import BytesIO

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from PIL import Image, UnidentifiedImageError


# Project directories
BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "projects" / "uploads"
STATIC_DIR = BASE_DIR / "static"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
STATIC_DIR.mkdir(parents=True, exist_ok=True)


# Genesis Studio application
app = FastAPI(
    title="Genesis Studio",
    description="AI-powered 2D to 3D asset creator",
    version="0.0.2"
)


# Image upload settings
ALLOWED_FORMATS = {
    "JPEG": ".jpg",
    "PNG": ".png",
    "WEBP": ".webp"
}

MAX_FILE_SIZE = 10 * 1024 * 1024


# Serve frontend assets
app.mount(
    "/static",
    StaticFiles(directory=STATIC_DIR),
    name="static"
)


# Homepage API
@app.get("/")
def home():
    return {
        "application": "Genesis Studio",
        "version": "0.0.2",
        "status": "running"
    }


# Browser dashboard
@app.get("/app", response_class=FileResponse)
async def application_interface():
    index_file = STATIC_DIR / "index.html"

    if not index_file.exists():
        raise HTTPException(
            status_code=404,
            detail="Dashboard index.html was not found"
        )

    return FileResponse(index_file)


# Image upload endpoint
@app.post("/upload-image")
async def upload_image(file: UploadFile = File(...)):

    if not file.filename:
        raise HTTPException(400, "Missing filename")

    data = await file.read(MAX_FILE_SIZE + 1)

    if not data or len(data) > MAX_FILE_SIZE:
        raise HTTPException(
            400,
            "Image is empty or exceeds 10 MB"
        )

    try:
        image = Image.open(BytesIO(data))
        image.verify()

        # Reopen after verification
        image = Image.open(BytesIO(data))

        if image.width < 32 or image.height < 32:
            raise HTTPException(400, "Image is too small")

        if image.width > 6000 or image.height > 6000:
            raise HTTPException(
                400,
                "Image dimensions are too large"
            )

        image_format = image.format

        if image_format not in ALLOWED_FORMATS:
            raise HTTPException(
                400,
                "Unsupported image format"
            )

    except (UnidentifiedImageError, OSError):
        raise HTTPException(400, "Invalid image file")

    file_id = uuid4().hex
    extension = ALLOWED_FORMATS[image_format]
    filename = file_id + extension

    save_path = UPLOAD_DIR / filename
    save_path.write_bytes(data)

    return {
        "status": "success",
        "message": "Image received successfully",
        "file_id": file_id,
        "filename": filename,
        "width": image.width,
        "height": image.height
    }
