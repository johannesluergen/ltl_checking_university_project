"""
This module will offer preliminary logic to apply the filtering on the
event log (which can later be extended for PM4PY rule composition) and expose
an API endpoint that returns the filtered log.
"""

import inspect
from typing import Dict

import pandas as pd
from fastapi import APIRouter, HTTPException
from pandas import DataFrame

import backend.services.globalstate as globalstate
from backend.services.filter_rule_structure import Filter_Rule

# ("case_id", "activity", "timestamp", "resource")
REQUIRED_MAPPING_KEYS = globalstate.REQUIRED_MAPPING_KEYS

router = APIRouter(prefix="/api/evaluate", tags=["evaluate"])


def _helper_evaluate(log: DataFrame, mapping_cols: Dict[str, str], fr: Filter_Rule) -> DataFrame:
    """
    This helper function does the actual filtering work and then returns the SAT subset
    of the log it was passed as a function parameter. It recursively evaluates the
    Filter_Rule it was passed as another function parameter.
    We never write/change log parameter so Python's call by reference is okay.
    """
    if fr.type_of_node == "and":
        log1 = _helper_evaluate(log, mapping_cols, fr.children[0])
        log2 = _helper_evaluate(log, mapping_cols, fr.children[1])
        return log1.merge(log2)
    elif fr.type_of_node == "or":
        log1 = _helper_evaluate(log, mapping_cols, fr.children[0])
        log2 = _helper_evaluate(log, mapping_cols, fr.children[1])
        return pd.concat([log1, log2], ignore_index=True).drop_duplicates()
    elif fr.type_of_node == "not":
        child_log = _helper_evaluate(log, mapping_cols, fr.children[0])
        res_log = _calculate_diff_of_two_dataframes(log, child_log)
        del child_log
        return res_log
    else:  # prior Filter_Rule validation guarantees fr.type_of_node must be 'leaf' now

        # get needed parameters of the target pm4py filter function
        sig = inspect.signature(globalstate.pm4py_lookup_table[(fr.filter_rule_name)]["callable"])
        needed_params = list(sig.parameters.keys())

        # we always need a "log" parameter
        actual_params = {"log": log}
        # now insert all required params from the lookup_table
        actual_params.update(
            globalstate.pm4py_lookup_table[fr.filter_rule_name][("required_params_mapping")]
        )
        # finally, for our key columns that most pm4py functions use (partially), consult
        # our mapping object (we find the entry by dropping the "_key" at the end)
        for x in set(needed_params) & {
            "activity_key",
            "case_id_key",
            "resource_key",
            "timestamp_key",
        }:
            actual_params[x] = mapping_cols[x[:-4]]
        # now our actual_params are fully built; still sanity-check them:
        if set(needed_params) != set(actual_params.keys()):
            raise KeyError(
                f"Mismatch of parameters for pm4py function: {fr.filter_rule_name}. "
                f"Needed params: {needed_params} versus actually given params: "
                f"{actual_params.keys()}"
            )

        del needed_params

        # call the callable by unpacking actual_params dict
        res_log = globalstate.pm4py_lookup_table[fr.filter_rule_name]["callable"](**actual_params)

        # we need this extra step since some pm4py base functions have, for our purposes,
        # unfortunate behaviour. For example, the "filter_between" function is meant to return
        # subtraces of cases if they are between two edge activities. If the edge activities were
        # a and d, and case_101 had five events a,b,c,d,e. Our approach would want the SAT
        # subset of case_101 to be {a,b,c,d}, and NSAT={e}. However, the pm4py function returns
        # an "edited case_id subtrace", so for example case_101##@@.. = {a,b,c,d}
        # This breaks our SAT/NSAT filtering logic which is meant to keep all original events
        # (that dont have null values in key columns) and append them with a "Satisfied?" value.
        #
        # So we need an extra cleanup step to avoid nonsensically duplicating rows/events
        res_log[mapping_cols["case_id"]] = res_log[mapping_cols["case_id"]].apply(
            lambda x: x.split("##@@")[0] if "##@@" in x else x
        )
        return res_log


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
    # clean up current_log and drop ALL rows containing a null value IN KEY COLUMNS ONLY
    # (we do this so we dont run into headache later when applying pm4py filter rules)
    clean_log = globalstate.current_log.copy()
    required_columns = list({mapping_cols[x] for x in REQUIRED_MAPPING_KEYS})
    clean_log.dropna(subset=required_columns, inplace=True)
    # also, some additional cleaning:
    # PM4PY filter functions expect the case_id column to be of type str
    clean_log[mapping_cols["case_id"]] = clean_log[mapping_cols["case_id"]].astype(str)
    # PM4PY filter functions expect the timestamp column to be of type datetime (TIME-ZONE AWARE]
    clean_log[mapping_cols["timestamp"]] = pd.to_datetime(
        clean_log[mapping_cols["timestamp"]], utc=True
    )
    _ensure_columns_exist(clean_log, mapping_cols)

    # calculate SAT subset of log with filtering
    try:
        sat_log = _helper_evaluate(clean_log, mapping_cols, globalstate.currently_active_filter)
    except KeyError as ke:
        raise HTTPException(
            status_code=500,
            detail="Backend problem: Pm4py function could not "
            f"be called because not all necessary parameters are there: {ke}",
        )
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Backend problem: Some issue when trying to evaluate: {e}"
        )

    # calculate NSAT subset of log as difference
    nsat_log = _calculate_diff_of_two_dataframes(clean_log, sat_log)

    # append row Satisfied? for both sets
    sat_log["Satisfied?"] = "SAT"
    nsat_log["Satisfied?"] = "NSAT"

    # the concatenation of the two is now filtered log
    globalstate.filtered_log = pd.concat([sat_log, nsat_log], ignore_index=True)

    # drop any internal PM4Py temp columns
    temp_cols = [c for c in globalstate.filtered_log.columns if c.startswith("@@")]
    if temp_cols:
        globalstate.filtered_log.drop(columns=temp_cols, inplace=True)

    # the user for now is only interested in a view of filtered_log
    # consisting of [case_id,Satisfied?]
    return (
        globalstate.filtered_log[[mapping_cols["case_id"], "Satisfied?"]]
        .drop_duplicates()
        .to_dict(orient="records")
    )
