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

Possible future usage:
- Hold currently active filtering rule
- Hold currently saved user filter queries

Modules throughout the backend can import this module to:
- Access and mutate shared objects
- Keep a single source of truth for global data
"""

import pandas as pd

current_log = pd.DataFrame()

filtered_log = pd.DataFrame()

log_column_mapping = {}
