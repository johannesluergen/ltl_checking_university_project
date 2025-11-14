"""
This module will offer preliminary logic to apply the filtering on the
event log (which can later be extended for PM4PY rule composition) and expose
an API endpoint that returns the filtered log.
"""

import pandas as pd
from fastapi import APIRouter, HTTPException
from pandas import DataFrame

import backend.services.globalstate as globalstate

router = APIRouter(prefix="/api/evaluate", tags=["evaluate"])


def _helper_evaluate() -> DataFrame:
    """
    We build in this intermediate helper function so that later
    we only need to modify what this function does, and not modify
    how the actual evaluate route works. This function does something
    (currently calls another function) and then returns the filtered_log
    """
    return stupidFiltering(
        # be on the safe side here and always give deep copy of current_log as
        # function parameter to avoid Python call-by-reference issues
        globalstate.current_log.copy(),
        activity_key=globalstate.log_column_mapping["activity"],
        timestamp_key=globalstate.log_column_mapping["timestamp"],
        case_id_key=globalstate.log_column_mapping["case_id"],
        resource_key=globalstate.log_column_mapping["resource"],
    )


def stupidFiltering(
    log: DataFrame,
    activity_key: str = "concept:name",
    timestamp_key: str = "time:timestamp",
    case_id_key: str = "case:concept:name",
    resource_key: str = "org:resource",
) -> DataFrame:
    """
    this function has a similar header to how many PM4Py functions look.
    We can use our global log_column_mapping to call these kinds of functions
    with the right parameters
    """
    # this filters so that only cases with
    return log[log[case_id_key] % 2 == 0]


def _calculate_diff_of_two_dataframes(df1: DataFrame, df2: DataFrame) -> DataFrame:
    return (
        df1.merge(df2, how="outer", indicator=True)
        .query('_merge == "left_only"')
        .drop(columns="_merge")
    )


@router.get("/")
def evaluate():
    """
    this route will return the JSON of a reduced view of the filtered event_log. The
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

    # clean up current_log and drop rows with null entries before applying filtering
    globalstate.current_log.dropna(inplace=True)

    # calculate SAT subset of log with filtering
    sat_log = _helper_evaluate()

    # calculate NSAT subset of log as difference
    nsat_log = _calculate_diff_of_two_dataframes(globalstate.current_log, sat_log)

    # append row Satisfied? for both sets
    sat_log["Satisfied?"] = "SAT"
    nsat_log["Satisfied?"] = "NSAT"

    # the concatenation of the two is now filtered log
    globalstate.filtered_log = pd.concat([sat_log, nsat_log], ignore_index=True)

    # the user for now is only interested in a view of filtered_log
    # consisting of [case_id,Satisfied?]
    return (
        globalstate.filtered_log[[globalstate.log_column_mapping["case_id"], "Satisfied?"]]
        .drop_duplicates()
        .to_json(orient="records")
    )
