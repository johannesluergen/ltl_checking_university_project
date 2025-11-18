# Event Log Toolkit – User Manual

This guide walks you through the complete flow: launching the stack, uploading a log, mapping columns, and reviewing evaluation results.

## 1. Getting Started

1. Launch the backend: `uvicorn backend.main:app --reload`.
2. In another terminal start the frontend: `cd frontend && npm install && npm run dev`.
3. Open `http://127.0.0.1:5173` to reach the landing page.

![Landing Page](images/landing-page.png)

## 2. Uploading an Event Log

1. Click **Upload Event-Log** (or **Change Event-Log** in the sidebar).
2. Drag & drop a `.csv` or `.xes` file, or click to browse.
3. The dropzone switches to an uploading state until the backend responds.

![Upload Dialog](images/upload-dialog.png)
![Uploading State](images/uploading-wait.png)

### CSV files

- Must include a header row.
- Are stored under `uploads/` as-is before mapping.

### XES files

- Are parsed with `pm4py` and converted to a DataFrame.
- Columns with prefixes like `case:` are automatically normalized when no duplicates are introduced.

## 3. Mapping Columns

After a successful upload the app switches to the mapping screen. Select the source column for each logical field and submit.

| Logical Field | Expectation         | CSV Example | XES Example         |
| ------------- | ------------------- | ----------- | ------------------- |
| Case ID       | Unique identifier   | `case_id`   | `case:concept:name` |
| Activity      | Human readable name | `activity`  | `concept:name`      |
| Timestamp     | ISO-like timestamp  | `timestamp` | `time:timestamp`    |
| Resource      | Performer           | `resource`  | `org:resource`      |

![Mapping View](images/mapping-view.png)

A toast appears when the mapping is accepted and the UI proceeds to evaluation.

## 4. Evaluation Results

The frontend immediately calls `GET /api/evaluate/` once mapping succeeds. While the backend works you see a waiting panel.

![Evaluation Waiting](images/evaluation-wait.png)

Evaluation steps performed server-side:

1. Validate that both the log and mapping exist.
2. Drop rows missing the mapped case identifier and confirm all mapped columns are present.
3. Convert case identifiers to numeric surrogates so that IDs like `A42` can be evaluated.
4. Apply the placeholder rule: even-numbered cases are SAT (green) and odd-numbered cases are NSAT (red).
5. Return `{case_id, "Satisfied?"}` pairs to the frontend.

The UI renders a card per case with its SAT/NSAT badge. If no cases meet the rule, the list shows an empty state.

![Evaluation Results](images/evaluation-results.png)

## 5. Preview and Plain Log Endpoints

Two helper endpoints remain available for manual inspection:

- `GET /api/eventlog/preview?file=PATH` – returns up to 50 cases with ordered activities.
- `GET /api/eventlog/plain_event_log` – dumps the entire in-memory log as JSON.

## 6. Troubleshooting

| Issue                                         | Cause                                           | Resolution                                                                   |
| --------------------------------------------- | ----------------------------------------------- | ---------------------------------------------------------------------------- |
| `Invalid file type`                           | Unsupported extension                           | Upload `.csv` or `.xes` only                                                 |
| `Mapping missing required keys`               | One or more dropdowns unset                     | Select every logical field                                                   |
| `Mapped columns not found`                    | Chosen column is absent in the stored DataFrame | Re-upload, double-check column names, or inspect `/eventlog/plain_event_log` |
| `Network error while fetching evaluation`     | Backend still processing or unreachable         | Ensure the backend is running and retry                                      |
| `There is no internal event log to filter on` | Server restarted after upload                   | Upload and map a log again                                                   |

## 7. Extending the Rule Logic

`backend/api/evaluate.py` currently filters even-numbered cases. Replace `stupidFiltering` (or build new helpers) with your actual LTL/PM4Py constraints while keeping the function signature, so the frontend contract remains valid.

---

Last updated: 2025-11-16
