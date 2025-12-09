import csv
import json
import time
import xml.etree.ElementTree as ET
from datetime import datetime
from io import StringIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Dict, List, Optional

import pandas as pd
import pm4py
from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

import backend.services.globalstate as globalstate

router = APIRouter(prefix="/api/eventlog", tags=["eventlog"])

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {".xes", ".csv"}
REQUIRED_LOGICAL_FIELDS = {"case_id", "activity", "timestamp", "resource"}


def _normalize_xes_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Remove 'case:' prefixes when doing so does not create duplicates."""
    if df is None or df.empty:
        return df
    rename_map: Dict[str, str] = {}
    existing = set(df.columns)
    for col in df.columns:
        if not col.startswith("case:"):
            continue
        base = col.split("case:", 1)[1]
        if base in existing:
            continue
        rename_map[col] = base
    return df.rename(columns=rename_map) if rename_map else df


def _decode_csv_bytes(contents: bytes) -> tuple[str, str]:
    """Decode CSV bytes with a small set of fallbacks; returns text and encoding used."""
    for enc in ("utf-8", "cp1252", "latin-1"):
        try:
            return contents.decode(enc), enc
        except UnicodeDecodeError:
            continue
    raise UnicodeDecodeError(
        "utf-8", contents, 0, 1, "Unable to decode CSV with fallback encodings"
    )


def _detect_delimiter(text: str) -> str:
    """Try to detect the delimiter; fallback to comma."""
    try:
        sample = text[:4096]
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        return dialect.delimiter
    except Exception:
        return ","


def _cleanup_upload_dir():
    """Remove leftover files from previous runs."""
    try:
        for item in UPLOAD_DIR.iterdir():
            if item.is_file():
                try:
                    item.unlink(missing_ok=True)
                except Exception:
                    pass
    except Exception:
        pass


def _cleanup_previous_upload():
    """Remove previously stored upload (data file and mapping sidecar)."""
    prev = globalstate.current_file_path
    if not prev:
        return
    prev_path = Path(prev)
    sidecar = prev_path.with_name(f"{prev_path.stem}_mapping.json")
    try:
        prev_path.unlink(missing_ok=True)
    except Exception:
        pass
    try:
        sidecar.unlink(missing_ok=True)
    except Exception:
        pass
    globalstate.current_file_path = None
    globalstate.current_file_type = None
    globalstate.current_original_name = None


_cleanup_upload_dir()


@router.post("/upload")
async def upload_eventlog(file: UploadFile = File(...)):
    """
    Handles upload of .xes and .csv event log files.
    Always returns mapping_required with detected columns/attributes and a temp file path.
    """
    _cleanup_previous_upload()
    extension = Path(file.filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Invalid file type. Only .xes or .csv files are supported.",
        )

    try:
        contents = await file.read()
        timestamp = int(time.time() * 1000)
        globalstate.current_original_name = file.filename

        if extension == ".csv":
            # CSV: decode and read header row
            try:
                text, encoding_used = _decode_csv_bytes(contents)
            except UnicodeDecodeError:
                raise HTTPException(
                    status_code=400,
                    detail="Unable to decode CSV. Upload UTF-8 or Windows-1252 encoded file.",
                )
            except Exception:
                raise HTTPException(status_code=400, detail="Unable to decode CSV content")

            delimiter = _detect_delimiter(text)

            reader = csv.reader(StringIO(text), delimiter=delimiter)
            try:
                headers = next(reader)
            except StopIteration:
                raise HTTPException(status_code=400, detail="CSV file is empty")

            temp_name = f"tmp_{timestamp}.csv"
            temp_path = UPLOAD_DIR / temp_name
            temp_path.write_bytes(contents)

            # before returning, we update and read into our global DataFrame object
            globalstate.current_log = pd.read_csv(
                temp_path,
                encoding=encoding_used,
                encoding_errors="replace",
                engine="python",
                sep=delimiter,
                on_bad_lines="skip",
            )

            # reset some globalstate variables, cause new uploaded log means old stuff outdated
            globalstate.reset_globals_after_log_upload()
            globalstate.current_file_path = str(temp_path)
            globalstate.current_file_type = "csv"

            return {
                "mapping_required": True,
                "file_type": "csv",
                "temp_file": str(temp_path),
                "columns": [h for h in headers],
            }

        # XES: store raw file temporarily then parse
        temp_name = f"tmp_{timestamp}.xes"
        temp_path = UPLOAD_DIR / temp_name
        temp_path.write_bytes(contents)

        # before returning, read XES and standardize column names
        xes_log = pm4py.read_xes(
            str(temp_path), variant="iterparse20", parameters={"show_progress": False}
        )
        globalstate.current_log = _normalize_xes_columns(pm4py.convert_to_dataframe(xes_log))
        detected_columns = sorted(list(globalstate.current_log.columns))
        # reset some globalstate variables, cause new uploaded log means old stuff outdated
        globalstate.reset_globals_after_log_upload()
        globalstate.current_file_path = str(temp_path)
        globalstate.current_file_type = "xes"

        return {
            "mapping_required": True,
            "file_type": "xes",
            "temp_file": str(temp_path),
            "columns": detected_columns,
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
            delimiter = _detect_delimiter(text)
            reader = csv.reader(StringIO(text), delimiter=delimiter)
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

            globalstate.current_file_path = str(final_path)
            globalstate.current_file_type = "csv"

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

            globalstate.current_file_path = str(final_path)
            globalstate.current_file_type = "xes"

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


@router.get("/stats")
def get_log_stats():
    """
    Return basic trace-length statistics for the full current event log (no filtering).
    """
    if globalstate.current_log.empty:
        raise HTTPException(status_code=400, detail="No event log loaded")

    mapping = globalstate.log_column_mapping
    case_col = mapping.get("case_id")
    if not case_col or case_col not in globalstate.current_log.columns:
        raise HTTPException(status_code=400, detail="Missing or invalid case_id mapping")

    lengths = globalstate.current_log.groupby(case_col).size()
    if lengths.empty:
        raise HTTPException(status_code=400, detail="No cases found in current log")

    return {
        "average_trace_length": float(lengths.mean()),
        "median_trace_length": float(lengths.median()),
        "min_trace_length": int(lengths.min()),
        "max_trace_length": int(lengths.max()),
    }


def _case_ids_for_label(label: str) -> List[str]:
    if globalstate.filtered_log.empty:
        raise HTTPException(
            status_code=400, detail="No filtered log available. Run evaluation first"
        )
    if "Satisfied?" not in globalstate.filtered_log.columns:
        raise HTTPException(status_code=500, detail='Filtered log missing "Satisfied?" column')
    if "case_id" not in globalstate.log_column_mapping:
        raise HTTPException(status_code=400, detail="Missing case_id mapping; map columns first")
    case_col = globalstate.log_column_mapping["case_id"]
    if case_col not in globalstate.filtered_log.columns:
        raise HTTPException(
            status_code=500,
            detail=f'Mapped case column "{case_col}" not present in filtered log',
        )
    return (
        globalstate.filtered_log[globalstate.filtered_log["Satisfied?"] == label][case_col]
        .astype(str)
        .unique()
        .tolist()
    )


def _resolve_case_column(df: pd.DataFrame, mapped_name: Optional[str]) -> str:
    """Find a usable case column in df, trying the mapped name first, then common fallbacks."""
    candidates = [mapped_name, "case:concept:name", "case_id", "caseid", "case"]
    for name in candidates:
        if name and name in df.columns:
            return name
    raise HTTPException(
        status_code=400,
        detail="No usable case identifier column found for export",
    )


@router.get("/export_results")
def export_results(result: str = Query(..., regex="^(sat|nsat)$")):
    """
    Export filtered results in the original upload format (csv or xes).
    """
    label = "SAT" if result.lower() == "sat" else "NSAT"
    case_ids = set(_case_ids_for_label(label))
    if not case_ids:
        raise HTTPException(status_code=400, detail=f"No {label} cases available to export")
    mapping = globalstate.log_column_mapping
    case_col = mapping.get("case_id")
    activity_col = mapping.get("activity")
    timestamp_col = mapping.get("timestamp")
    if not case_col or not activity_col or not timestamp_col:
        raise HTTPException(status_code=400, detail="Missing mapping columns; please map first")

    if not globalstate.current_file_path:
        raise HTTPException(status_code=400, detail="Original file unknown; upload and map first")
    src = Path(globalstate.current_file_path)
    if not src.exists():
        raise HTTPException(status_code=400, detail="Source file not found on disk")

    original_name = globalstate.current_original_name or src.name
    stem = Path(original_name).stem
    ext = Path(original_name).suffix or src.suffix
    filename = f"{stem}_{label.lower()}{ext}"

    ftype = (globalstate.current_file_type or src.suffix.lstrip(".")).lower()
    try:
        if ftype == "csv":
            df = globalstate.current_log.copy()
            case_column = _resolve_case_column(df, case_col)
            filtered_df = df[df[case_column].astype(str).isin(case_ids)]
            buf = StringIO()
            filtered_df.to_csv(buf, index=False)
            buf.seek(0)
            headers = {
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Access-Control-Expose-Headers": "Content-Disposition",
            }
            return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv", headers=headers)

        if ftype == "xes":
            df = globalstate.current_log.copy()
            for col in (case_col, activity_col, timestamp_col):
                if col not in df.columns:
                    raise HTTPException(
                        status_code=400,
                        detail=f'Required column "{col}" not found in current log',
                    )

            filtered_df = df[df[case_col].astype(str).isin(case_ids)].copy()
            rename_map = {
                case_col: "case:concept:name",
                activity_col: "concept:name",
                timestamp_col: "time:timestamp",
            }
            filtered_df = filtered_df.rename(columns=rename_map)
            filtered_df["time:timestamp"] = pd.to_datetime(
                filtered_df["time:timestamp"], errors="coerce"
            )

            event_log = pm4py.convert_to_event_log(filtered_df)
            with NamedTemporaryFile(suffix=".xes", delete=False) as tmp:
                tmp_path = Path(tmp.name)
            pm4py.write_xes(event_log, str(tmp_path))
            xml_bytes = tmp_path.read_bytes()
            tmp_path.unlink(missing_ok=True)
            headers = {
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Access-Control-Expose-Headers": "Content-Disposition",
            }
            return StreamingResponse(
                iter([xml_bytes]), media_type="application/xml", headers=headers
            )

        raise HTTPException(status_code=400, detail=f"Unsupported file type: {ftype}")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to export results: {str(e)}")


@router.get("/activity-list")
def get_all_log_activities():
    """
    After a log has been uploaded and column mapping provided, this route can be called to get
    a plain, sorted list of all the unique activities (which are string values) that appear in
    the log. The list will be in ascending lexicographically sorted order.

    Example return: ["added","called","commented","posted","shared"]
    """
    if len(globalstate.current_log) == 0:
        raise HTTPException(
            status_code=400,
            detail="There is no internal event log to extract activities, need " "upload first!",
        )
    elif len(globalstate.log_column_mapping) == 0:
        raise HTTPException(
            status_code=400,
            detail="There is no internal column mapping, please provide first so "
            "the activity column is known.",
        )

    return sorted(
        globalstate.current_log[globalstate.log_column_mapping["activity"]]
        .dropna()
        .astype(str)
        .unique()
        .tolist()
    )
