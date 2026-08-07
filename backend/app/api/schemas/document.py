from pydantic import BaseModel


class UploadResponse(BaseModel):
    document_id: str
    original_filename: str
    status: str
    file_type: str


class ErrorResponse(BaseModel):
    error: str
    detail: str
