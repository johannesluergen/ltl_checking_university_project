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
def provide_traffic_mapping():
    globalstate.log_column_mapping={
        "case_id":"case:concept:name", "activity":"concept:name","timestamp":"time:timestamp","resource":"org:resource"
    }
    yield
    globalstate.log_column_mapping = {}
    
def test_upload_traffic():
    """
    The Traffic_2008-2013.xes is a huge real world event log with more than 1.4 million lines in
    the text file. Thus, it is a great log to measure our performance on.
    """
    print("\nHuge Traffic test file upload: ",end="")
    test_file_path = TEST_DIR / "Traffic_2008-2013.xes"

    file_bytes = test_file_path.read_bytes()
    
    start = time.perf_counter()
    response = client.post(
        "/api/eventlog/upload",
        files={"file": (test_file_path.name, io.BytesIO(file_bytes), "application/octet-stream")},
    )
    end = time.perf_counter()
    
    # Basic assertions
    assert response.status_code == 200
    data = response.json()
    assert "mapping_required" in data
    assert data["file_type"] == "xes"
    assert "columns" in data
    assert isinstance(data["columns"], list)

    # Check globalstate got updated
    assert not globalstate.current_log.empty
    assert globalstate.current_original_name == test_file_path.name
    print(f"Okay [took {end - start:.6f} seconds]")
    
def test_evaluate_typical_rule(provide_traffic_mapping):
    print("\nEvaluating Filter: (Time Range between 2009 and 2011) AND NOT(keep Top 3 Variants): ",end="")
    
    response = client.put("/api/filter-rule/currently-active", json={
        "type_of_node": "And",
        "filter_rule_name": "",
        "required_params": {},
        "children":[
            {
            "type_of_node": "LeAF",
            "filter_rule_name": "filter_time_range",
            "required_params": {"mode": "events", "dt1": "2009-01-01 00:00:00", "dt2": "2011-01-01 00:00:00"},
            "children": []
            },
            {
            "type_of_node": "NOT",
            "filter_rule_name": "",
            "required_params": {},
            "children": [
                {
                "type_of_node": "leaf",
                "children": [],
                "filter_rule_name":"filter_variants_top_k",
                "required_params":{"k": 3}
                }
            ]
            }
        ]
    })
    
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
    
def test_get_trace_view_for_case_IDs(provide_traffic_mapping):
    print("\nFor five different case IDs, get their trace view from filtered_log:")
    
    for i in {"A12765","P2530","S151958","S184002","V19308"}:
        start = time.perf_counter()
        response = client.get("/api/evaluate/trace-view-of-case-"+i)
        end = time.perf_counter()
        data = response.json()
        assert response.status_code == 200
        for j in data:
            # extra check: Trace is correct and matches case ID
            assert j[globalstate.log_column_mapping["case_id"]] == i
        print(f"ID {i}: Okay [took {end - start:.6f} seconds]")
        
def test_get_variants_from_case_IDs(provide_traffic_mapping):
    print("\nFor five different case IDs, get all their variants:")
    
    for i in {"A12765","P2530","S151958","S184002","V19308"}:
        start = time.perf_counter()
        response = client.get("/api/evaluate/all-variants-of-case-"+i)
        end = time.perf_counter()
        assert response.status_code == 200
        print(f"ID {i}: Okay [took {end - start:.6f} seconds]")
        
def test_breaking_point_for_case_IDs(provide_traffic_mapping):
    print("\nFor two pure_NSAT case IDs, try finding their breaking point:")
    
    for i in {"S172651","S184478"}:
        start = time.perf_counter()
        response = client.get("/api/evaluate/find-breaking-point-for-case-"+i)
        end = time.perf_counter()
        data = response.json()
        assert response.status_code == 200
        assert data["index_in_trace"] == 0 # because of time range filter, should not have
        # satisfying prefix
        print(f"ID {i}: Okay, Breaking Point was {data["index_in_trace"]}/{data["activity_name"]}"
            f" [took {end - start:.6f} seconds]")