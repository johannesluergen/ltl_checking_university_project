from fastapi import APIRouter, UploadFile, File, HTTPException
from pathlib import Path
import time

router = APIRouter(prefix="/api/eventlog", tags=["eventlog"])

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {".xes"}


@router.post("/upload")
async def upload_eventlog(file: UploadFile = File(...)):
    """
    Handles upload of .xes event log files.
    Validates extension and stores file under /uploads directory.
    """
    extension = Path(file.filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Invalid file type. Only .xes files are supported."
        )

    # unique file name for storage
    timestamp = int(time.time() * 1000)
    stored_name = f"{timestamp}_{file.filename}"
    stored_path = UPLOAD_DIR / stored_name

    try:
        contents = await file.read()
        stored_path.write_bytes(contents)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"File upload failed: {str(e)}")

    return {
        "original_filename": file.filename,
        "stored_path": str(stored_path),
        "message": "Upload successful."
    }

