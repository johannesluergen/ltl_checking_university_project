# Event Log Toolkit – User Manual

This guide walks you through the complete flow: launching the stack, opening the UI, uploading a log, mapping columns, filtering, and exporting results.

## 1. Getting Started

1. Launch the backend: `uvicorn backend.main:app --reload`.
2. In another terminal start the frontend: `cd frontend && npm install && npm run dev`.
3. Open `http://127.0.0.1:5173` to reach the landing page.

![Landing Page](images/landing-page.png)

On the landing page you can open the **User manual** or **Upload Event-Log**.

## 2. Uploading an Event Log

1. Click **Upload Event-Log** (or **Change Event-Log** in the sidebar).
2. Drag & drop a `.csv` or `.xes` file, or click to browse. Make sure the file is `.csv` or `.xes`.
3. The dropzone switches to an uploading state until the backend responds. Large files may take longer.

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

A toast appears when the mapping is accepted and the UI proceeds to evaluation. If you re-upload a log, previous filter operations cannot be reused—you will need to reapply filters on the new log.

## 4. Evaluation Results

The frontend immediately calls `GET /api/evaluate/` once mapping succeeds. The initial view shows all cases satisfied (default placeholder rule).

![Default Evaluation](images/evaluation-default.png)

The UI renders a card per case in SAT/NSAT set.

### Default evaluation (performance note)

In the default evaluation view, activities are not shown for every case immediately due to performance. Activities are loaded when you open a case in the Trace Viewer.

### Sidebar actions & global stats

You can open the sidebar at any time to:

- view the **Global Log Statistics** panel,
- **Change Event-Log** (re-upload),
- open the **User manual**.

![Sidebar](images/sidebar.png)
![User Manual Dialog](images/manual.png)

## 5. Filtering

You can compose filters by selecting a rule, filling parameters, and choosing logical operators.

![Filter Selection](images/filter-selection.png)

1. Pick a rule and hover to see its parameter hints.
2. Use the **+** button to add more rules and set AND/OR/NOT operators between them.
3. Click **Apply** to see SAT/NSAT cases.

![Filter Apply](images/filter-apply.png)

After applying a filter you can click **Save filter** to store it. Open **Choose saved filter** to reuse any of the five slots.
![Saved Filters](images/saved-filter.png)

Hover over the **Export** button to choose SAT or NSAT export. You can re-upload exported files and continue filtering on them.
![Export](images/export.png)

## 6. Trace Viewer, Breakpoints, and Variants

### Open a trace

Click on a case card in the evaluation results to open the Trace Viewer for that case.

### Point out breakpoint

Click **Point out breakpoint** to retrieve and highlight the breaking point activity in the trace.

- This feature expects the currently selected case to be **pure_NSAT** (otherwise the backend returns a controlled client error which is shown in the UI).
- To test it reliably, filter and then open one of the **NSAT** cases.

![Breakpoint (pure_NSAT)](images/breakpoint.png)
![Breakpoint error (non pure_NSAT)](images/breakpoint-sat.png)

### View variants

Click **View variants**, then select a category:

- `all`/`mixed`/`pure_SAT`/`pure_NSAT`.

![Select variants category](images/view-variants.png)

The dialog then shows the variants (case IDs) for the selected case.

![Variants list](images/variants-case.png)

Click a case in the variants list to open its Trace Viewer.

## 7. Troubleshooting

| Issue                                          | Cause                                           | Resolution                                                                   |
| ---------------------------------------------- | ----------------------------------------------- | ---------------------------------------------------------------------------- |
| `Invalid file type`                            | Unsupported extension                           | Upload `.csv` or `.xes` only                                                 |
| `Mapping missing required keys`                | One or more dropdowns unset                     | Select every logical field                                                   |
| `Mapped columns not found`                     | Chosen column is absent in the stored DataFrame | Re-upload, double-check column names, or inspect `/eventlog/plain_event_log` |
| `Network error while fetching evaluation`      | Backend still processing or unreachable         | Ensure the backend is running and retry                                      |
| `There is no internal event log to filter on`  | Server restarted after upload                   | Upload and map a log again                                                   |
| `No breakpoint returned / wrong case category` | The case is not `pure_NSAT`                     | Filter for `pure_NSAT` first, then open a `pure_NSAT` case and try again     |

---

Last updated: 2025-12-14
