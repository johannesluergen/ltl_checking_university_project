import pathlib
import pandas as pd
import pytest
import copy
import io

import backend.services.globalstate as globalstate
from backend.services.filter_rule_structure import Filter_Rule, Extended_Filter_Rule
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)
TEST_DIR = pathlib.Path(__file__).parents[1] / "test_files"
BASE_ENDPOINT = "/api/eventlog"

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
    globalstate.case_id_category_mapping = {}
    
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
def set_current_log_to_exampleFile_csv_and_provide_mapping():
    globalstate.current_log = pd.read_csv(TEST_DIR / "exampleFile.csv")
    globalstate.log_column_mapping = {
        "case_id" : "case:concept:name",
        "activity" : "action",
        "timestamp" : "time:timestamp",
        "resource" : "actor"
    }
    yield
    globalstate.current_log = pd.DataFrame()
    globalstate.log_column_mapping = {}
    
        
def test_get_activity_list_expect_error_on_no_log():
    response = client.get(BASE_ENDPOINT+"/activity-list")
    assert response.status_code == 400
    assert "no internal event log to extract activities" in response.json()["detail"]
    
def test_get_activity_list_expect_error_on_no_mapping(set_current_log_to_example_csv):
    response = client.get(BASE_ENDPOINT+"/activity-list")
    assert response.status_code == 400
    assert "no internal column mapping" in response.json()["detail"]
    
def test_get_activity_list_successful_1(set_current_log_to_example_csv_and_provide_mapping):
    response = client.get(BASE_ENDPOINT+"/activity-list")
    data = response.json()
    assert response.status_code == 200
    # this should be the exact list as returned for example.csv, without duplicates and
    # correctly sorted
    assert data == ["commented","liked","posted","shared"]
    
def test_get_activity_list_successful_2(set_current_log_to_exampleFile_csv_and_provide_mapping):
    # exampleFile is a little bigger, so we dont manually reconstruct the expected output list
    # we simply verify important properties. 
    
    # Successful return?
    response = client.get(BASE_ENDPOINT+"/activity-list")
    data = response.json()
    assert response.status_code == 200
    
    # is list?
    assert isinstance(data,list)
    
    # no duplicates?
    assert len(data) == len(set(data))
    
    # sorted correctly?
    for i, value in enumerate(data):
        # skip the check on last entry
        if i == (len(data)-1):
            break
        
        # sorted ascending: Each entry must smaller than its successor
        assert value < data[i+1]
        
    # show data
    print(f"\n\n{data}\n")