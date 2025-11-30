import pathlib
import pandas as pd
import pytest
import copy

import backend.services.globalstate as globalstate
from backend.services.filter_rule_structure import Filter_Rule, Extended_Filter_Rule
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)
TEST_DIR = pathlib.Path(__file__).parents[1] / "test_files"
ENDPOINT = "/api/evaluate/"

@pytest.fixture(scope="module", autouse=True)
def reset_all_globals():
    """need this so multiple test modules will work on fresh global state"""
    # save pm4py_lookup_table before, because it takes too long to write its
    # standard values out
    old_state = copy.deepcopy(globalstate.pm4py_lookup_table)
    yield
    globalstate.current_log = pd.DataFrame()
    globalstate.filtered_log = pd.DataFrame()
    globalstate.log_column_mapping = {}
    globalstate.pm4py_lookup_table = old_state
    globalstate.currently_active_filter = Filter_Rule(
        type_of_node="LeAf", filter_rule_name="no_filter_at_all", children=[]
    )
    globalstate.currently_active_filter_with_params = Extended_Filter_Rule(
        type_of_node="LeAf",
        filter_rule_name="no_filter_at_all",
        children=[],
        required_params={"all_cases_satisfy_this_rule": True},
    )
    globalstate.list_of_user_filters = [None, None, None, None, None]
    
@pytest.fixture
def set_current_log_to_example_csv():
    # simulate a log has been uploaded successfully by reading
    # a test file into current_log
    globalstate.current_log = pd.read_csv(TEST_DIR / "example.csv")
    yield
    # reset after test has run to keep tests independent
    globalstate.current_log = pd.DataFrame()
    
@pytest.fixture
def set_current_log_to_example_csv_and_provide_mapping(
    set_current_log_to_example_csv
    ):
        # extra setup
        # provide mapping based on known columns of the test file
        globalstate.log_column_mapping = {
        "case_id" : "caseNumber",
        "activity" : "action",
        "timestamp" : "point_in_time",
        "resource" : "actor"
        }
        yield
        # extra cleanup
        globalstate.log_column_mapping = {}

@pytest.fixture
def save_and_restore_pm4py_table_after_test():
    original_state = copy.deepcopy(globalstate.pm4py_lookup_table)
    yield
    globalstate.pm4py_lookup_table = original_state

def test_error_msg_on_no_log_uploaded():
    response = client.get(ENDPOINT)
    data = response.json()
    print(data)
    assert response.status_code == 400
    
def test_error_msg_on_no_column_mapping(set_current_log_to_example_csv):
    response = client.get(ENDPOINT)
    data = response.json()
    print(data)
    assert response.status_code == 400
    
def test_successful_call(set_current_log_to_example_csv_and_provide_mapping):   
    response = client.get(ENDPOINT)
    data = response.json()
    print(data)
    
    # assert successful return
    assert response.status_code == 200
    
    # check: does response body have the correct format?
    # data should be a JSON of a list of Python dicts, so we check
    # individual dict entries by looping through the list
    for row in data:
        assert set(row.keys()) == {"caseNumber", "Satisfied?"}
    
    # the example csv should only contain nine unique case_ids
    assert len(data) == 9


"""
The following are tests that have been added AFTER evaluate performs real
filtering, not just stub filtering.
"""

def _give_valid_default_values(expected_type):
    """
    This helper function will give VALID default values for all params from a type perspective,
    even if nonsensical and equivalent to any real value in the log.
    
    types in lookup_table:
    {<class 'int'>, <class 'str'>, 'list_or_set_of_str', 'tuple_of_two_str',
    'list_of_tuples_of_str', 'datetime_str', 'list_of_lists_of_str', 'first_or_last_str',
    <class 'bool'>, <class 'float'>, 'cases_or_events_str', 'case_or_event_str',
    'list_of_tuples_of_two_str', 'mode_str'}
    """
    if expected_type in {str, bool, int, float}:
        # the following will always return a valid expected_type object
        return expected_type(1)
    elif expected_type in {"list_or_set_of_str", "tuple_of_two_str"}:
        return ["a","b"]
    elif expected_type in {"list_of_tuples_of_str", "list_of_lists_of_str"}:
        return [["a"],["b"]]
    elif expected_type == "first_or_last_str":
        return "first"
    elif expected_type == "cases_or_events_str":
        return "cases"
    elif expected_type == "case_or_event_str":
        return "case"
    elif expected_type == "datetime_str":
        return "2010-01-01 00:00:00"
    elif expected_type == "list_of_tuples_of_two_str":
        return [["a","b"],["b","c"]]
    elif expected_type == "mode_str":
        return "events"
        
def test_can_call_all_base_functions_successfully_and_not_too(
        set_current_log_to_example_csv_and_provide_mapping,
        save_and_restore_pm4py_table_after_test
):
    """
    This test validates that we can actually call all base functions in our pm4py_lookup_table
    without errors. As long as they receive parameters that are of the correct type, even if
    not sensible values, this should be the case. In most cases the pm4py functions should
    then return the whole log that was passed to them or a log without rows. Still our evaluate
    endpoint should return each case_id in example.csv as either SAT or NSAT.
    
    With this test we validate that the pm4py_lookup_table, the currently_active_filter and
    the evaluate leaf logic (selecting params etc.) all work without problems, even though
    we dont check for specific results in this test.
    """
    gplt = globalstate.pm4py_lookup_table
    print("\nCan we call all base functions as leafs? Do their NOTs give the exact opposite return"
        "?\n")
    
    for key in gplt:
        print(f"Checking {key}: ",end="")
    
        # set currently_active_filter to key with default params
        needed_params = {k:_give_valid_default_values(v) for k,v in gplt[key]
            ["required_params_types"].items()}
        if "attribute_key" in needed_params.keys():
            needed_params["attribute_key"]="additional_info" # needs an actual existing column
            
        # this part also tests setting new currently_active_filter
        response = client.put("/api/filter-rule/currently-active", json={
            "type_of_node": "leaf",
            "children": [],
            "required_params": needed_params,
            "filter_rule_name": key
            })
        assert response.status_code == 204
        
        # now call evaluate and expect a successful return
        response = client.get(ENDPOINT)
        data = response.json()
        # print(data)
        assert response.status_code == 200
        
        # check: does response body have the correct format?
        # data should be a JSON of a list of Python dicts, so we check
        # individual dict entries by looping through the list
        for row in data:
            assert set(row.keys()) == {"caseNumber", "Satisfied?"}
            # each case has a correct entry in Satisfied?
            assert row["Satisfied?"] in {"SAT","NSAT"}
        # the example csv should only contain nine unique case_ids
        assert len(data) == 9
        
        # check: The filtered log should contain the exact same number of rows with this log
        assert len(globalstate.current_log) == len(globalstate.filtered_log)
        # it should have the same structure (columns!) without filtered_log's extra "Satisfied?"
        filtered_columns = set(globalstate.filtered_log.columns)
        filtered_columns.remove("Satisfied?") # will raise KeyError if Satisfied not present
        assert set(globalstate.current_log.columns) == filtered_columns
        
        """Now check if the results for NOT are valid (the opposite)"""
        old_response = response # we save old evaluate return
        
        # set NOT the old rule as new currently_active
        response = client.put("/api/filter-rule/currently-active", json={
            "type_of_node": "NOT",
            "filter_rule_name": "",
            "required_params": {},
            "children": [
                {
                "type_of_node": "leaf",
                "children": [],
                "required_params": needed_params,
                "filter_rule_name": key
                }
            ]
            })
        assert response.status_code == 204
        
        # now call evaluate and expect a successful return
        response = client.get(ENDPOINT)
        data = response.json()
        # print(data)
        assert response.status_code == 200
        
        # check: does response body have the correct format?
        # data should be a JSON of a list of Python dicts, so we check
        # individual dict entries by looping through the list
        for row in data:
            assert set(row.keys()) == {"caseNumber", "Satisfied?"}
            # each case has a correct entry in Satisfied?
            assert row["Satisfied?"] in {"SAT","NSAT"}
        # the example csv should only contain nine unique case_ids
        assert len(data) == 9
        
        # check: The filtered log should contain the exact same number of rows with this log
        assert len(globalstate.current_log) == len(globalstate.filtered_log)
        # it should have the same structure (columns!) without filtered_log's extra "Satisfied?"
        filtered_columns = set(globalstate.filtered_log.columns)
        filtered_columns.remove("Satisfied?") # will raise KeyError if Satisfied not present
        assert set(globalstate.current_log.columns) == filtered_columns
        
        # FINAL CHECK FOR RULE: IS NOT THE OPPOSITE OF OLD RESULT
        leaf_return = old_response.json()
        for row in leaf_return:
            # compare with same case_id
            relevant_id = row[globalstate.log_column_mapping["case_id"]]
            if row["Satisfied?"] == "SAT":
                for d in data:
                    if d[globalstate.log_column_mapping["case_id"]] == relevant_id:
                        assert d["Satisfied?"] == "NSAT"
                        break
            elif row["Satisfied?"] == "NSAT":
                for d in data:
                    if d[globalstate.log_column_mapping["case_id"]] == relevant_id:
                        assert d["Satisfied?"] == "SAT"
                        break
        
        print("Okay")
        
    # now a final test that can hardly happen because we can never bypass pydantic validation
    # when we post a new currently_active_filter. But if we were to manipulate the pm4py
    # table directly in memory, I assume this would throw a 500 internal server error
    # when calling evaluate. I just want to see if that is what happens indeed
    response = client.put("/api/filter-rule/currently-active", json={
        "type_of_node": "leaf",
        "children": [],
        "required_params": {"activity": "", "strict": True, "first_or_last": "first"},
        "filter_rule_name": "filter_prefixes"
        })
    assert response.status_code == 204
    gplt["filter_prefixes"]["required_params_mapping"]["first_or_last"] = "firssst"
    response = client.get(ENDPOINT)
    data = response.json()
    print(f"Expect 500 Server Error:\n{data}\n")
    assert response.status_code == 500