"""
globalstate module

IMPORTANT:
- Module-level objects are initialized once on first import.
- After that, imports don't reset the objects, they only reference them
  (so multiple imports are safe)

MOST IMPORTANT:
- Always import the module itself and mutate/reassign via:
    import backend.services.globalstate as globalstate
    globalstate.some_object = some_new_object
- NEVER do:
    from backend.services.globalstate import current_log
    current_log = ...  # This only affects a local copy!

Current usage:
- current_log: the pandas DataFrame that stores the current event log
    as it was uploaded. This will be written to whenever we have a (successful)
    upload
- filtered_log: the pandas DataFrame that corresponds to the uploaded log AFTER
    filtering. This will be written to whenever the endpoint evaluate is called,
    which in turn creates this filtered log with an extra column "Satisfied?" which
    has values "SAT" or "NSAT"
- log_column_mapping: dict mapping actual column names to standardized names needed
    for our filtering functionality
- pm4py_lookup_table reference (see pm4py_lookup.py for details)
- currently_active_filter (see filter_rule_structure for data structure details)
- ...

Modules throughout the backend can import this module to:
- Access and mutate shared objects
- Keep a single source of truth for global data
"""

import pandas as pd

import backend.services.pm4py_lookup as pm4py_lookup
from backend.services.filter_rule_structure import Extended_Filter_Rule, Filter_Rule

current_log = pd.DataFrame()

filtered_log = pd.DataFrame()

log_column_mapping = {}

pm4py_lookup_table = pm4py_lookup.pm4py_lookup_table

# info about last uploaded/mapped file
current_file_path = None
current_file_type = None
current_original_name = None

# default filter in the beginning, see pm4py_lookup.py for details
currently_active_filter = Filter_Rule(
    type_of_node="LeAf", filter_rule_name="no_filter_at_all", children=[]
)

currently_active_filter_with_params = Extended_Filter_Rule(
    type_of_node="LeAf",
    filter_rule_name="no_filter_at_all",
    children=[],
    required_params={"all_cases_satisfy_this_rule": True},
)

list_of_user_filters = [None, None, None, None, None]

"""
# case_id_categories: {"pure_SAT", "pure_NSAT", "mixed"}
# This makes it easy to find cases who have events
# in SAT and in NSAT (so are partially covered by the filter)
# gets updated on calling evaluate (because filtered_log is base), and reset on uploading a new log
"""
case_id_category_mapping = {}


# we moved this func to globalstate because it makes more sense
def update_pm4py_lookup_table(efr: Extended_Filter_Rule):
    """
    This helper functions assumes that efr is a valid Extended_Filter_Rule and therefore has clean
    and valid parameter data. This function then recursively writes all parameter values into our
    global pm4py_lookup_table so that the mapped values of needed parameters are updated.
    """

    if (efr.type_of_node == "and") or (efr.type_of_node == "or"):
        update_pm4py_lookup_table(efr.children[0])
        update_pm4py_lookup_table(efr.children[1])
    elif efr.type_of_node == "not":
        update_pm4py_lookup_table(efr.children[0])
    else:  # must be a leaf node now
        pm4py_lookup_table[efr.filter_rule_name]["required_params_mapping"].update(
            efr.required_params
        )


def reset_globals_after_log_upload():
    """
    this function resets everything related to FILTERS to default settings.
    Should be called whenever a new LOG is uploaded successfully.
    """
    global currently_active_filter, currently_active_filter_with_params, list_of_user_filters
    global case_id_category_mapping, filtered_log, log_column_mapping

    currently_active_filter = Filter_Rule(
        type_of_node="LeAf", filter_rule_name="no_filter_at_all", children=[]
    )
    efr = Extended_Filter_Rule(  # temp helper variable
        type_of_node="LeAf",
        filter_rule_name="no_filter_at_all",
        children=[],
        required_params={"all_cases_satisfy_this_rule": True},
    )
    currently_active_filter_with_params = efr
    update_pm4py_lookup_table(efr)
    del efr
    list_of_user_filters = [None, None, None, None, None]
    case_id_category_mapping = {}
    filtered_log = pd.DataFrame()
    log_column_mapping = {}


REQUIRED_MAPPING_KEYS = ("case_id", "activity", "timestamp", "resource")
