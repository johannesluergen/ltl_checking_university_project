# Event Log Toolkit – User Manual

This manual explains how to use the web application to upload event logs, map columns, preview traces, and inspect evaluation results. Screenshot placeholders are included below; replace each `images/*.png` path with real captures from your environment.

## 1. Getting Started

1. Start the FastAPI backend (`uvicorn backend.main:app --reload`) and the Vue frontend (`npm install && npm run dev` from `frontend/`).
2. Open the app in your browser (default: `http://127.0.0.1:5173`). You will see the landing page with an **Upload Event-Log** button.

![Landing Page](images/landing-page.png)

## 2. Uploading an Event Log

1. Click **Upload Event-Log** (or **Change Event-Log** in the sidebar) to open the upload dialog.
2. Drag & drop or browse for a `.csv` or `.xes` file. Only these formats are supported.
3. When the upload starts the drop area shows “Uploading… please wait”. Once the backend responds, you automatically proceed to column mapping.

![Uploading State](images/uploading-wait.png)

![Upload Dialog](images/upload-dialog.png)

### CSV-Specific Notes

- CSV files must include headers.
- The backend reads the file as UTF‑8 and stores the raw upload under `uploads/` for later mapping.

### XES-Specific Notes

- XES logs are parsed with `pm4py`. Both event-level attributes (e.g., `concept:name`, `time:timestamp`) and available trace attributes (e.g., `variant`, `variant-index`) become mapping options.

## 3. Mapping Columns

After upload you land on the **Map Columns** view. Choose which source column represents each required field:

| Logical Field | Expectation                  | Example CSV Column | Example XES Column                     |
| ------------- | ---------------------------- | ------------------ | -------------------------------------- |
| Case ID       | Unique case/trace identifier | `case_id`          | `case:concept:name` or `variant-index` |
| Activity      | Human-readable step name     | `activity`         | `concept:name`                         |
| Timestamp     | ISO-like timestamp           | `timestamp`        | `time:timestamp`                       |
| Resource      | Who performed the activity   | `resource`         | `org:resource`                         |

Click **Apply Mapping** to persist the selection. For CSV files the backend writes a normalized copy whose headers match the logical fields. For XES files, the raw log plus your mapping are stored.

![Mapping View](images/mapping-view.png)

If the mapping succeeds you are redirected to the evaluation screen; any server validation errors are shown inline.

## 4. Evaluation Results

After mapping, the frontend automatically calls `GET /api/evaluate/`. While the backend computes, the UI shows a spinner panel so users know the evaluation is running.

![Evaluation Pending](images/evaluation-wait.png)

The backend:

1. Ensures an event log and mapping exist.
2. Converts the case ID column to a numeric surrogate (handling IDs like `A12765`).
3. Applies the placeholder rule: **even-numbered cases satisfy the rule (SAT/green), odd-numbered cases do not (NSAT/red).**
4. Returns a JSON array of `{case_id, "Satisfied?"}` pairs.

The UI shows cards for each case with a green or red badge based on `Satisfied?`. When the call returns no SAT cases you’ll see “No cases satisfy the current rule yet.”

![Evaluation View](images/evaluation-results.png)

## 5. Preview and Plain Log Endpoints

Although the frontend now focuses on evaluation, the backend still exposes:

- `GET /api/eventlog/preview?file=PATH`: Returns up to 50 cases with ordered activities (mainly for testing).
- `GET /api/eventlog/plain_event_log`: Dumps the entire `current_log` DataFrame as JSON.
  Use Postman or curl to inspect these endpoints if needed.

## 6. Troubleshooting

| Issue                                         | Cause                                                 | Resolution                                                                                         |
| --------------------------------------------- | ----------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| `Invalid file type`                           | Unsupported extension                                 | Upload `.csv` or `.xes` only.                                                                      |
| `Mapping missing required keys`               | Not all dropdowns selected                            | Fill each logical field.                                                                           |
| `Mapped columns not found`                    | Selected column doesn’t exist in the stored DataFrame | Re-upload/mapping or confirm the column names via `/eventlog/plain_event_log`.                     |
| `Network error while fetching evaluation`     | Backend still processing or temporary outage          | The frontend retries automatically. If it persists, refresh after ensuring the backend is running. |
| `There is no internal event log to filter on` | Server restarted after upload                         | Re-upload and map the file so `globalstate.current_log` is populated.                              |

## 7. Extending the Rule Logic

The `stupidFiltering` function in `backend/api/evaluate.py` is a placeholder that returns even-numbered cases. Replace it with your actual LTL or PM4Py-based constraints, ensuring the function signature remains the same so the frontend continues to work.

## 8. Adding Screenshots

Capture screenshots for each placeholder image and store them under `docs/images/` (or another shared folder). Update the Markdown paths accordingly. The same Markdown file is also bundled with the frontend (see below) so any changes should be mirrored there.

---

Last updated: 2025-11-16
