"""
This module will offer preliminary logic to apply the filtering on the
event log (which can later be extended for PM4PY rule composition) and expose
an API endpoint that returns the filtered log.
"""

import inspect
from typing import Dict, Tuple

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
def evaluate(expanded_flag: bool = False):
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
    # to be on the safe side also make sure resource and activity are always string
    clean_log[mapping_cols["resource"]] = clean_log[mapping_cols["resource"]].astype(str)
    clean_log[mapping_cols["activity"]] = clean_log[mapping_cols["activity"]].astype(str)
    # PM4PY filter functions expect the timestamp column to be of type datetime (TIME-ZONE AWARE]
    clean_log[mapping_cols["timestamp"]] = pd.to_datetime(
        clean_log[mapping_cols["timestamp"]], utc=True, dayfirst=True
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

    # sort the filtered_log for later frontend comfort
    globalstate.filtered_log = globalstate.filtered_log.sort_values(
        by=[mapping_cols["case_id"], mapping_cols["timestamp"]], ascending=[True, True]
    )

    # finally, after sorting one can now efficiently pass through log ONCE more and set
    # case_id_categories (for downstream use cases)
    # case_id_categories: {"pure_SAT", "pure_NSAT", "mixed"}
    case_id_column = mapping_cols["case_id"]
    # reset to empty dict for clean starting state (no ids from older evaluate calls)
    globalstate.case_id_category_mapping = {}
    gcicm = globalstate.case_id_category_mapping  # just an abbreviation, this is fine for mutation
    case_id_idx = globalstate.filtered_log.columns.get_loc(case_id_column)
    sat_idx = globalstate.filtered_log.columns.get_loc("Satisfied?")
    for row in globalstate.filtered_log.itertuples(index=False, name=None):
        # logic: For every case_id, we start and set its value corresponding to Satisfied? value
        # of first row. Then we move on to the next row, and do nothing if its Satisfied? value is
        # the same, but change to mixed if it is different.
        # Once something is mixed it just stays mixed regardless.
        # After passing through all rows associated with a case_id this guarantees we have its
        # correct category, and we only need to pass through the data once. Also python dict lookup
        # is very fast; especially with pre-sorted filtered_log and CPU cache locality it is
        # approaching O(1), which makes the whole update of the mapping O(n)

        current_category = gcicm.get(row[case_id_idx])
        # if no entry yey
        if current_category is None:
            gcicm[row[case_id_idx]] = "pure_" + row[sat_idx]  # pure_SAT or pure_NSAT
        # already mixed or same
        elif (current_category == "mixed") or (current_category == ("pure_" + row[sat_idx])):
            continue
        else:  # must be different now, so set to mixed
            gcicm[row[case_id_idx]] = "mixed"

    # depending on whether this was a regular evaluate or an expanded call, we return different
    # things
    if not expanded_flag:
        return (  # reduced view
            globalstate.filtered_log[[mapping_cols["case_id"], "Satisfied?"]]
            .drop_duplicates()
            .to_dict(orient="records")
        )
    else:
        return globalstate.filtered_log[  # expanded_view
            [
                mapping_cols["case_id"],
                mapping_cols["activity"],
                mapping_cols["timestamp"],
                mapping_cols["resource"],
                "Satisfied?",
            ]
        ].to_dict(  # there shouldnt be duplicates with this view, so omit it here for performance
            orient="records"
        )  # preserves order


@router.get("/expanded")
def evaluate_expanded():
    """
    This route will compute the filtered_log and return the JSON of an expanded view of it. The
    expanded view will contain FULL TRACE information of cases.
    Specifically, it will return an ORDERED list of the filtered_log, where entries
    in the list are the rows/events of the filtered log, which in turn will be JSON objects.
    They contain all relevant event attributes that are needed to build traces:
    - case_id column (to be more precise, its mapping)
    - activity column
    - timestamp column
    - resource column (potentially not needed by the frontend for traces)
    - "Satisfied?" column, which indicates whether the event fulfills the currently_active_filter

    The frontend should keep in mind that the results will ALREADY BE SORTED,
    in first order by case_id, and in second order by timestamp (both ascending).
    So trace information can be retrieved from this data very efficiently: If you want the trace of
    case "C117", just get the first line starting from the top that has case_id C117 and get all
    entries until you reach the last entry with case_id C117. They will be contiguous and
    activities will be ordered already from first to last.
    """
    return evaluate(expanded_flag=True)


@router.get("/case_id_categories")
def get_case_id_categories():
    """
    This route can be called AFTER "api/evaluate/" or "api/evaluate/expanded" has been called.
    It will return a mapping (Python dict/ JSON object) of the case_id (to be more precise its
    internal mapping like "caseNumber"), which is the key of the dict, and its "category" (value).
    The category will be found out on the first evaluate call and can be either:
    - "pure_SAT" for cases whose whole trace is SAT (all events are SAT)
    - "pure_NSAT" for cases whose whole trace is NSAT (all events are NSAT)
    - "mixed" - for cases which have mixed traces, i.e. contain both SAT and NSAT events
    While case_id_categories are primarily used by the backend to allow a differentiated
    return of trace variants, we provide this endpoint just in case the frontend has an interest
    or use case for this information.

    Example output:

        {
            "A110": "pure_SAT",
            "A111": "pure_NSAT",
            "B110": "mixed",
            "B113": "pure_SAT"
        }
    """
    if not (len(globalstate.filtered_log) > 0):
        raise HTTPException(
            status_code=400,
            detail="No case_id categories yet, please call "
            "'api/evaluate/' or 'api/evaluate/expanded' first.",
        )
    return globalstate.case_id_category_mapping


def _binary_search_index_of_id(
    ref_case_id: str, case_id_idx: int, left_boundary: int, right_boundary: int
) -> int:
    """uses binary search on the filtered_log to quickly find an index of a row with a matching
    case ID. Returns -1 if case ID not found (should not be the case the way we call it)"""
    if left_boundary > right_boundary:
        return -1

    # calculate middle
    middle = (
        left_boundary + (right_boundary - left_boundary) // 2
    )  # the middle will always round down
    value = globalstate.filtered_log.iloc[middle, case_id_idx]

    if value == ref_case_id:
        return middle
    elif value > ref_case_id:
        right_boundary = middle - 1
    elif value < ref_case_id:
        left_boundary = middle + 1

    # we only get here if we havent returned middle
    return _binary_search_index_of_id(
        ref_case_id=ref_case_id,
        case_id_idx=case_id_idx,
        left_boundary=left_boundary,
        right_boundary=right_boundary,
    )


def _get_index_of_trace_start_in_filtered_log_binary_search(ref_case_id: str) -> int:
    """
    Several endpoints need to iterate over the filtered log to find the first entry of a certain
    case ID. This helper function gets the index efficiently, using binary search to find the
    case ID and then manually going back to the very first entry with that case ID
    """
    case_id_idx = globalstate.filtered_log.columns.get_loc(
        globalstate.log_column_mapping["case_id"]
    )

    some_index_with_id = _binary_search_index_of_id(
        ref_case_id=ref_case_id,
        case_id_idx=case_id_idx,
        left_boundary=0,
        right_boundary=len(globalstate.filtered_log) - 1,
    )

    # may not be the first
    while some_index_with_id > 0:
        if globalstate.filtered_log.iloc[(some_index_with_id - 1), case_id_idx] == ref_case_id:
            some_index_with_id -= 1
        else:
            # the prior index is a different case ID
            break

    # now, some_index_with_id is exactly the first index in filtered_log to have the ref_case_id
    return some_index_with_id


def _get_trace_of_case(ref_case_id: str) -> Tuple[str]:
    """This helper function retrieves the trace for ref_case_id. A trace (to give pm4py functions)
    is a tuple of strings, which are the activity names in order of their occurrence. This
    helper function should only be called AFTER evaluate has been called and we have a valid
    AND sorted filtered_log."""
    trace = []
    case_id_idx = globalstate.filtered_log.columns.get_loc(
        globalstate.log_column_mapping["case_id"]
    )
    activity_idx = globalstate.filtered_log.columns.get_loc(
        globalstate.log_column_mapping["activity"]
    )

    # use binary search helper function to make it more efficiently
    starting_point = _get_index_of_trace_start_in_filtered_log_binary_search(ref_case_id)
    if starting_point == -1:
        raise ValueError(f"Binary Search problem, didnt find case ID: {ref_case_id}")

    found_case = False
    for row in globalstate.filtered_log[starting_point:].itertuples(index=False, name=None):
        if (row[case_id_idx] != ref_case_id) and (not found_case):
            continue
        elif (row[case_id_idx] == ref_case_id) and (not found_case):
            # this must be the first entry of the wanted case (earliest timestamp)
            trace.append(row[activity_idx])
            found_case = True
        elif (row[case_id_idx] == ref_case_id) and found_case:
            # this is the next entry of the wanted case
            trace.append(row[activity_idx])
        elif (row[case_id_idx] != ref_case_id) and found_case:
            # this means we are on the first entry AFTER our wanted case and should exit the loop
            break

    # now we have the trace
    return tuple(trace)


@router.get("/{category}-variants-of-case-{ref_case_id}")
def get_variants_of_category(category: str, ref_case_id: str):
    """
    This get route has two path parameters: category and case_id. It will always return a list of
    case IDs (which are strings). The list will be empty only when there are no cases in our
    filtered_log that are of the same variant as the given ref_case_id (the reference) and are in
    the requested category. The category must be exactly one of the following four string values:
    - "pure_SAT" (returns case IDs that are of the same variant with ALL events in SAT)
    - "pure_NSAT" (returns case IDs that are of the same variant with ALL events in NSAT)
    - "mixed" (returns case IDs that are of the same variant with some events in SAT, some in NSAT)
    - "all" (simply returns ALL case IDs that are of the same variant without looking at SAT/NSAT)

    The ref_case_id must obviously be included in the filtered_log. Since we are looking at
    SAT/NSAT values and need a filtered_log this endpoint should also not (and cant) be called
    before "GET /api/evaluate/" or "GET /api/evaluate/expanded" have been called.

    The ref_case_id itself will also appear in the possible output lists since by definition it is
    of the same variant.

    Here are four examples of valid endpoint call strings, provided "A110" is a case_id in our log:

    - "api/evaluate/all-variants-of-case-A110"
    - "api/evaluate/mixed-variants-of-case-A110"
    - "api/evaluate/pure_SAT-variants-of-case-A110"
    - "api/evaluate/pure_NSAT-variants-of-case-A110"
    """

    VALID_CATEGORIES = {"all", "mixed", "pure_SAT", "pure_NSAT"}

    # first check: Do we even have a filtered_log (which means evaluate has been called before)
    if not (len(globalstate.filtered_log) > 0):
        raise HTTPException(
            status_code=400,
            detail="Please call /api/evaluate/ or /api/evaluate/"
            "expanded first, need a filtered_log for this endpoint.",
        )

    # second check: category ok?
    if category not in VALID_CATEGORIES:
        raise HTTPException(
            status_code=400,
            detail=f"{category} is not a valid category! Needs to" f" be in {VALID_CATEGORIES}",
        )

    # third check: ref_case_id okay?
    if globalstate.case_id_category_mapping.get(ref_case_id) is None:
        raise HTTPException(
            status_code=400,
            detail=f"{ref_case_id} is a bad case_id because "
            "it is not included in our filtered_log and case_id_category_mapping!",
        )

    # if we are here, we can proceed
    # We use pm4py's own filter_variants function to get our variants. It expects a "collection" of
    # traces, so we pass it a list with the only entry being our reference trace (which itself is
    # a tuple of strings, as pm4py expects it)
    variants_param = []
    try:
        variants_param.append(_get_trace_of_case(ref_case_id))
    except ValueError as ve:
        raise HTTPException(status_code=500, detail=f"Weird internal error: {ve}")

    # under all our assumptions, it would be a really weird bug if we had an empty trace given that
    # the ref_case_id was verified to exist in case_id_category_mapping
    if len(variants_param[0]) == 0:
        raise HTTPException(
            status_code=500,
            detail="Weird internal bug: For case ID "
            f"{ref_case_id}, an empty trace was found even though it exists in case_id_category_"
            "mapping.",
        )

    # Now we call pm4py filter_variants on our filtered_log
    res_df = globalstate.pm4py_lookup_table["filter_variants"]["callable"](
        log=globalstate.filtered_log,
        variants=variants_param,
        retain=True,
        activity_key=globalstate.log_column_mapping["activity"],
        timestamp_key=globalstate.log_column_mapping["timestamp"],
        case_id_key=globalstate.log_column_mapping["case_id"],
    )

    # get the included case_ids as list
    res_list = list(res_df[globalstate.log_column_mapping["case_id"]].unique())

    # depending on category parameter, we need to throw some case_ids out of our list
    if not (category == "all"):
        # eliminate those case_ids with wrong category
        res_list = [
            entry for entry in res_list if globalstate.case_id_category_mapping[entry] == category
        ]

    return sorted(res_list)


def _get_trace_interval_of_case_in_filtered_log(ref_case_id: str) -> Tuple[int]:
    """This helper function is similar to the _get_trace helper function, only that it does not
    pass through the filtered log to find the trace for a ref_case_id, but instead returns an
    interval of indices [a,b) which mark the exact location of the trace in
    the sorted filtered_log."""
    case_id_idx = globalstate.filtered_log.columns.get_loc(
        globalstate.log_column_mapping["case_id"]
    )

    found_case = False
    interval = [-1, 0]  # bad default value

    # we can rely on filtered_log to be first-order ASC sorted by case_id,
    # second-order ASC sorted by timestamp
    # use binary search helper function to make it more efficiently
    starting_point = _get_index_of_trace_start_in_filtered_log_binary_search(ref_case_id)
    if starting_point == -1:
        raise ValueError(f"Binary Search problem, didnt find case ID: {ref_case_id}")
    else:
        current_row = starting_point

    for row in globalstate.filtered_log[starting_point:].itertuples(index=False, name=None):
        if (row[case_id_idx] != ref_case_id) and (not found_case):
            current_row += 1
            continue
        elif (row[case_id_idx] == ref_case_id) and (not found_case):
            # this must be the first entry of the wanted case (earliest timestamp)
            interval = [current_row, (current_row + 1)]
            found_case = True
            current_row += 1
        elif (row[case_id_idx] == ref_case_id) and found_case:
            # this is the next entry of the wanted case
            interval[1] += 1
            current_row += 1
        elif (row[case_id_idx] != ref_case_id) and found_case:
            # this means we are on the first entry AFTER our wanted case and should exit the loop
            break

    # now we have the correct interval
    return tuple(interval)


@router.get("/trace-view-of-case-{ref_case_id}")
def get_trace_subset_of_filtered_log_for(ref_case_id):
    """
    This route can be called by the frontend whenever it wants full trace information for a
    specific case. After evaluate has been called, this endpoint can be called and will return
    a subset of the sorted filtered_log that will correspond to a case's full trace. It will have
    the exact same return format as the evaluate/expanded endpoint, so a list of JSON-objects
    that are rows in the filtered_log with the following keys:
    - case_id mapped column (will have the same value for all objects!)
    - activity mapped column
    - timestamp mapped column
    - resource mapped column
    - "Satisfied?" column, which indicates SAT/NSAT for an event.

    Note that this endpoint is optional, it does not need to be called by the frontend since
    all the information is contained in the return of evaluate/expanded. The frontend may very
    well implement its own "GET Trace subset" functionality on top of the full filtered_log that
    was returned in evaluate/expanded. Either way, there is a necessity to pass through the
    sorted filtered_log and get the trace subset for a case for the trace viewer feature, and the
    backend hereby offers this choice to the frontend.
    """
    # first check: Do we even have a filtered_log (which means evaluate has been called before)
    if not (len(globalstate.filtered_log) > 0):
        raise HTTPException(
            status_code=400,
            detail="Please call /api/evaluate/ or /api/evaluate/"
            "expanded first, need a filtered_log for this endpoint.",
        )

    category = globalstate.case_id_category_mapping.get(ref_case_id)

    # 2nd check: Does category exist in our filtered log/mapping?
    if category is None:
        raise HTTPException(
            status_code=400,
            detail=f"The given case ID {ref_case_id} is not valid! (Cant be found in "
            "case_id_category_mapping)",
        )

    try:
        interval = _get_trace_interval_of_case_in_filtered_log(ref_case_id)
    except ValueError as ve:
        raise HTTPException(status_code=500, detail=f"Weird internal error: {ve}")

    # sanity check interval
    if (
        (interval[0] < 0)
        or ((interval[1] - interval[0]) < 1)
        or (interval[1] > len(globalstate.filtered_log))
    ):
        raise HTTPException(
            status_code=500, detail="Weird internal error: Bad trace interval for ref_case_id"
        )

    return globalstate.filtered_log.iloc[interval[0] : interval[1]][
        [  # same as evaluate expanded_view
            globalstate.log_column_mapping["case_id"],
            globalstate.log_column_mapping["activity"],
            globalstate.log_column_mapping["timestamp"],
            globalstate.log_column_mapping["resource"],
            "Satisfied?",
        ]
    ].to_dict(  # there shouldnt be duplicates with this view, so omit it here for performance
        orient="records"
    )  # preserves order


@router.get("/find-breaking-point-for-case-{ref_case_id}")
def find_breaking_point(ref_case_id: str):
    """
    This route can be called AFTER an evaluate call has been made. It will only accept a
    ref_case_id (the reference case ID) as a path parameter IF it is in the case_id_category
    "pure_NSAT". For such an ID, it will compute the "Breaking Point", i.e. find the first/earliest
    activity that broke the case's conformance to the currently_active_filter. A Breaking Point
    will get returned as a JSON object with two key-value pairs:
    - "index_in_trace": int (will be the index of the activity in the trace, 0 would be the first)
    - "activity_name": str (will be the activity)

    Note that the semantics of this Breaking Point are basically the following: If the breaking
    point activity itself and every activity that followed it WOULD NOT HAVE HAPPENED, then the
    case would have been SAT, i.e. satisfied the currently_active_filter. If this endpoint
    returns the very first activity of the trace, it basically means that the entire trace was
    doomed from the start and does not have any satisfying prefix at all.

    Example return:

        {
            "index_in_trace": 0,
            "activity_name": "started"
        }
    """
    # first check: Do we even have a filtered_log (which means evaluate has been called before)
    if not (len(globalstate.filtered_log) > 0):
        raise HTTPException(
            status_code=400,
            detail="Please call /api/evaluate/ or /api/evaluate/"
            "expanded first, need a filtered_log for this endpoint.",
        )

    category = globalstate.case_id_category_mapping.get(ref_case_id)

    # 2nd check: Does category exist in our filtered log/mapping?
    if category is None:
        raise HTTPException(
            status_code=400,
            detail=f"The given case ID {ref_case_id} is not valid! (Cant be found in "
            "case_id_category_mapping)",
        )
    # 3rd check: Is category really pure_NSAT?
    elif category != "pure_NSAT":
        raise HTTPException(
            status_code=400,
            detail=f"The given case ID {ref_case_id} is not valid, since its category is "
            f"{category}. Should be 'pure_NSAT' instead!",
        )

    try:
        interval = _get_trace_interval_of_case_in_filtered_log(ref_case_id)
    except ValueError as ve:
        raise HTTPException(status_code=500, detail=f"Weird internal error: {ve}")

    # sanity check interval
    if (
        (interval[0] < 0)
        or ((interval[1] - interval[0]) < 1)
        or (interval[1] > len(globalstate.filtered_log))
    ):
        raise HTTPException(
            status_code=500, detail="Weird internal error: Bad trace interval for ref_case_id"
        )

    # now try to find the longest Satisfying prefix
    index = 0
    current_prefix_SAT = False
    for i in range(interval[1] - interval[0]):
        working_log = globalstate.filtered_log.iloc[interval[0] : (interval[0] + i + 1)]

        # calculate SAT subset of working_log with _helper_evaluate.
        # the logic here is the following: When we dont lose rows, we know this prefix still fully
        # satisfies the currently active filter. As soon as the answer from our _helper_evaluate
        # does lose rows, we know at this point there was a problem; so we know where to stop
        # UPDATE: Because pm4py functions have rather impractical default behavior (for example,
        # filter_four_eyes_principle ALWAYS discards all cases that dont even have the two
        # activities to consider, so automatically all starting traces of length 1 cant fulfill
        # the filter. So the real criterion must be: Dont stop early if it's NSAT, but try to go
        # on so maybe you find a SAT prefix. The real stopping criterion then becomes the change
        # from SAT to NSAT again.
        try:
            sat_log = _helper_evaluate(
                working_log, globalstate.log_column_mapping, globalstate.currently_active_filter
            )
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

        if len(working_log) == len(sat_log):
            current_prefix_SAT = True
            # the index setting is safe to never be out of bounds because, by definition, if the
            # case was pure_NSAT, its longest SAT prefix can never be the full trace itself
            index = i + 1
        elif (len(working_log) > len(sat_log)) and current_prefix_SAT:
            break

    # after the loop, our index got to be right. Now we only need to find out the activity
    activity_idx = globalstate.filtered_log.columns.get_loc(
        globalstate.log_column_mapping["activity"]
    )
    index_activity = globalstate.filtered_log.iloc[interval[0] + index, activity_idx]

    # one final sanity check: is index in right range
    if not ((index >= 0) and (index < (interval[1] - interval[0]))):
        raise HTTPException(
            status_code=500,
            detail="Weird internal error: Bad index when calculating breaking point!",
        )

    return {"index_in_trace": index, "activity_name": index_activity}
