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

@pytest.fixture
def save_and_restore_pm4py_table_after_test():
    original_state = copy.deepcopy(globalstate.pm4py_lookup_table)
    yield
    globalstate.pm4py_lookup_table = original_state
    
@pytest.fixture
def ensure_fresh_globals():
    globalstate.current_log = pd.DataFrame()
    globalstate.reset_globals_after_log_upload()
    yield
    
# not a fixture, but a helper function that is meant to be called whenever you do a regular
# evaluate check to also check the expanded viewitems
def _assert_expanded_view_and_case_id_categories_also_correct(expect_error: bool = False):
    expanded_response = client.get(ENDPOINT+"expanded")
    if expect_error:
        assert expanded_response.status_code == 400
    else:
        expanded_data = expanded_response.json()
        assert expanded_response.status_code == 200
        # right format
        expected_columns = {globalstate.log_column_mapping[x] for x in
            globalstate.REQUIRED_MAPPING_KEYS} | {"Satisfied?"} # set union
        for row in expanded_data:
            actual_columns = set(row.keys())
            assert expected_columns == actual_columns
        # right length: Should contain exactly as many rows as filtered_log AND
        # not contain duplicates
        assert len(globalstate.filtered_log) == len(expanded_data) == len(
            globalstate.filtered_log.drop_duplicates()
        )
        # assert correct sortedness: When we pass through data from top to bottom, the following
        # invariant must hold: case_id(n+1) > case_id(n) OR timestamp(n+1) >= timestamp(n) on
        # same case_id
        # Because the result should be ordered first-oder by case id, ascending
        # and second-order by timestamp, ascending
        case_id_column = globalstate.log_column_mapping["case_id"]
        timestamp_column = globalstate.log_column_mapping["timestamp"]
        for i,row in enumerate(expanded_data):
            if i == (len(expanded_data) - 1): # last entry in list must not be checked
                continue
            assert (expanded_data[i+1][case_id_column] > row[case_id_column]) or (
                (expanded_data[i+1][timestamp_column] >= row[timestamp_column]) and(
                (expanded_data[i+1][case_id_column] == row[case_id_column])
                )
            )
            
        # now we also check case_id_category mappings. We dont check semantics, but whether
        # the case_id_category_mapping is syntactically well-formed.
        # are exactly the same case_ids (keys) in the mapping as in the filtered_log?
        assert set(globalstate.case_id_category_mapping.keys()) == set(
            globalstate.filtered_log[case_id_column].unique()
        )
        # are values valid of mapping valid
        for key in globalstate.case_id_category_mapping:
            assert globalstate.case_id_category_mapping[key] in {
                "pure_SAT","pure_NSAT","mixed"
            }
       
            

def test_error_msg_on_no_log_uploaded():
    response = client.get(ENDPOINT)
    data = response.json()
    print(data)
    assert response.status_code == 400
    _assert_expanded_view_and_case_id_categories_also_correct(expect_error = True)
    
def test_error_msg_on_no_column_mapping(set_current_log_to_example_csv):
    response = client.get(ENDPOINT)
    data = response.json()
    print(data)
    assert response.status_code == 400
    _assert_expanded_view_and_case_id_categories_also_correct(expect_error = True)
    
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
    _assert_expanded_view_and_case_id_categories_also_correct()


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
        
        # check evaluate (expanded)
        _assert_expanded_view_and_case_id_categories_also_correct()
        
        # now call evaluate (regular) and expect a successful return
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
        
        # check evaluate (expanded)
        _assert_expanded_view_and_case_id_categories_also_correct()
        
        # now call evaluate (regular) and expect a successful return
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
    
    
"""
it is not practically possible to check semantically correct results for all combinations of
input logs and filters. But we try to test a couple at least which involve AND and OR
and give semantically correct results.
"""
def test_semantics_1(save_and_restore_pm4py_table_after_test,ensure_fresh_globals):
    csv_test_content = """
caseNr,actor,time,activity,additional_info
1,juan,2010-01-01 00:00:00,started,tree
1,arnold,2010-01-02 00:00:00,continued,bush
1,anna,2010-01-03 00:00:00,ended,
2,Pablo,2011-01-01 00:00:00,started,stone
2,arnault,2011-01-02 00:00:00,continued,bush
2,Michael,2011-01-03 00:00:00,ended,something
3,Picasso,2012-01-01 00:00:00,started,meat
3,Trump,2012-01-02 00:00:00,continued,
3,biden,2012-01-03 00:00:00,ended,food
4,Eva,2012-01-01 00:00:00,started,meat
4,,2012-01-02 00:00:00,continued,
4,lee,2012-01-03 00:00:00,ended,food
"""
    
    # this test csv has certain interesting properties we wish to see recognized when testing
    # semantics: The variant <started, continued, ended> is theoretically omnipresent 
    # (min coverage percentage 100%). But case_id 4 has an empty/null value for resource/actor,
    # so we expect this event to get cleaned, leaving only <started,ended> behind so case_id 4
    # should not be covered by a min_coverage of over 50%. All other cases would; but we set
    # a time filter 2011 - 2013 so that case_id 1 should not be included in the AND
    globalstate.current_log = pd.read_csv(io.StringIO(csv_test_content))
    globalstate.log_column_mapping ={
        "case_id": "caseNr", "resource": "actor", "timestamp": "time", "activity":"activity"
    }
    
    response = client.put("/api/filter-rule/currently-active", json={
            "type_of_node": "AND",
            "filter_rule_name": "",
            "required_params": {},
            "children": [
                {
                "type_of_node": "leaf",
                "children": [],
                "required_params": {"min_coverage_percentage": 0.5},
                "filter_rule_name": "filter_variants_by_coverage_percentage"
                },
                {
                "type_of_node": "leaf",
                "children": [],
                "required_params": {"mode": "events", "dt1":"2011-01-01 00:00:00",
                                    "dt2":"2013-01-01 00:00:00"},
                "filter_rule_name": "filter_time_range"
                }
            ]
            })
    assert response.status_code == 204
    
    # check evaluate (expanded)
    _assert_expanded_view_and_case_id_categories_also_correct()
    
    # check regular evaluate
    response = client.get(ENDPOINT)
    data = response.json()
    print(data)
    assert response.status_code == 200
    
    # check: Does our cleaning work as expected? Several rows have NULL values in 
    # non-key column "additional_info", but only one row is missing a key column
    # value. So the length of filtered_log should be one less.
    assert (len(globalstate.current_log)-1) == len(globalstate.filtered_log)
    
    # check: does response body have the correct format?
    # data should be a JSON of a list of Python dicts, so we check
    # individual dict entries by looping through the list
    for row in data:
        assert set(row.keys()) == {globalstate.log_column_mapping["case_id"], "Satisfied?"}
        # each case has a correct entry in Satisfied?
        assert row["Satisfied?"] in {"SAT","NSAT"}
        
    # check same structure (columns!) without filtered_log's extra "Satisfied?"
    filtered_columns = set(globalstate.filtered_log.columns)
    filtered_columns.remove("Satisfied?") # will raise KeyError if Satisfied not present
    assert set(globalstate.current_log.columns) == filtered_columns
    
    # further checking the output: We expect length 4 because four unique case_ids
    # and all original case_ids should appear
    helper_set = {"1","2","3","4"}
    assert len(data)==4
    for row in data:
        assert row[globalstate.log_column_mapping["case_id"]] in helper_set
        helper_set.remove(row[globalstate.log_column_mapping["case_id"]])
    del helper_set
    
    # NOW CHECK SEMANTICS: We expect only case_ids "2" and "3" to be SAT
    for row in data:
        if row[globalstate.log_column_mapping["case_id"]] in {"2","3"}:
            assert row["Satisfied?"] == "SAT"
        else:
            assert row["Satisfied?"] == "NSAT"
            
    # further check semantics: Is case_id_category_mapping right?
    assert set(globalstate.case_id_category_mapping.keys()) == {"1","2","3","4"}
    for x in {"2","3"}:
        assert globalstate.case_id_category_mapping[x] == "pure_SAT"
    for x in {"1","4"}:
        assert globalstate.case_id_category_mapping[x] == "pure_NSAT"
        
    # is following endpoint callable and gets the right data?
    response = client.get(ENDPOINT+"case_id_categories")
    assert response.status_code == 200
    assert len(response.json()) == 4
    print(f"Case_id_categories: Should be \n2,3: pure_SAT"
        f"\n1,4: pure_NSAT\nActual:\n{response.json()}")
            
def test_semantics_2(save_and_restore_pm4py_table_after_test,ensure_fresh_globals):
    csv_test_content = """
caseNr,actor,time,activity,additional_info
1,juan,2010-01-01 00:00:00,started,tree
1,arnold,2010-01-02 00:00:00,paused,bush
1,anna,2010-01-03 00:00:00,resumed,
2,Pablo,2011-01-01 00:00:00,started,stone
2,arnault,2011-01-02 00:00:00,continued,bush
2,Michael,2011-01-03 00:00:00,ended,something
2,Angelo,2011-01-04 00:00:00,reinstated,
3,Picasso,2012-01-01 00:00:00,started,meat
3,Trump,2012-01-02 00:00:00,continued,
3,biden,2012-01-03 00:00:00,ignored,food
4,Eva,2012-01-01 00:00:00,started,meat
4,,2012-01-02 00:00:00,continued,
4,lee,2012-01-03 00:00:00,ended,food
"""
    # The idea is that test filter_variants is only satisfied by caseNr 1, filter_prefixes by 2
    # and filter_eventually_follows_relation by 3. We OR them and expect SAT = {1,2,3}
    globalstate.current_log = pd.read_csv(io.StringIO(csv_test_content))
    globalstate.log_column_mapping ={
        "case_id": "caseNr", "resource": "actor", "timestamp": "time", "activity":"activity"
    }
    
    response = client.put("/api/filter-rule/currently-active", json={
        "type_of_node": "OR",
        "required_params": {},
        "filter_rule_name": "",
        "children": [
            {
            "type_of_node": "leaf",
            "required_params": {"variants": [["started","paused","resumed"]], "retain": True},
            "filter_rule_name": "filter_variants",
            "children": []
            },
            {
            "type_of_node": "OR",
            "required_params": {},
            "filter_rule_name": "",
            "children": [
                {
                "type_of_node": "leaf",
                "required_params": {"activity": "reinstated", "strict": True, "first_or_last": 
                                    "first"},
                "filter_rule_name": "filter_prefixes",
                "children": []
                },
                {
                "type_of_node": "leaf",
                "required_params": {"retain": True, "relations": [["started","ignored"]]},
                "filter_rule_name": "filter_eventually_follows_relation",
                "children": []
                }
            ]
            }
        ]
    })
    
    assert response.status_code == 204
    
    # check evaluate (expanded)
    _assert_expanded_view_and_case_id_categories_also_correct()
    
    # check regular evaluate
    response = client.get(ENDPOINT)
    data = response.json()
    print(data)
    assert response.status_code == 200
    
    # check: Does our cleaning work as expected? One row with key column NULL
    assert (len(globalstate.current_log)-1) == len(globalstate.filtered_log)
    
    # check: does response body have the correct format?
    # data should be a JSON of a list of Python dicts, so we check
    # individual dict entries by looping through the list
    for row in data:
        assert set(row.keys()) == {globalstate.log_column_mapping["case_id"], "Satisfied?"}
        # each case has a correct entry in Satisfied?
        assert row["Satisfied?"] in {"SAT","NSAT"}
        
    # check same structure (columns!) without filtered_log's extra "Satisfied?"
    filtered_columns = set(globalstate.filtered_log.columns)
    filtered_columns.remove("Satisfied?") # will raise KeyError if Satisfied not present
    assert set(globalstate.current_log.columns) == filtered_columns
    
    # further checking the output: we cant expect uniqueness though, because
    # eventually follows(strict) results in last activity being NSAT whereas
    # the rest of case_id 2 is SAT. That is a valid output for the underlying semantics
    assert {row[globalstate.log_column_mapping["case_id"]] for row in data} == {"1","2","3","4"}
    
    # NOW CHECK SEMANTICS: We expect only case_ids "1" and "3" to be SAT,
    # 4 to be NSAT, and 2 to be both (because the filter resulted in a valid subset)
    res_set = {"SAT","NSAT"}
    
    for row in data:
        if row[globalstate.log_column_mapping["case_id"]] in {"1","3"}:
            assert row["Satisfied?"] == "SAT"
        elif row[globalstate.log_column_mapping["case_id"]] == "2":
            assert row["Satisfied?"] in res_set
            res_set.remove(row["Satisfied?"])
        else:
            assert row["Satisfied?"] == "NSAT"
            
    # further check semantics: Is case_id_category_mapping right?
    assert set(globalstate.case_id_category_mapping.keys()) == {"1","2","3","4"}
    for x in {"1","3"}:
        assert globalstate.case_id_category_mapping[x] == "pure_SAT"
    assert globalstate.case_id_category_mapping["4"] == "pure_NSAT"
    assert globalstate.case_id_category_mapping["2"] == "mixed"
    
    # is following endpoint callable and gets the right data?
    response = client.get(ENDPOINT+"case_id_categories")
    assert response.status_code == 200
    assert len(response.json()) == 4
    print(f"Case_id_categories: Should be \n1,3: pure_SAT"
        f"\n4: pure_NSAT\n2: mixed\nActual:\n{response.json()}")
    
def test_no_weird_case_ids(
    save_and_restore_pm4py_table_after_test,
    set_current_log_to_exampleFile_csv_and_provide_mapping
    ):
    print("\nChecking: No more weird ##@@ case_ids?  ",end="")
    # when manually testing, we found this filter to produce weird, changed case_id values, at
    # least in the SAT subset. This also produced duplicate rows/events in the filtered_log.
    # We modified the evaluate helper function and with this test verify that everything works as
    # expected now.
    test_filter_dict = {
        "type_of_node": "leaf",
        "children": [],
        "filter_rule_name": "filter_between",
        "required_params": {"act1": ["posted"],"act2": ["commented"]}
    }
    
    response = client.put("/api/filter-rule/currently-active", json=test_filter_dict)
    assert response.status_code == 204
    
    # check evaluate (expanded)
    _assert_expanded_view_and_case_id_categories_also_correct()
    
    # # now call regular evaluate
    response = client.get(ENDPOINT)
    data = response.json()
    assert response.status_code == 200
    
    # check: The filtered log should contain the exact same number of rows with this log
    assert len(globalstate.current_log) == len(globalstate.filtered_log)
    # it should have the same structure (columns!) without filtered_log's extra "Satisfied?"
    filtered_columns = set(globalstate.filtered_log.columns)
    filtered_columns.remove("Satisfied?") # will raise KeyError if Satisfied not present
    assert set(globalstate.current_log.columns) == filtered_columns
    
    # semantics check: For the exampleFile log, only case_id 101 and 114 have SAT
    # subtraces. They both also have events that are not included, so they should be both
    # SAT and NSAT. All others should be purely NSAT.
    _101_set = {"SAT","NSAT"}
    _114_set = {"SAT","NSAT"}
    for row in data:
        if row[globalstate.log_column_mapping["case_id"]] == "101":
            value = row["Satisfied?"]
            assert value in _101_set
            _101_set.remove(value)
        elif row[globalstate.log_column_mapping["case_id"]] == "114":
            value = row["Satisfied?"]
            assert value in _114_set
            _114_set.remove(value)
        else:
            assert row["Satisfied?"] == "NSAT"
    
    print("Okay\n")
    # show data (optional)
    # print(data)

    
def test_variants_endpoint_expect_error(
    save_and_restore_pm4py_table_after_test,
    ensure_fresh_globals
):
    # first check: category okay, but no evaluate
    response = client.get(ENDPOINT+"all-variants-of-case-A110")
    assert response.status_code == 400
    assert "need a filtered_log for this" in response.json()["detail"]
    
    # from this point onwards, we do have a non-empty filtered log
    csv_test_content = """
caseNr,actor,time,activity,additional_info
1,juan,2010-01-01 00:00:00,started,tree
"""
    globalstate.current_log = pd.read_csv(io.StringIO(csv_test_content))
    globalstate.log_column_mapping ={
        "case_id": "caseNr", "resource": "actor", "timestamp": "time", "activity":"activity"
    }
    
    response = client.get(ENDPOINT)
    data = response.json()
    # should have one entry that is SAT because default filter is everything is SAT
    assert len(data) == 1
    assert data[0][globalstate.log_column_mapping["case_id"]] == "1"
    assert data[0]["Satisfied?"] == "SAT"
    
    # call with a bad category
    response = client.get(ENDPOINT+"PUReSat-variants-of-case-1")
    assert response.status_code == 400
    assert "is not a valid category!" in response.json()["detail"]
    
    # call with a bad case_id
    response = client.get(ENDPOINT+"all-variants-of-case-2")
    assert response.status_code == 400
    assert "is a bad case_id" in response.json()["detail"]

    
def test_variants_endpoint(
    save_and_restore_pm4py_table_after_test,
    ensure_fresh_globals
):
    
    csv_test_content = """
caseNr,actor,time,activity,additional_info
1,Pablo,2010-01-01 00:00:00,started,tree
1,arnold,2010-01-02 00:00:00,finished,bush
2,Pablo,2010-01-03 00:00:00,started,
2,Pablo,2011-01-01 00:00:00,finished,stone
3,arnault,2011-01-02 00:00:00,started,bush
3,Michael,2011-01-03 00:00:00,finished,something
4,Angelo,2011-01-04 00:00:00,started,
4,Picasso,2012-01-01 00:00:00,finished,meat
5,Trump,2012-01-02 00:00:00,started,
5,Biden,2012-01-03 00:00:00,finished,food
5,Eva,2012-01-01 00:00:00,restarted,meat
6,,2012-01-02 00:00:00,started,
6,lee,2012-01-03 00:00:00,finished,food
""" 
    # properties of this test csv: All cases but case 5 are of the variant <started, finished>.
    # case 6 has a missing actor value though so we expect it to get thrown out by evaluate
    # as an invalid row and thus case 6 not to appear in the returned variants
    # notice. All variants should thus be {1,2,3,4}
    # Notice that Pablo is the actor for both events in case 2, and the actor for one event in
    # case 1. If our filter is one that discards ALL events where actor is Pablo, then 
    # case 2 should be pure_NSAT, case 1 mixed, and all others (3 and 4) pure_SAT
    
    globalstate.current_log = pd.read_csv(io.StringIO(csv_test_content))
    globalstate.log_column_mapping ={
        "case_id": "caseNr", "resource": "actor", "timestamp": "time", "activity":"activity"
    }
    
    response = client.put("/api/filter-rule/currently-active", json={
        "type_of_node": "leaf",
        "children": [],
        "filter_rule_name": "filter_event_attribute_values",
        "required_params": {
            "attribute_key": "actor",
            "values": ["Pablo"],
            "level": "event",
            "retain": False
        }
    })
    assert response.status_code == 204
    
    response = client.get(ENDPOINT+"expanded")
    data = response.json()
    assert response.status_code == 200
    assert len(data) == 12 # one row less than in original csv because of null value for case 6
    print(f"\n{data}\n")
    
    # check if internally, categories are saved right now
    assert globalstate.case_id_category_mapping["1"] == "mixed"
    assert globalstate.case_id_category_mapping["2"] == "pure_NSAT"
    for x in {"3","4","5","6"}:
        assert globalstate.case_id_category_mapping[x] == "pure_SAT"
        
    # case_id_categories endpoint can be called and is correct
    response = client.get(ENDPOINT+"case_id_categories")
    assert response.status_code == 200
    data = response.json()
    print(f"\n{data}\n")
        
    # since all cases 1-4 have same trace/variant, it should work for ALL these ref_case_ids
    # and produce the exact same results
    VALID_VARIANTS = {str(x) for x in {1,2,3,4}}
    for i in VALID_VARIANTS:
        
        # all
        response = client.get(ENDPOINT+"all-variants-of-case-"+i)
        data = response.json()
        assert response.status_code == 200
        assert len(data) == 4
        assert isinstance(data,list)
        assert set(data) == VALID_VARIANTS
        # check ASC ordering
        for j, value in enumerate(data):
            if j == (len(data)-1):
                break
            else:
                assert data[j+1] > value
        
        # mixed
        response = client.get(ENDPOINT+"mixed-variants-of-case-"+i)
        data = response.json()
        assert response.status_code == 200
        assert len(data) == 1
        assert isinstance(data,list)
        assert set(data) == {"1"}
        
        # pure_SAT
        response = client.get(ENDPOINT+"pure_SAT-variants-of-case-"+i)
        data = response.json()
        assert response.status_code == 200
        assert len(data) == 2
        assert isinstance(data,list)
        assert set(data) == {"3","4"}
        # check ASC ordering
        for j, value in enumerate(data):
            if j == (len(data)-1):
                break
            else:
                assert data[j+1] > value
        
        # pure_NSAT
        response = client.get(ENDPOINT+"pure_NSAT-variants-of-case-"+i)
        data = response.json()
        assert response.status_code == 200
        assert len(data) == 1
        assert isinstance(data,list)
        assert set(data) == {"2"}
        
    # extra test:ALL variants for cases 5 and 6 should only return themselves,since they are unique
    for i in {"5","6"}:
        response = client.get(ENDPOINT+"all-variants-of-case-"+i)
        data = response.json()
        assert response.status_code == 200
        assert len(data) == 1
        assert isinstance(data,list)
        assert set(data) == {i}
        
def test_trace_view_of_case_id(save_and_restore_pm4py_table_after_test,ensure_fresh_globals):
    csv_test_content = """
caseNr,actor,time,activity,additional_info
1,juan,2010-01-01 00:00:00,started,tree
1,arnold,2010-01-02 00:00:00,paused,bush
1,anna,2010-01-03 00:00:00,resumed,
2,Pablo,2011-01-01 00:00:00,started,stone
2,arnault,2011-01-02 00:00:00,continued,bush
2,Michael,2011-01-03 00:00:00,ended,something
2,Angelo,2011-01-04 00:00:00,reinstated,
3,Picasso,2012-01-01 00:00:00,started,meat
3,Trump,2012-01-02 00:00:00,continued,
3,biden,2012-01-03 00:00:00,ignored,food
3,biden,2012-01-04 00:00:00,ordered,food
4,Eva,2012-01-01 00:00:00,started,meat
4,,2012-01-02 00:00:00,continued,
4,lee,2012-01-03 00:00:00,ended,food
4,Ahmet,2012-01-04 00:00:00,restarted,
""" 
    # We overwrite this csv with identical content only lines swapped so that we can verify
    # actual sorting happens
    csv_test_content="""
caseNr,actor,time,activity,additional_info
1,arnold,2010-01-02 00:00:00,paused,bush
2,arnault,2011-01-02 00:00:00,continued,bush
4,Eva,2012-01-01 00:00:00,started,meat
1,anna,2010-01-03 00:00:00,resumed,
1,juan,2010-01-01 00:00:00,started,tree
2,Pablo,2011-01-01 00:00:00,started,stone
2,Angelo,2011-01-04 00:00:00,reinstated,
3,Picasso,2012-01-01 00:00:00,started,meat
3,biden,2012-01-04 00:00:00,ordered,food
4,Ahmet,2012-01-04 00:00:00,restarted,
3,Trump,2012-01-02 00:00:00,continued,
2,Michael,2011-01-03 00:00:00,ended,something
3,biden,2012-01-03 00:00:00,ignored,food
4,,2012-01-02 00:00:00,continued,
4,lee,2012-01-03 00:00:00,ended,food
"""
    globalstate.current_log = pd.read_csv(io.StringIO(csv_test_content))
    globalstate.log_column_mapping ={
        "case_id": "caseNr", "resource": "actor", "timestamp": "time", "activity":"activity"
    }
    
    # expect error when trying to call it before evaluate has been called
    response = client.get(ENDPOINT+"trace-view-of-case-3")
    assert response.status_code == 400
    assert "need a filtered_log for this endpoint" in response.json()["detail"]
    
    # evaluate 
    response = client.get(ENDPOINT)
    assert response.status_code == 200
    # should be all SAT with standard filter
    for row in response.json():
        assert row["Satisfied?"] == "SAT"
    response = client.get(ENDPOINT+"case_id_categories")
    data = response.json()
    assert response.status_code == 200
    for key in data:
        assert data[key] == "pure_SAT"
        
    # now, expect an error when calling with invalid case_id
    for i in {"0","aba","A-111"}:
        response = client.get(ENDPOINT+f"trace-view-of-case-{i}")
        assert response.status_code == 400
        assert f"{i} is not valid!" in response.json()["detail"]
        
    # expect correct outputs when calling with valid IDs
    for i in range(4):
        i = str(i+1)
        response = client.get(ENDPOINT+f"trace-view-of-case-{i}")
        assert response.status_code == 200
        data = response.json()
        print("\n")
        print(data)
        # right format
        expected_columns = {globalstate.log_column_mapping[x] for x in
                globalstate.REQUIRED_MAPPING_KEYS} | {"Satisfied?"} # set union
        assert isinstance(data,list)
        
        for entry in data:
            assert len(entry.keys()) == 5
            actual_columns = set(entry.keys())
            assert expected_columns == actual_columns
            
        # is it a trace? (does it all belong to same case_id)
        for j in range(len(data)):
            assert data[j][globalstate.log_column_mapping["case_id"]] == i
            
        # is it sorted ascending, timestamps wise?
        for index,j in enumerate(data):
            if index == (len(data) - 1):
                break
            else:
                assert data[index+1][globalstate.log_column_mapping["timestamp"]] >= (
                    j[globalstate.log_column_mapping["timestamp"]])
                    
        # is it complete? Or does filtered_log have MORE rows with this case_id?
        count = len(globalstate.filtered_log[globalstate.filtered_log[globalstate.log_column_mapping[
            "case_id"]] == i])
        assert count == len(data)

def test_breaking_point_feature_1(save_and_restore_pm4py_table_after_test,ensure_fresh_globals):
    csv_test_content="""
caseNr,actor,time,activity,additional_info
1,juan,2010-01-01 00:00:00,started,tree
1,arnold,2010-01-02 00:00:00,paused,bush
1,anna,2010-01-03 00:00:00,resumed,
1,Pablo,2011-01-01 00:00:00,started,stone
1,arnault,2011-01-02 00:00:00,continued,bush
1,Michael,2011-01-03 00:00:00,ended,something
1,Arnault,2011-01-03 00:00:01,restarted,
2,Angelo,2011-01-04 00:00:00,reinstated,
2,Picasso,2012-01-01 00:00:00,started,meat
2,Trump,2012-01-02 00:00:00,continued,
2,biden,2012-01-03 00:00:00,ignored,food
2,biden,2012-01-03 00:00:10,ended,food
2,Trump,2012-01-03 00:01:10,restarted,food
3,biden,2013-01-04 00:00:00,ordered,food
3,Eva,2013-01-05 00:00:00,started,meat
3,Eva,2013-01-05 00:00:10,ended,meat
3,Heinrich,2013-01-05 00:00:10,restarted,meat
3,,2013-01-06 00:00:00,continued,
3,Lee,2013-01-07 00:00:00,ended,food
3,Lee,2013-01-08 00:00:00,restarted,
"""
    globalstate.current_log = pd.read_csv(io.StringIO(csv_test_content))
    globalstate.log_column_mapping ={
        "case_id": "caseNr", "resource": "actor", "timestamp": "time", "activity":"activity"
    }
    
    # expect error when trying to call it before evaluate has been called
    response = client.get(ENDPOINT+"find-breaking-point-for-case-3")
    assert response.status_code == 400
    assert "need a filtered_log for this endpoint" in response.json()["detail"]
    
    # evaluate 
    response = client.get(ENDPOINT)
    assert response.status_code == 200
    
    # now, expect an error when calling with invalid case_id
    for i in {"0","aba","A-111"}:
        response = client.get(ENDPOINT+f"find-breaking-point-for-case-{i}")
        assert response.status_code == 400
        assert f"{i} is not valid!" in response.json()["detail"]
        
    # with standard filtering, all cases are pure_SAT. So even with existing case_ids expect error
    for i in {"1","2","3"}:
        response = client.get(ENDPOINT+f"find-breaking-point-for-case-{i}")
        assert response.status_code == 400
        assert "not valid, since its category is" in response.json()["detail"]
        
    # now set a time interval filter: case 1 should be pure_SAT, case 2 mixed,
    # and case 3 pure_NSAT, but also without satisfying prefix (completely out of range)
    response = client.put("/api/filter-rule/currently-active", json={
        "type_of_node": "leaf",
        "children": [],
        "required_params": {"mode": "events", "dt1":"2010-01-01 00:00:00",
                            "dt2":"2012-01-01 00:00:00"},
        "filter_rule_name": "filter_time_range"
    })
    assert response.status_code == 204
    
    # evaluate 
    response = client.get(ENDPOINT)
    assert response.status_code == 200
    
    # check case_id_category_mapping
    response = client.get(ENDPOINT+"case_id_categories")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 3
    assert data["1"] == "pure_SAT"
    assert data["2"] == "mixed"
    assert data["3"] == "pure_NSAT"
    
    # error on requesting 1
    response = client.get(ENDPOINT+f"find-breaking-point-for-case-1")
    assert response.status_code == 400
    assert "not valid, since its category is pure_SAT" in response.json()["detail"]
    
    # error on requesting 2
    response = client.get(ENDPOINT+f"find-breaking-point-for-case-2")
    assert response.status_code == 400
    assert "not valid, since its category is mixed" in response.json()["detail"]
    
    # success on requesting 3, should return the very first activity
    response = client.get(ENDPOINT+f"find-breaking-point-for-case-3")
    assert response.status_code == 200
    data = response.json()
    print(f"\nBreaking point:\n{data}")
    assert isinstance(data, dict)
    assert len(data) == 2 # two keys
    assert data["index_in_trace"] == 0
    assert data["activity_name"] == "ordered"
    
    
    # now set a more interesting filter: Filter_four_eyes principle. Let's say the same resource/
    # actor may not both end something and restart it. THis should only flag case_id 3 as NSAT
    # since 'Lee' does both of it. Breaking point works correctly when it returns 'restarted'
    # as the breaking activity.
    response = client.put("/api/filter-rule/currently-active", json={
        "type_of_node": "leaf",
        "children": [],
        "required_params": {"activity1":"ended", "activity2":"restarted","keep_violations":False},
        "filter_rule_name": "filter_four_eyes_principle"
    })
    assert response.status_code == 204
    
    # evaluate 
    response = client.get(ENDPOINT+"expanded")
    data = response.json()
    assert response.status_code == 200
    #print(f"\n\nEvaluate:\n{data}\n\n")
    
    # check case_id_category_mapping
    response = client.get(ENDPOINT+"case_id_categories")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 3
    assert data["1"] == "pure_SAT"
    assert data["2"] == "pure_SAT"
    assert data["3"] == "pure_NSAT"
    
    # success on requesting 3, should return the last activity "restarted"
    response = client.get(ENDPOINT+f"find-breaking-point-for-case-3")
    assert response.status_code == 200
    data = response.json()
    print(f"\nBreaking point:\n{data}")
    assert isinstance(data, dict)
    assert len(data) == 2 # two keys
    assert data["index_in_trace"] == 5 # because one row with NULL value is thrown out by cleaning
    assert data["activity_name"] == "restarted"
    
    
def test_breaking_point_feature_2(save_and_restore_pm4py_table_after_test,ensure_fresh_globals):
    csv_test_content="""
caseNr,actor,time,activity,additional_info
1,juan,2010-01-01 00:00:00,started,tree
1,arnold,2010-01-02 00:00:00,paused,bush
1,anna,2010-01-03 00:00:00,resumed,
1,Pablo,2011-01-01 00:00:00,started,stone
1,arnault,2011-01-02 00:00:00,continued,bush
1,Michael,2011-01-03 00:00:00,ended,something
1,Arnault,2011-01-03 00:00:01,restarted,
2,Angelo,2011-01-04 00:00:00,reinstated,
2,Picasso,2012-01-01 00:00:00,started,meat
2,Trump,2012-01-02 00:00:00,continued,
2,biden,2012-01-03 00:00:00,ignored,food
2,biden,2012-01-03 00:00:10,ended,food
2,Trump,2012-01-03 00:01:10,restarted,food
3,Obama,2013-01-03 00:01:10,ignored,stuff
"""
    # this log has the following interesting property: "started" is done by two resources in case 1
    # but  done only once in case 2. Not done at all in case 3.
    # We use test filter activity_done_different_resources with retain_violations=False,
    # which essentially keeps all the cases where "started" was NOT done by different resources
    # thus, for case 1, we expect the breaking point to be the first time "started" was done by
    # someone else (namely Pablo)
    globalstate.current_log = pd.read_csv(io.StringIO(csv_test_content))
    globalstate.log_column_mapping ={
        "case_id": "caseNr", "resource": "actor", "timestamp": "time", "activity":"activity"
    }
    
    response = client.put("/api/filter-rule/currently-active", json={
        "type_of_node": "leaf",
        "children": [],
        "required_params": {"activity": "started", "keep_violations": False},
        "filter_rule_name": "filter_activity_done_different_resources"
    })
    assert response.status_code == 204
    
    # evaluate 
    response = client.get(ENDPOINT)
    assert response.status_code == 200
    
    # check case_id_category_mapping
    response = client.get(ENDPOINT+"case_id_categories")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 3
    assert data["1"] == "pure_NSAT"
    assert data["2"] == "pure_SAT"
    assert data["3"] == "pure_SAT"
    
    # now check breaking point for case 1
    response = client.get(ENDPOINT+f"find-breaking-point-for-case-1")
    assert response.status_code == 200
    data = response.json()
    print(f"\nBreaking point:\n{data}")
    assert isinstance(data, dict)
    assert len(data) == 2 # two keys
    assert data["index_in_trace"] == 3
    assert data["activity_name"] == "started"