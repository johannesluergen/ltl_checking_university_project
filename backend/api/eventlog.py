import csv
import json
import time
import xml.etree.ElementTree as ET
from datetime import datetime
from io import StringIO
from pathlib import Path
from typing import Dict, List, Set

import pandas as pd
import pm4py
from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel

import backend.services.globalstate as globalstate

router = APIRouter(prefix="/api/eventlog", tags=["eventlog"])

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {".xes", ".csv"}
REQUIRED_LOGICAL_FIELDS = {"case_id", "activity", "timestamp", "resource"}


@router.post("/upload")
async def upload_eventlog(file: UploadFile = File(...)):
    """
    Handles upload of .xes and .csv event log files.
    Always returns mapping_required with detected columns/attributes and a temp file path.
    """
    extension = Path(file.filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Invalid file type. Only .xes or .csv files are supported.",
        )

    try:
        contents = await file.read()
        timestamp = int(time.time() * 1000)

        if extension == ".csv":
            # CSV: decode and read header row
            try:
                text = contents.decode("utf-8", errors="replace")
            except Exception:
                raise HTTPException(status_code=400, detail="Unable to decode CSV as UTF-8")

            reader = csv.reader(StringIO(text))
            try:
                headers = next(reader)
            except StopIteration:
                raise HTTPException(status_code=400, detail="CSV file is empty")

            temp_name = f"tmp_{timestamp}.csv"
            temp_path = UPLOAD_DIR / temp_name
            temp_path.write_bytes(contents)

            # before returning, we update and read into our global DataFrame object
            globalstate.current_log = pd.read_csv(temp_path)

            return {
                "mapping_required": True,
                "file_type": "csv",
                "temp_file": str(temp_path),
                "columns": [h for h in headers],
            }

        # XES: parse first events/trace attrs to detect attribute keys
        # Store raw file temporarily
        temp_name = f"tmp_{timestamp}.xes"
        temp_path = UPLOAD_DIR / temp_name
        temp_path.write_bytes(contents)

        detected: Set[str] = set()
        try:
            # parse without full validation, collect keys quickly
            root = ET.fromstring(contents)

            # namespaced tags may appear; consider any tag ending with 'event' or 'trace'
            def tag_name(elem):
                return elem.tag.split("}")[-1].lower()

            # collect trace-level attributes
            traces = list(root.iter())
            count_events = 0
            for elem in traces:
                tname = tag_name(elem)
                if tname == "trace":
                    for child in list(elem):
                        key = child.attrib.get("key")
                        if key:
                            detected.add(key)
                if tname == "event":
                    for child in list(elem):
                        key = child.attrib.get("key")
                        if key:
                            detected.add(key)
                    count_events += 1
                    if count_events >= 100:
                        break
        except Exception:
            # if parsing fails, still return temp file with empty columns for manual mapping
            pass

        # before returning, we update and read into our global DataFrame object
        globalstate.current_log = pm4py.read_xes(
            str(temp_path), variant="iterparse20", parameters={"show_progress": False}
        )

        return {
            "mapping_required": True,
            "file_type": "xes",
            "temp_file": str(temp_path),
            "columns": sorted(list(detected)) if detected else [],
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"File upload failed: {str(e)}")


class MappingRequest(BaseModel):
    file: str
    file_type: str
    mapping: Dict[str, str]


@router.post("/map")
async def apply_mapping(req: MappingRequest):
    """
    Accepts a temp CSV file and a mapping from logical fields
    (case_id, activity, timestamp, resource) to existing CSV headers.
    Validates, renames header row accordingly, and moves the file to permanent storage.
    """
    # Validate mapping keys
    provided_keys = set(k.strip().lower() for k in req.mapping.keys())
    if not REQUIRED_LOGICAL_FIELDS.issubset(provided_keys):
        missing = sorted(list(REQUIRED_LOGICAL_FIELDS - provided_keys))
        raise HTTPException(
            status_code=400,
            detail=f"Mapping missing required keys: {', '.join(missing)}",
        )

    # after validating keys, we also update the globally saved log_column_mapping
    helper_dict = {k.strip().lower(): v for k, v in req.mapping.items()}
    for rlf in REQUIRED_LOGICAL_FIELDS:
        globalstate.log_column_mapping[rlf] = helper_dict[rlf]

    src_path = Path(req.file)
    if not src_path.is_absolute():
        # Ensure relative paths resolve correctly
        src_path = Path(req.file)
    if not src_path.exists():
        raise HTTPException(status_code=400, detail="Temporary file not found")

    try:
        ftype = req.file_type.strip().lower()
        if ftype == "csv":
            text = src_path.read_text(encoding="utf-8", errors="replace")
            reader = csv.reader(StringIO(text))
            try:
                headers = next(reader)
            except StopIteration:
                raise HTTPException(status_code=400, detail="CSV file is empty")

            # Build reverse lookup: normalized existing header -> logical field
            reverse = {v.strip().lower(): k.strip().lower() for k, v in req.mapping.items()}

            normalized_existing = [h.strip().lower() for h in headers]
            missing_headers = [
                v
                for v in (req.mapping.get(k) for k in sorted(REQUIRED_LOGICAL_FIELDS))
                if v is None or v.strip().lower() not in set(normalized_existing)
            ]
            if missing_headers:
                raise HTTPException(
                    status_code=400,
                    detail=f"Mapped headers not found in CSV: {', '.join(missing_headers)}",
                )

            # Produce new header row by replacing matched headers with logical names
            new_headers = []
            for h in headers:
                key_norm = h.strip().lower()
                if key_norm in reverse:
                    new_headers.append(reverse[key_norm])
                else:
                    new_headers.append(h)

            # Write to final destination and remove temp
            final_name = f"{int(time.time() * 1000)}_mapped.csv"
            final_path = UPLOAD_DIR / final_name

            with final_path.open("w", encoding="utf-8", newline="") as f_out:
                writer = csv.writer(f_out)
                writer.writerow(new_headers)
                for row in reader:
                    writer.writerow(row)

            try:
                src_path.unlink(missing_ok=True)
            except Exception:
                pass

            return {
                "message": "Mapping applied successfully",
                "stored_file": str(final_path),
            }

        elif ftype == "xes":
            # For XES, keep content the same; move temp to final and write mapping sidecar
            ts = int(time.time() * 1000)
            final_path = UPLOAD_DIR / f"{ts}.xes"
            src_bytes = src_path.read_bytes()
            final_path.write_bytes(src_bytes)

            mapping_path = UPLOAD_DIR / f"{ts}_mapping.json"
            mapping_path.write_text(
                json.dumps({k: v for k, v in req.mapping.items()}, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

            try:
                src_path.unlink(missing_ok=True)
            except Exception:
                pass

            return {
                "message": "Mapping applied successfully",
                "stored_file": str(final_path),
            }
        else:
            raise HTTPException(status_code=400, detail="Unsupported file_type")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to apply mapping: {str(e)}")


def _parse_iso_like(value: str):
    v = value.strip()
    try:
        # handle trailing Z
        v2 = v.replace("Z", "+00:00")
        return datetime.fromisoformat(v2)
    except Exception:
        try:
            return float(v)
        except Exception:
            return v


@router.get("/preview")
async def preview_eventlog(file: str):
    """
    Build a small preview of cases with ordered activities for mapped CSV or XES files.
    Returns at most 50 cases.
    """
    src_path = Path(file)
    if not src_path.exists():
        raise HTTPException(status_code=404, detail="File not found")

    cases: List[Dict[str, object]] = []
    suffix = src_path.suffix.lower()

    try:
        if suffix == ".csv":
            text = src_path.read_text(encoding="utf-8", errors="replace")
            reader = csv.DictReader(StringIO(text))
            required = {"case_id", "activity", "timestamp", "resource"}
            missing = [c for c in required if c not in reader.fieldnames]
            if missing:
                raise HTTPException(
                    status_code=400,
                    detail=f"Missing required columns in mapped CSV: {', '.join(missing)}",
                )

            by_case: Dict[str, List[tuple]] = {}
            for row in reader:
                cid = str(row.get("case_id", "")).strip()
                act = str(row.get("activity", "")).strip()
                ts = str(row.get("timestamp", "")).strip()
                if not cid:
                    continue
                by_case.setdefault(cid, []).append((_parse_iso_like(ts), act))

            for cid, items in by_case.items():
                items.sort(key=lambda t: t[0])
                cases.append({"case_id": cid, "activities": [a for _, a in items]})

        elif suffix == ".xes":
            data = src_path.read_bytes()
            root = ET.fromstring(data)

            def tag_name(elem):
                return elem.tag.split("}")[-1].lower()

            def attrs_map(elem):
                out = {}
                for child in list(elem):
                    key = child.attrib.get("key")
                    val = child.attrib.get("value")
                    if key is not None and val is not None:
                        out[key] = val
                return out

            for trace in root.iter():
                if tag_name(trace) != "trace":
                    continue
                tattrs = attrs_map(trace)
                cid = tattrs.get("concept:name") or tattrs.get("case_id") or ""
                if not cid:
                    # try find string child with key concept:name
                    for ch in list(trace):
                        if ch.attrib.get("key") == "concept:name":
                            cid = ch.attrib.get("value", "")
                            break
                seq: List[str] = []
                for ev in list(trace):
                    if tag_name(ev) != "event":
                        continue
                    eattrs = attrs_map(ev)
                    name = eattrs.get("concept:name") or eattrs.get("activity")
                    if name:
                        seq.append(name)
                if cid and seq:
                    cases.append({"case_id": cid, "activities": seq})
        else:
            raise HTTPException(status_code=400, detail="Unsupported file type for preview")

        # Limit number of cases for performance
        if len(cases) > 50:
            cases = cases[:50]
        return {"cases": cases}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to build preview: {str(e)}")


@router.get("/plain_event_log")
def get_plain_log():
    """
    this route is for testing mainly. It does nothing special and may be ignored by
    the frontend. It simply returns the plain JSON file of the currently uploaded event
    log as it is stored in pandas DataFrame, with timestamps normalized to iso format
    """
    if len(globalstate.current_log) == 0:
        raise HTTPException(
            status_code=400, detail="There is no internal event log, need upload first"
        )

    return globalstate.current_log.to_json(date_format="iso", orient="records")
