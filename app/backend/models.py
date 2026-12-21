
from typing import Literal, Optional

from pydantic import BaseModel, Field


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=1000)
    category: str = Field(default="Object", max_length=50)


class GenerationCreate(BaseModel):
    file_id: str = Field(min_length=1, max_length=100)
    model_name: Literal["TripoSR"] = "TripoSR"


class GenerationJobResponse(BaseModel):
    id: str
    project_id: str
    reference_image_path: str
    model_name: str
    status: str
    result_asset_id: Optional[str] = None
    error_message: str = ""
    created_at: str
    updated_at: str
