"""
This module will offer preliminary logic to apply the filtering on the
event log (which can later be extended for PM4PY rule composition) and expose
an API endpoint that returns the filtered log.
"""

from typing import Dict

import pandas as pd
from fastapi import APIRouter, HTTPException
from pandas import DataFrame

import backend.services.globalstate as globalstate

REQUIRED_MAPPING_KEYS = ("case_id", "activity", "timestamp", "resource")

router = APIRouter(prefix="/api/evaluate", tags=["evaluate"])


def _helper_evaluate(log: DataFrame, mapping_cols: Dict[str, str]) -> DataFrame:
    """
    We build in this intermediate helper function so that later
    we only need to modify what this function does, and not modify
    how the actual evaluate route works. This function does something
    (currently calls another function) and then returns the SAT subset of current_log
    """
    return stupidFiltering(
        # be on the safe side here and always give deep copy of current_log as
        # function parameter to avoid Python call-by-reference issues
        log.copy(),
        activity_key=mapping_cols["activity"],
        timestamp_key=mapping_cols["timestamp"],
        case_id_key=mapping_cols["case_id"],
        resource_key=mapping_cols["resource"],
    )


def _case_ids_to_numeric(series: pd.Series) -> pd.Series:
    values = series.astype(str)
    numeric = pd.to_numeric(values, errors="coerce")
    missing = numeric.isna()
    if missing.any():
        extracted = values.str.extract(r"(\d+)")[0]
        alt_numeric = pd.to_numeric(extracted, errors="coerce")
        numeric = numeric.fillna(alt_numeric)
        missing = numeric.isna()
    if missing.any():
        fallback = pd.Series(pd.factorize(values)[0], index=series.index).astype(float)
        numeric = numeric.fillna(fallback)
    return numeric


def stupidFiltering(
    log: DataFrame,
    activity_key: str = "concept:name",
    timestamp_key: str = "time:timestamp",
    case_id_key: str = "case:concept:name",
    resource_key: str = "org:resource",
) -> DataFrame:
    """Toy filter: even-numbered cases satisfy the rule."""
    case_numeric = _case_ids_to_numeric(log[case_id_key])
    return log[case_numeric % 2 == 0]


def _calculate_diff_of_two_dataframes(df1: DataFrame, df2: DataFrame) -> DataFrame:
    return (
        df1.merge(df2, how="outer", indicator=True)
        .query('_merge == "left_only"')
        .drop(columns="_merge")
    )


def _resolve_mapping_columns() -> Dict[str, str]:
    missing = [k for k in REQUIRED_MAPPING_KEYS if k not in globalstate.log_column_mapping]
    if missing:
        raise HTTPException(
            status_code=400,
            detail=f"Missing mapping entries for: {', '.join(sorted(missing))}",
        )
    return {k: globalstate.log_column_mapping[k] for k in REQUIRED_MAPPING_KEYS}


def _ensure_columns_exist(df: DataFrame, cols: Dict[str, str]):
    missing = [name for name in cols.values() if name not in df.columns]
    if missing:
        raise HTTPException(
            status_code=400,
            detail=f"Mapped columns not found in uploaded log: {', '.join(sorted(set(missing)))}",
        )


@router.get("/")
def evaluate():
    """
    this route will compute the filtered_log and return the JSON of a reduced view of it. The
    reduced view will only contain the column that identifies the case (mapping of case_id)
    and an additional column "Satisfied?", which for each case_id has entry "SAT"
    or "NSAT". The returned DataFrame only contains unique (case_id,SAT status) value pairs.
    """
    if len(globalstate.current_log) == 0:
        raise HTTPException(
            status_code=400, detail="There is no internal event log to filter on, need upload first"
        )
    elif len(globalstate.log_column_mapping) == 0:
        raise HTTPException(
            status_code=400, detail="There is no internal column mapping, please provide first"
        )

    mapping_cols = _resolve_mapping_columns()
    # clean up current_log and drop ALL rows containing a null value anywhere
    # (we do this so we dont run into headache later when applying pm4py filter rules)
    clean_log = globalstate.current_log.copy()
    clean_log.dropna(inplace=True)
    # also, some additional cleaning:
    # PM4PY filter functions expect the case_id column to be of type str
    clean_log[mapping_cols["case_id"]] = clean_log[mapping_cols["case_id"]].astype(str)
    # PM4PY filter functions expect the timestamp column to be of type datetime
    clean_log[mapping_cols["timestamp"]] = pd.to_datetime(clean_log[mapping_cols["timestamp"]])

    _ensure_columns_exist(clean_log, mapping_cols)

    # calculate SAT subset of log with filtering
    sat_log = _helper_evaluate(clean_log, mapping_cols)

    # calculate NSAT subset of log as difference
    nsat_log = _calculate_diff_of_two_dataframes(clean_log, sat_log)

    # append row Satisfied? for both sets
    sat_log["Satisfied?"] = "SAT"
    nsat_log["Satisfied?"] = "NSAT"

    # the concatenation of the two is now filtered log
    globalstate.filtered_log = pd.concat([sat_log, nsat_log], ignore_index=True)

    # the user for now is only interested in a view of filtered_log
    # consisting of [case_id,Satisfied?]
    return (
        globalstate.filtered_log[[mapping_cols["case_id"], "Satisfied?"]]
        .drop_duplicates()
        .to_dict(orient="records")
    )
