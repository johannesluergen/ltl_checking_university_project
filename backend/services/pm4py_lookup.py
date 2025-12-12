"""
This module does not need to be imported by any module in backend.api, since it mainly stores
the pm4py_lookup_table object and globalstate has a reference to it. So api files need to only
import globalstate to get the table. It is outsourced into a separate module for cleaner structure
and because filter_rule_structure also needs to import it (so we avoid circular imports).

 pm4py_lookup_table:
    one giant dict that holds all the information about pm4py rules:
    their name; their required parameters as well as their types; an English description,
    which is the sentence(s) from the pm4py documentation:
    https://processintelligence.solutions/static/api/2.7.17/index.html
    and their actual callable. Note that required params, for efficiency reasons, only saves
    ADDITIONAL required parameters for that specific function, not universally needed ones like
    "activity_key" because we save those in log_column_mapping already.
    Everything but the callable can be requested from the frontend to display information about the
    filter rules. The callable is there so the evaluate function can call the actual function
    without a giant switch statement, just by looking it up in the table. Note that whenever a new
    active filter rule gets posted by the frontend, the attributes that are meant to be writable
    (namely the mapping of the required params) get changed. The table has the following format:

    {FILTER_1_NAME:
        {description : str,
         required_params_mapping : dict{ requiredParam : mappedParam },
         required_params_types: dict{ requiredParam : type },
         callable : pm4py.FILTER_1_NAME (this is a function object)
        },
     FILTER_2_NAME:
        ...
    }
"""

import pm4py.filtering as pf
from pandas import DataFrame


# this is just a default function we use so we can instantiate our global
# currently active filter rule with something before an actual rule gets posted
def no_filter_at_all(log: DataFrame, all_cases_satisfy_this_rule: bool) -> DataFrame:
    if all_cases_satisfy_this_rule:
        return log
    else:
        # drop all rows but keep the full format of the DataFrame
        return log.iloc[0:0]


"""template

    "someName": {
        "description": (
            "firstSentence"
            "\n\n"
            "Required Parameters:\n"
            "- someParam (someType) - Some Description.\n"
            "- someLastParam (someType) - No Line Break."
        ),
        "required_params_mapping": {},
        "required_params_types": {},
        "callable": pf.someName,
    },

"""
pm4py_lookup_table = {
    "filter_log_relative_occurrence_event_attribute": {
        "description": (
            'Filters the event log, keeping only the events that have an attribute value which occurs: - in at least the specified (min_relative_stake) percentage of events when level="events", - in at least the specified (min_relative_stake) percentage of cases when level="cases".'
            "\n\n"
            "Required Parameters:\n"
            "- min_relative_stake (float) – Minimum percentage of cases (expressed as a number between 0 and 1) in which the attribute should occur.\n"
            "- attribute_key (str) – The attribute to filter. E.g., if 'A' was a column name in the log, a valid input would be: A\n"
            '- level (str) – The level of the filter (if level="events", then events; if level="cases", then cases).'
        ),
        "required_params_mapping": {
            "min_relative_stake": None,
            "attribute_key": None,
            "level": None,
        },
        "required_params_types": {
            "min_relative_stake": float,
            "attribute_key": str,
            "level": "cases_or_events_str",
        },
        "callable": pf.filter_log_relative_occurrence_event_attribute,
    },
    "filter_start_activities": {
        "description": (
            "Filters cases that have a start activity in the provided list."
            "\n\n"
            "Required Parameters:\n"
            "- activities – Collection of start activities. E.g., if 'A' and 'B' were activities in the log, a valid input would be: A, B\n"
            "- retain (bool) – If True, retains the traces containing the given start activities; if False, drops the traces."
        ),
        "required_params_mapping": {"activities": None, "retain": None},
        "required_params_types": {"activities": "list_or_set_of_str", "retain": bool},
        "callable": pf.filter_start_activities,
    },
    "filter_end_activities": {
        "description": (
            "Filters cases that have an end activity in the provided list."
            "\n\n"
            "Required Parameters:\n"
            "- activities – Collection of end activities. E.g., if 'A' and 'B' were activities in the log, a valid input would be: A, B\n"
            "- retain (bool) – If True, retains the traces containing the given end activities; if False, drops the traces."
        ),
        "required_params_mapping": {"activities": None, "retain": None},
        "required_params_types": {"activities": "list_or_set_of_str", "retain": bool},
        "callable": pf.filter_end_activities,
    },
    "filter_event_attribute_values": {
        "description": (
            "Filters a log object based on the values of a specified event attribute."
            "\n\n"
            "Required Parameters:\n"
            "- attribute_key (str) – Attribute to filter. E.g., if 'A' was a column name in the log, a valid input would be: A\n"
            "- values – Admitted or forbidden values. E.g., if 'A' and 'B' were values in the attribute column, a valid input would be: A, B\n"
            "- level (str) – Specifies how the filter should be applied ('case' filters the cases where at least one occurrence happens; 'event' filters the events, potentially trimming the cases).\n"
            "- retain (bool) – Specifies if the values should be kept or removed."
        ),
        "required_params_mapping": {
            "attribute_key": None,
            "values": None,
            "level": None,
            "retain": None,
        },
        "required_params_types": {
            "attribute_key": str,
            "values": "list_or_set_of_str",
            "level": "case_or_event_str",
            "retain": bool,
        },
        "callable": pf.filter_event_attribute_values,
    },
    "filter_trace_attribute_values": {
        "description": (
            "Filters a log based on the values of a specified trace attribute."
            "\n\n"
            "Required Parameters:\n"
            "- attribute_key (str) – Attribute to filter. E.g., if 'A' was a column name in the log, a valid input would be: A\n"
            "- values – Collection of values to filter. E.g., if 'A' and 'B' were values in the attribute column, a valid input would be: A, B\n"
            "- retain (bool) – Boolean value indicating whether to keep or discard matching traces."
        ),
        "required_params_mapping": {"attribute_key": None, "values": None, "retain": None},
        "required_params_types": {
            "attribute_key": str,
            "values": "list_or_set_of_str",
            "retain": bool,
        },
        "callable": pf.filter_trace_attribute_values,
    },
    "filter_variants": {
        "description": (
            "Filters a log based on a specified set of variants."
            "\n\n"
            "Required Parameters:\n"
            "- variants – Collection of variants to filter. A single variant should be specified as a tuple of activity names. E.g., if 'A', 'B' and 'C' were activities in the log, a valid input of variants would be: (A,B), (B,C)\n"
            "- retain (bool) – Boolean indicating whether to retain (if True) or remove (if False) traces conforming to the specified variants."
        ),
        "required_params_mapping": {"variants": None, "retain": None},
        "required_params_types": {"variants": "list_of_tuples_of_str", "retain": bool},
        "callable": pf.filter_variants,
    },
    "filter_directly_follows_relation": {
        "description": (
            "Retains traces that contain any of the specified 'directly follows' relations. For example, if relations were (a,b),(a,c) and the log contains traces [<a,b,c>,<a,c,b>,<a,d,b>], the resulting log will contain traces [<a,b,c>,<a,c,b>]."
            "\n\n"
            "Required Parameters:\n"
            "- relations – List of two-tuples/pairs of activity names, representing allowed or forbidden paths. E.g., if 'a', 'b' and 'c' were activities in the log, a valid input for relations would be: (a,b), (a,c)\n"
            "- retain (bool) – Boolean indicating whether the paths should be kept (if True) or removed (if False)."
        ),
        "required_params_mapping": {"relations": None, "retain": None},
        "required_params_types": {"relations": "list_of_tuples_of_two_str", "retain": bool},
        "callable": pf.filter_directly_follows_relation,
    },
    "filter_eventually_follows_relation": {
        "description": (
            "Retains traces that contain any of the specified 'eventually follows' relations. For example, if relations were (a,b),(a,c) and the log contains traces [<a,b,c>,<a,c,b>,<a,d,b>], the resulting log will still contain these traces, i.e. [<a,b,c>,<a,c,b>,<a,d,b>]."
            "\n\n"
            "Required Parameters:\n"
            "- relations – List of two-tuples/pairs of activity names, representing allowed or forbidden paths. E.g., if 'a', 'b' and 'c' were activities in the log, a valid input for relations would be: (a,b), (a,c)\n"
            "- retain (bool) – Boolean indicating whether the paths should be kept (if True) or removed (if False)."
        ),
        "required_params_mapping": {"relations": None, "retain": None},
        "required_params_types": {"relations": "list_of_tuples_of_two_str", "retain": bool},
        "callable": pf.filter_eventually_follows_relation,
    },
    "filter_time_range": {
        "description": (
            "Filters a log based on a time interval."
            "\n\n"
            "Required Parameters:\n"
            "- dt1 (str) – Left extreme of the interval. Should be a timestamp string that looks like this: 2010-01-01 00:00:00\n"
            "- dt2 (str) – Right extreme of the interval. Should be a timestamp string that looks like this: 2011-01-01 00:00:00\n"
            "- mode (str) – Modality of filtering ('events', 'traces_contained', 'traces_intersecting'). - 'events': Any event that fits the time frame is retained. - 'traces_contained': Any trace completely contained in the timeframe is retained. - 'traces_intersecting': Any trace intersecting with the timeframe is retained."
        ),
        "required_params_mapping": {"dt1": None, "dt2": None, "mode": None},
        "required_params_types": {"dt1": "datetime_str", "dt2": "datetime_str", "mode": "mode_str"},
        "callable": pf.filter_time_range,
    },
    "filter_between": {
        "description": (
            'Finds all the sub-cases leading from an event with an activity in "act1" to an event with an activity in "act2" in the log (inclusive), and returns a log containing only them.\n\nExample:\nLet our log be <A B C D E F|A B E F C |A B F C B C B E F C>\nact1 = {"B"} act2 = {"C"}\nReturned sub-cases:\nB C (from the first case) B E F C (from the second case) B F C (from the third case) B C (from the third case) B E F C (from the third case)'
            "\n\n"
            "Required Parameters:\n"
            "- act1 – List of Source activity strings. E.g., if 'A' and 'B' were activities in the log, a valid input for act1 would be: A, B\n"
            "- act2 – List of Target activity strings. E.g., if 'A' and 'B' were activities in the log, a valid input for act2 would be: A, B"
        ),
        "required_params_mapping": {"act1": None, "act2": None},
        "required_params_types": {"act1": "list_or_set_of_str", "act2": "list_or_set_of_str"},
        "callable": pf.filter_between,
    },
    "filter_case_size": {
        "description": (
            "Filters the event log, keeping cases that have a length (number of events) between min_size and max_size."
            "\n\n"
            "Required Parameters:\n"
            "- min_size (int) – Minimum allowed number of events.\n"
            "- max_size (int) – Maximum allowed number of events."
        ),
        "required_params_mapping": {"min_size": None, "max_size": None},
        "required_params_types": {"min_size": int, "max_size": int},
        "callable": pf.filter_case_size,
    },
    "filter_case_performance": {
        "description": (
            "Filters the event log, keeping cases that have a duration (the timestamp of the last event minus the timestamp of the first event) between min_performance and max_performance."
            "\n\n"
            "Required Parameters:\n"
            "- min_performance (float) – Minimum allowed case duration. Base unit is seconds, so 1.0 == 1 second.\n"
            "- max_performance (float) – Maximum allowed case duration. Base unit is seconds, so 3600.0 == 1 hour."
        ),
        "required_params_mapping": {"min_performance": None, "max_performance": None},
        "required_params_types": {"min_performance": float, "max_performance": float},
        "callable": pf.filter_case_performance,
    },
    "filter_activities_rework": {
        "description": (
            "Filters the event log, keeping cases where the specified activity occurs at least min_occurrences times."
            "\n\n"
            "Required Parameters:\n"
            "- activity (str) – Activity to consider. E.g., if 'A' was an activity in the log, a valid input would be: A\n"
            "- min_occurrences (int) – Minimum desired number of occurrences."
        ),
        "required_params_mapping": {"activity": None, "min_occurrences": None},
        "required_params_types": {"activity": str, "min_occurrences": int},
        "callable": pf.filter_activities_rework,
    },
    "filter_paths_performance": {
        "description": (
            "Filters the event log based on the performance of specified paths.\n\nIf keep=True, retains cases having the specified path (tuple of 2 activities) with a duration between min_performance and max_performance.\nIf keep=False, discards cases having the specified path with a duration between min_performance and max_performance."
            "\n\n"
            "Required Parameters:\n"
            "- path – Tuple of two activity names. E.g., if 'source' and 'target' were real activities in the log, a valid input for path would be: (source,target)\n"
            "- min_performance (float) – Minimum allowed performance of the path. Base unit is seconds, so 1.0 == 1 second.\n"
            "- max_performance (float) – Maximum allowed performance of the path. Base unit is seconds, so 3600.0 == 1 hour.\n"
            "- keep (bool) – Boolean indicating whether to keep (if True) or discard (if False) the cases with the specified performance."
        ),
        "required_params_mapping": {
            "path": None,
            "min_performance": None,
            "max_performance": None,
            "keep": None,
        },
        "required_params_types": {
            "path": "tuple_of_two_str",
            "min_performance": float,
            "max_performance": float,
            "keep": bool,
        },
        "callable": pf.filter_paths_performance,
    },
    "filter_variants_top_k": {
        "description": (
            "Keeps the top-k variants of the log."
            "\n\n"
            "Required Parameters:\n"
            "- k (int) – Number of variants to keep."
        ),
        "required_params_mapping": {"k": None},
        "required_params_types": {"k": int},
        "callable": pf.filter_variants_top_k,
    },
    "filter_variants_by_coverage_percentage": {
        "description": (
            "Filters the variants of the log based on a coverage percentage. For example, if min_coverage_percentage=0.4 and the log has 1000 cases with: - 500 cases of variant 1, - 400 cases of variant 2, - 100 cases of variant 3, the filter keeps only the traces of variant 1 and variant 2."
            "\n\n"
            "Required Parameters:\n"
            "- min_coverage_percentage (float) – Minimum allowed percentage of coverage."
        ),
        "required_params_mapping": {"min_coverage_percentage": None},
        "required_params_types": {"min_coverage_percentage": float},
        "callable": pf.filter_variants_by_coverage_percentage,
    },
    "filter_prefixes": {
        "description": (
            'Filters the log, keeping the prefixes leading up to a given activity. For example, for a log with traces: - A,B,C,D - A,B,Z,A,B,C,D - A,B,C,D,C,E,C,F\n\nThe prefixes to "C" are respectively: - A,B - A,B,Z,A,B - A,B'
            "\n\n"
            "Required Parameters:\n"
            "- activity (str) – Target activity for the filter. E.g., if 'A' was an activity in the log, a valid input would be: A\n"
            "- strict (bool) – Applies the filter strictly, cutting the occurrences of the selected activity. ('A' itself would not be part of the filtered output)\n"
            "- first_or_last (str) – Decides if the 'first' or 'last' occurrence of an activity should be selected as the baseline for the filter."
        ),
        "required_params_mapping": {"activity": None, "strict": None, "first_or_last": None},
        "required_params_types": {
            "activity": str,
            "strict": bool,
            "first_or_last": "first_or_last_str",
        },
        "callable": pf.filter_prefixes,
    },
    "filter_suffixes": {
        "description": (
            'Filters the log, keeping the suffixes starting from a given activity. For example, for a log with traces: - A,B,C,D - A,B,Z,A,B,C,D - A,B,C,D,C,E,C,F\n\nThe suffixes from "C" are respectively: - D - D - D,C,E,C,F'
            "\n\n"
            "Required Parameters:\n"
            "- activity (str) – Target activity for the filter. E.g., if 'A' was an activity in the log, a valid input would be: A\n"
            "- strict (bool) – Applies the filter strictly, cutting the occurrences of the selected activity. ('A' itself would not be part of the filtered output)\n"
            "- first_or_last (str) – Decides if the 'first' or 'last' occurrence of an activity should be selected as the baseline for the filter."
        ),
        "required_params_mapping": {"activity": None, "strict": None, "first_or_last": None},
        "required_params_types": {
            "activity": str,
            "strict": bool,
            "first_or_last": "first_or_last_str",
        },
        "callable": pf.filter_suffixes,
    },
    "filter_trace_segments": {
        "description": (
            'Filters an event log based on a set of trace segments. A trace is a sequence of activities and "..." where: - "..." before an activity indicates that other activities can precede the given activity. - "..." after an activity indicates that other activities can follow the given activity.'
            "\n\n"
            "Required Parameters:\n"
            "- admitted_traces – List of trace segments to admit. Assuming 'A'-'F' are activities in the log, valid example inputs are..\n\n  (A,B)  -retains only cases with the exact process variant <A,B>\n  (...,A,B)  -retains only cases ending with activities A,B\n  (A,B,...)  -retains only cases starting with activities A,B\n  (...,A,B,C,...), (...,D,E,F,...)  -retains only cases with traces where:  At any point, there is A followed by B followed by C OR at any point, there is D followed by E followed by F.\n\n"
            "- positive (bool) – Boolean indicating whether to keep (if True) or discard (if False) the cases satisfying the filter."
        ),
        "required_params_mapping": {"admitted_traces": None, "positive": None},
        "required_params_types": {"admitted_traces": "list_of_lists_of_str", "positive": bool},
        "callable": pf.filter_trace_segments,
    },
    "filter_four_eyes_principle": {
        "description": (
            "Filters out the cases of the log that violate the four-eyes principle on the provided activities. Strictly speaking, as default behaviour this function will also filter out cases of the log that dont even have both activity1 and activity2 in their trace."
            "\n\n"
            "Required Parameters:\n"
            "- activity1 (str) – Name of first activity. E.g., if 'A' was an activity in the log, a valid input would be: A\n"
            "- activity2 (str) – Name of second activity.E.g., if 'A' was an activity in the log, a valid input would be: A\n"
            "- keep_violations (bool) – Boolean indicating whether to discard (if False) or retain (if True) the violations."
        ),
        "required_params_mapping": {"activity1": None, "activity2": None, "keep_violations": None},
        "required_params_types": {"activity1": str, "activity2": str, "keep_violations": bool},
        "callable": pf.filter_four_eyes_principle,
    },
    "filter_activity_done_different_resources": {
        "description": (
            "Filters the cases depending on whether an activity is performed multiple times by different resources."
            "\n\n"
            "Required Parameters:\n"
            "- activity (str) – Activity to consider. E.g., if 'A' was an activity in the log, a valid input would be: A\n"
            "- keep_violations (bool) – Boolean. If true, keeps the cases where the activity is performed by multiple resource. If false, keeps the cases where the activity is NOT performed by multiple resources, and will as default behaviour also keep the cases where the activity is not even part of the trace."
        ),
        "required_params_mapping": {"activity": None, "keep_violations": None},
        "required_params_types": {"activity": str, "keep_violations": bool},
        "callable": pf.filter_activity_done_different_resources,
    },
    "no_filter_at_all": {
        "description": (
            "This is a default placeholder function that can either return all cases or none at all, depending on its parameter"
            "\n\n"
            "Required Parameters:\n"
            "- all_cases_satisfy_this_rule (bool) – Boolean indicating whether to discard (if False) or retain (if True) all cases of the log."
        ),
        "required_params_mapping": {"all_cases_satisfy_this_rule": True},
        "required_params_types": {"all_cases_satisfy_this_rule": bool},
        "callable": no_filter_at_all,
    },
}
