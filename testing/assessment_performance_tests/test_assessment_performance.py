import pathlib
import pandas as pd
import pytest
import copy
import io
import time
import timeit

import backend.services.globalstate as globalstate
from backend.services.filter_rule_structure import Filter_Rule, Extended_Filter_Rule
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)
TEST_DIR = pathlib.Path(__file__).parents[1] / "test_files"

TEST_FILTERS = {
    # description: actual Filter object
    "Leaf filter: Top 3 variants": {
        "type_of_node": "leaf",
        "required_params": {"k": 3},
        "filter_rule_name": "filter_variants_top_k",
        "children": []
    },
    "Not filter: Top 3 variants": {
        "type_of_node": "Not",
        "required_params": {},
        "filter_rule_name": "",
        "children": [{
            "type_of_node": "leaf",
            "required_params": {"k": 3},
            "filter_rule_name": "filter_variants_top_k",
            "children": []
        }]
    },
    "Top 3 variants AND case size between 3 and 1000": {
        "type_of_node": "And",
        "required_params": {},
        "filter_rule_name": "",
        "children": [
            {
                "type_of_node": "leaf",
                "required_params": {"k": 3},
                "filter_rule_name": "filter_variants_top_k",
                "children": []
            },
            {
                "type_of_node": "leaf",
                "required_params": {"min_size":3,"max_size":1000},
                "filter_rule_name": "filter_case_size",
                "children": []
            }
        ]
    },
    "NOT(Top 3 variants) AND case size between 3 and 1000": {
        "type_of_node": "And",
        "required_params": {},
        "filter_rule_name": "",
        "children": [
            {
                "type_of_node": "NOT",
                "required_params": {},
                "filter_rule_name": "",
                "children": [
                    {
                    "type_of_node": "leaf",
                    "required_params": {"k": 3},
                    "filter_rule_name": "filter_variants_top_k",
                    "children": []
                    }
                ]
            },
            {
                "type_of_node": "leaf",
                "required_params": {"min_size":3,"max_size":1000},
                "filter_rule_name": "filter_case_size",
                "children": []
            }
        ]
    }
}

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

def _tester_helper(filename: str,  xes_flag: bool, log_column_mapping: dict | None = None):
    # upload log
    print(f"\n{filename} test file upload: ",end="")
    test_file_path = TEST_DIR / filename
    file_bytes = test_file_path.read_bytes()
    
    start = time.perf_counter()
    response = client.post(
        "/api/eventlog/upload",
        files={"file": (
            test_file_path.name,
            io.BytesIO(file_bytes),
            "application/octet-stream" if xes_flag else "text/csv"
            )},
    )
    end = time.perf_counter()
    
    # Basic assertions
    if filename == "Hospital_log.xes":
        print(response.json()["detail"])
    assert response.status_code == 200
    data = response.json()
    assert "mapping_required" in data
    if xes_flag:
        assert data["file_type"] == "xes"
    else:
        assert data["file_type"] == "csv"
    assert "columns" in data
    assert isinstance(data["columns"], list)
    # Check globalstate got updated
    assert not globalstate.current_log.empty
    assert globalstate.current_original_name == test_file_path.name
 
    print(f"Okay [took {end - start:.6f} seconds]")
    
    # provide mapping
    if xes_flag:
        # xes always has this standard mapping
        globalstate.log_column_mapping = {
            "case_id":"case:concept:name", "activity":"concept:name","timestamp":"time:timestamp","resource":"org:resource"
        }
    else:
        globalstate.log_column_mapping = log_column_mapping
    
    for k,v in TEST_FILTERS.items():
        print(f"\nEvaluating Filter: {k}: ",end="")
        
        response = client.put("/api/filter-rule/currently-active", json=v)
        assert response.status_code == 204
        
        # call evaluate
        start = time.perf_counter()
        response = client.get("/api/evaluate/expanded")
        end = time.perf_counter()
        data = response.json()
        assert response.status_code == 200
        
        length = len(data)
        assert length == len(globalstate.filtered_log)
        sat_length = len(globalstate.filtered_log[globalstate.filtered_log["Satisfied?"] == "SAT"])
        
        print(f"Okay [took {end - start:.6f} seconds]")
        print(f"Log has been filtered and sorted now. Has {length} distinct events, of that {sat_length} in SAT subset.")


def test_performance_example():
    _tester_helper(
        "example.csv",
        False,
        {
            "case_id":"caseNumber", "activity":"action","timestamp":"point_in_time","resource":"actor"
        }
    )

def test_performance_exampleFile():
    _tester_helper(
        "exampleFile.csv",
        False,
        {
            "case_id":"case:concept:name", "activity":"action","timestamp":"time:timestamp","resource":"actor"
        }
    )

def test_performance_BPIC15_4():
    _tester_helper(
        "BPIC15_4.xes",
        True
    )
    
def test_performance_traffic():
    _tester_helper(
        "Traffic_2008-2013.xes",
        True
    )
    
def test_performance_Detail_Incident_Activity():
    _tester_helper(
        "Detail_Incident_Activity.csv",
        False,
        {
            "case_id":"Incident ID", "activity":"IncidentActivity_Type","timestamp":"DateStamp","resource":"Assignment Group"
        }
    )
"""  
def test_performance_Hospital_log():
    _tester_helper(
        "Hospital_log.xes",
        True
    )
"""