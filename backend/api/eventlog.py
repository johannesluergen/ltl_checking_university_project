import csv
import time
from io import StringIO
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile

router = APIRouter(prefix="/api/eventlog", tags=["eventlog"])

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {".xes", ".csv"}
REQUIRED_CSV_HEADERS = {"case_id", "activity", "timestamp", "resource"}


@router.post("/upload")
async def upload_eventlog(file: UploadFile = File(...)):
    """
    Handles upload of .xes and .csv event log files.
    Validates extension (and CSV headers) and stores file under /uploads directory.
    """
    extension = Path(file.filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Invalid file type. Only .xes or .csv files are supported.",
        )

    # unique file name for storage
    timestamp = int(time.time() * 1000)
    stored_name = f"{timestamp}_{file.filename}"
    stored_path = UPLOAD_DIR / stored_name

    try:
        contents = await file.read()

        # If CSV, validate required headers before saving
        if extension == ".csv":
            try:
                text = contents.decode("utf-8", errors="replace")
            except Exception:
                raise HTTPException(status_code=400, detail="Unable to decode CSV as UTF-8")

            reader = csv.reader(StringIO(text))
            try:
                headers = next(reader)
            except StopIteration:
                raise HTTPException(status_code=400, detail="CSV file is empty")

            normalized = {h.strip().lower() for h in headers}
            missing = sorted(list(REQUIRED_CSV_HEADERS - normalized))
            if missing:
                raise HTTPException(
                    status_code=400,
                    detail=f"CSV missing required columns: {', '.join(missing)}",
                )

        # Save valid file (.xes unchanged, .csv after validation)
        stored_path.write_bytes(contents)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"File upload failed: {str(e)}")

    return {
        "original_filename": file.filename,
        "stored_path": str(stored_path),
        "message": "Upload successful.",
    }
