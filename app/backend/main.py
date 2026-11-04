
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, UploadFile, File, HTTPException
from PIL import Image, UnidentifiedImageError

app = FastAPI(
    title="Genesis Studio",
    description="AI-powered 2D to 3D asset creator",
    version="0.0.1"
)

UPLOAD_DIR = Path("projects/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_FORMATS = {
    "JPEG": ".jpg",
    "PNG": ".png",
    "WEBP": ".webp"
}

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


@app.get("/")
def home():
    return {
        "application": "Genesis Studio",
        "version": "0.0.1",
        "status": "running"
    }


@app.post("/upload-image")
async def upload_image(file: UploadFile = File(...)):

    if not file.filename:
        raise HTTPException(400, "Missing filename")

    data = await file.read(MAX_FILE_SIZE + 1)

    if not data or len(data) > MAX_FILE_SIZE:
        raise HTTPException(400, "Image is empty or exceeds 10 MB")

    try:
        from io import BytesIO

        image = Image.open(BytesIO(data))
        image.verify()

        # Reopen after verification and validate dimensions.
        image = Image.open(BytesIO(data))

        if image.width < 32 or image.height < 32:
            raise HTTPException(400, "Image is too small")

        if image.width > 6000 or image.height > 6000:
            raise HTTPException(400, "Image dimensions are too large")

        image_format = image.format

        if image_format not in ALLOWED_FORMATS:
            raise HTTPException(400, "Unsupported image format")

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
