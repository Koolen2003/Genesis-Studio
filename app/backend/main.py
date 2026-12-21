
from pathlib import Path
from uuid import uuid4
from io import BytesIO
from datetime import datetime, timezone

from fastapi import FastAPI, UploadFile, File, HTTPException, Form
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from PIL import Image, UnidentifiedImageError


from database import (
    initialize_database,
    create_project,
    get_all_projects,
    get_project,
    delete_project,
    create_asset,
    get_project_assets,
    get_asset,
    delete_asset,
    create_generation_job,
    get_generation_job,
    get_project_generation_jobs,
    update_generation_job
)

from models import ProjectCreate, GenerationCreate

# Project directories
BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "projects" / "uploads"
STATIC_DIR = BASE_DIR / "static"
ASSET_ROOT = BASE_DIR / "projects" / "assets"

ASSET_ROOT.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
STATIC_DIR.mkdir(parents=True, exist_ok=True)


# Genesis Studio application
app = FastAPI(
    title="Genesis Studio",
    description="AI-powered 2D to 3D asset creator",
    version="0.0.4"
)


# Initialize database when the application starts
@app.on_event("startup")
def startup():
    initialize_database()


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
        "version": "0.0.4",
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


# -----------------------------
# PROJECT MANAGEMENT
# -----------------------------

@app.post("/api/projects", status_code=201)
def create_new_project(project: ProjectCreate):

    now = datetime.now(timezone.utc).isoformat()

    project_data = {
        "id": uuid4().hex,
        "name": project.name.strip(),
        "description": project.description.strip(),
        "category": project.category.strip(),
        "created_at": now,
        "updated_at": now
    }

    if not project_data["name"]:
        raise HTTPException(400, "Project name cannot be empty")

    create_project(project_data)

    return {
        "status": "success",
        "project": project_data
    }


@app.get("/api/projects")
def list_projects():
    return {
        "status": "success",
        "projects": get_all_projects()
    }


@app.get("/api/projects/{project_id}")
def read_project(project_id: str):

    project = get_project(project_id)

    if not project:
        raise HTTPException(404, "Project not found")

    return {
        "status": "success",
        "project": project
    }


@app.delete("/api/projects/{project_id}")
def remove_project(project_id: str):

    deleted = delete_project(project_id)

    if not deleted:
        raise HTTPException(404, "Project not found")

    return {
        "status": "success",
        "message": "Project deleted successfully"
    }


# -----------------------------
# IMAGE UPLOAD
# -----------------------------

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


# -----------------------------
# PROJECT ASSET MANAGEMENT
# -----------------------------

@app.post("/api/projects/{project_id}/assets", status_code=201)
async def upload_project_asset(
    project_id: str,
    file: UploadFile = File(...)
):
    project = get_project(project_id)

    if not project:
        raise HTTPException(404, "Project not found")

    if not file.filename:
        raise HTTPException(400, "Missing filename")

    original_name = Path(file.filename).name
    extension = Path(original_name).suffix.lower()

    # Supported formats for this milestone
    image_extensions = {".jpg", ".jpeg", ".png", ".webp"}
    model_extensions = {".glb"}

    if extension not in image_extensions | model_extensions:
        raise HTTPException(
            400,
            "Supported formats: JPG, PNG, WEBP and GLB"
        )

    is_model = extension in model_extensions
    max_size = 50 * 1024 * 1024 if is_model else 10 * 1024 * 1024

    data = await file.read(max_size + 1)

    if not data or len(data) > max_size:
        raise HTTPException(400, "File is empty or too large")

    # Validate image files
    if not is_model:
        try:
            image = Image.open(BytesIO(data))
            image.verify()

            image = Image.open(BytesIO(data))

            if image.width < 32 or image.height < 32:
                raise HTTPException(400, "Image is too small")

            if image.width > 6000 or image.height > 6000:
                raise HTTPException(400, "Image dimensions are too large")

            expected_formats = {
                ".jpg": "JPEG",
                ".jpeg": "JPEG",
                ".png": "PNG",
                ".webp": "WEBP"
            }

            if image.format != expected_formats[extension]:
                raise HTTPException(400, "Image extension does not match its format")

        except (UnidentifiedImageError, OSError):
            raise HTTPException(400, "Invalid image file")

        asset_type = "Reference Image"

    else:
        # GLB binary header validation
        if (
            len(data) < 12
            or data[:4] != b"glTF"
            or int.from_bytes(data[4:8], "little") != 2
            or int.from_bytes(data[8:12], "little") != len(data)
        ):
            raise HTTPException(400, "Invalid GLB file")

        asset_type = "3D Model"

    asset_id = uuid4().hex
    filename = asset_id + extension

    project_asset_dir = ASSET_ROOT / project_id
    project_asset_dir.mkdir(parents=True, exist_ok=True)

    save_path = project_asset_dir / filename
    save_path.write_bytes(data)

    asset = {
        "id": asset_id,
        "project_id": project_id,
        "name": original_name,
        "file_path": str(save_path.relative_to(BASE_DIR)),
        "file_format": extension.lstrip(".").upper(),
        "asset_type": asset_type,
        "created_at": datetime.now(timezone.utc).isoformat()
    }

    try:
        create_asset(asset)
    except Exception:
        save_path.unlink(missing_ok=True)
        raise

    return {
        "status": "success",
        "message": "Asset added to project",
        "asset": asset
    }


@app.get("/api/projects/{project_id}/assets")
def list_project_assets(project_id: str):

    if not get_project(project_id):
        raise HTTPException(404, "Project not found")

    return {
        "status": "success",
        "assets": get_project_assets(project_id)
    }


@app.get("/api/assets/{asset_id}/download")
def download_asset(asset_id: str):

    asset = get_asset(asset_id)

    if not asset:
        raise HTTPException(404, "Asset not found")

    file_path = (BASE_DIR / asset["file_path"]).resolve()

    if not file_path.is_relative_to(ASSET_ROOT.resolve()):
        raise HTTPException(400, "Invalid asset path")

    if not file_path.is_file():
        raise HTTPException(404, "Asset file is missing")

    return FileResponse(
        file_path,
        filename=asset["name"]
    )


@app.delete("/api/assets/{asset_id}")
def remove_project_asset(asset_id: str):

    asset = get_asset(asset_id)

    if not asset:
        raise HTTPException(404, "Asset not found")

    file_path = (BASE_DIR / asset["file_path"]).resolve()

    if not file_path.is_relative_to(ASSET_ROOT.resolve()):
        raise HTTPException(400, "Invalid asset path")

    if file_path.is_file():
        file_path.unlink()

    delete_asset(asset_id)

    return {
        "status": "success",
        "message": "Asset deleted successfully"
    }



# -----------------------------
# AI GENERATION JOB MANAGEMENT
# -----------------------------

import json


@app.post(
    "/api/projects/{project_id}/generations",
    status_code=201
)
def submit_generation(
    project_id: str,
    request: GenerationCreate
):
    # Check project
    project = get_project(project_id)

    if not project:
        raise HTTPException(404, "Project not found")

    # Find uploaded reference image
    image_matches = list(
        UPLOAD_DIR.glob(request.file_id + ".*")
    )

    if not image_matches:
        raise HTTPException(
            404,
            "Reference image not found. Upload the image first."
        )

    image_path = image_matches[0].resolve()

    # Prevent access outside the upload directory
    if not image_path.is_relative_to(UPLOAD_DIR.resolve()):
        raise HTTPException(400, "Invalid reference image path")

    if not image_path.is_file():
        raise HTTPException(404, "Reference image is missing")

    now = datetime.now(timezone.utc).isoformat()

    job = {
        "id": uuid4().hex,
        "project_id": project_id,
        "reference_image_path": str(image_path.relative_to(BASE_DIR)),
        "model_name": request.model_name,
        "status": "queued",
        "parameters_json": json.dumps({}),
        "result_asset_id": None,
        "error_message": "",
        "created_at": now,
        "updated_at": now
    }

    create_generation_job(job)

    return {
        "status": "success",
        "message": "Generation job added to queue",
        "job": job
    }


@app.get("/api/generations/{job_id}")
def read_generation_job(job_id: str):

    job = get_generation_job(job_id)

    if not job:
        raise HTTPException(404, "Generation job not found")

    return {
        "status": "success",
        "job": job
    }


@app.get("/api/projects/{project_id}/generations")
def list_generation_jobs(project_id: str):

    if not get_project(project_id):
        raise HTTPException(404, "Project not found")

    return {
        "status": "success",
        "jobs": get_project_generation_jobs(project_id)
    }
