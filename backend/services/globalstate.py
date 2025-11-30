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

- SINCE SPRINT TWO:
- pm4py_lookup_table reference (see pm4py_lookup.py for details)
- currently_active_filter (see filter_rule_structure for data structure details)

Possible future usage:
- Hold currently saved user filter queries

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
