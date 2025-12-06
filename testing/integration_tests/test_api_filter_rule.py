import pathlib
import pandas as pd
import pytest
import copy
import io

import backend.services.globalstate as globalstate
from fastapi.testclient import TestClient
from backend.main import app
from backend.services.filter_rule_structure import Filter_Rule, Extended_Filter_Rule

client = TestClient(app)
TEST_DIR = pathlib.Path(__file__).parents[1] / "test_files"
BASE_ENDPOINT = "/api/filter-rule"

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
def valid_test_filter():
    return Extended_Filter_Rule(
        type_of_node = "And",
        required_params = {},
        filter_rule_name = "",
        children = [
            Extended_Filter_Rule(
                type_of_node = "leAf",
                filter_rule_name = "filter_prefixes",
                children = [],
                required_params = {"activity": "a", "strict": True, "first_or_last": "first"}
            ),
            Extended_Filter_Rule(
                type_of_node = "leAf",
                children = [],
                filter_rule_name = "filter_variants_by_coverage_percentage",
                required_params = {"min_coverage_percentage": 0.4}
            )
        ]
    )
    
@pytest.fixture
def invalid_test_filter_dict():
    return {
        "type_of_node": "And",
        "required_params": {},
        "filter_rule_name": "",
        "children": [
            {
                "type_of_node": "leAf",
                "filter_rule_name": "filter_prefixes",
                "children": [],
                "required_params": {"activity": "a", "strict": True, "first_or_last": "firstttttttttttt"}
            },
            {
                "type_of_node": "leAf",
                "children": [],
                "filter_rule_name": "filter_variants_by_coverage_percentage",
                "required_params": {"min_coverage_percentageeeeeeeeeeeeeeeeeeeeeeeeeeeee": 0.4}
            }
        ]
    }
    
@pytest.fixture
def non_empty_current_log():
    csv_test_content="""
a,b
0,1
"""
    globalstate.current_log = pd.read_csv(io.StringIO(csv_test_content))
    yield
    globalstate.current_log = pd.DataFrame()
    
def test_can_get_currently_active_even_before_first_put():
    print("\n")
    """Should be default values"""
    response = client.get(BASE_ENDPOINT+"/currently-active")
    data = response.json()
    print(data)
    # assert successful return
    assert response.status_code == 200
    # assert response is of correct type and  has base filter as expected
    fr = Filter_Rule(**data)
    assert fr.type_of_node == "leaf"
    assert fr.filter_rule_name == "no_filter_at_all"
    
    response = client.get(BASE_ENDPOINT+"/currently-active-with-parameters")
    data = response.json()
    print(data)
    # assert successful return
    assert response.status_code == 200
    # assert response is of correct type and  has base filter as expected
    efr = Extended_Filter_Rule(**data)
    assert efr.type_of_node == "leaf"
    assert efr.filter_rule_name == "no_filter_at_all"
    assert len(efr.required_params) == 1
    assert efr.required_params["all_cases_satisfy_this_rule"] == True
   
def test_cant_update_currently_active_on_empty_current_log(valid_test_filter):
    response = client.put(BASE_ENDPOINT+"/currently-active", 
        # need to model dump because test client auto conversion to JSON expects Python dict
        json = valid_test_filter.model_dump()
        )
    assert response.status_code == 400
    assert "Log must be uploaded before" in response.json()["detail"]
    
def test_cant_store_user_filter_on_empty_current_log(valid_test_filter):
    response = client.post(BASE_ENDPOINT+"/store-new-user-filter",
            json = valid_test_filter.model_dump())
    assert response.status_code == 400
    assert "Log must be uploaded before posting" in response.json()["detail"]

def test_can_update_currently_active_with_correct_rule(valid_test_filter, non_empty_current_log):
    print("\n")
    response = client.put(BASE_ENDPOINT+"/currently-active", 
        # need to model dump because test client auto conversion to JSON expects Python dict
        json = valid_test_filter.model_dump()
        )
        
    assert response.status_code == 204 # successful update
    
    # can we now get the currently-active-with-parameters and it's the same?
    get_with_params_response = client.get(BASE_ENDPOINT+"/currently-active-with-parameters")
    assert get_with_params_response.status_code == 200
    returned_efr = Extended_Filter_Rule(**get_with_params_response.json())
    assert returned_efr == valid_test_filter
    
    # is the currently active right?
    get_response = client.get(BASE_ENDPOINT+"/currently-active")
    assert get_response.status_code == 200
    returned_fr = Filter_Rule(**get_response.json())
    assert returned_fr == valid_test_filter.to_regular_Filter_Rule()
    
def test_get_error_on_bad_filter_syntax(invalid_test_filter_dict, non_empty_current_log):
    print("\n")
    response = client.put(BASE_ENDPOINT+"/currently-active", json = invalid_test_filter_dict)
        
    assert response.status_code == 400 # bad request
    print(response.json())
    print("\n")
   
def _give_default_values(expected_type):
    """
    types in lookup_table:
    {<class 'int'>, <class 'str'>, 'list_or_set_of_str', 'tuple_of_two_str',
    'list_of_tuples_of_str', 'datetime_str', 'list_of_lists_of_str', 'first_or_last_str',
    <class 'bool'>, <class 'float'>, 'cases_or_events_str', 'case_or_event_str',
    'list_of_tuples_of_two_str', 'mode_str'}
    """
    if expected_type in {str, bool, float, int}:
        # the following will always return a valid expected_type object
        return expected_type(1)
    else:
        return 5
        
def test_all_custom_pydantic_validators(non_empty_current_log):
    """
    We have certain custom types needed for our pm4py functions. We check if they give
    appropriate error messages. They all should trigger when we pass an int to them, 
    so we use that for testing. (See helper function _give_default_values
    """
    print("\n")
    
    gplt = globalstate.pm4py_lookup_table
    for key in gplt:
        # skip this rule if it has no interesting parameters
        if all({True if gplt[key]["required_params_types"][x] in {str, bool, float, int} else False
            for x in gplt[key]["required_params_types"]}):
                continue
                
        print(f"Checking bad params for rule: {key}")
        # construct required_params with default values, which are wrong for custom types
        params = {k: _give_default_values(v) for k,v in gplt[key]["required_params_types"].items()}
        
        test_filter_dict = {
            "type_of_node": "leaf",
            "children": [],
            "filter_rule_name": key,
            "required_params": params
        }
        
        response = client.put(BASE_ENDPOINT+"/currently-active", json = test_filter_dict)
        print(f"{response.json()}\n")
        assert response.status_code == 400
        assert "was of wrong type and not convertible to" in response.json()["detail"]
    
def test_overview():
    #print("\n")
    response = client.get(BASE_ENDPOINT+"/overview-of-all-rules")
    assert response.status_code == 200 # successful return
    data = response.json()
    assert len(data) == len(globalstate.pm4py_lookup_table) # do we have entries for all rules?
    #print(data) # the easiest way to verify correct structure here is to look at the overview
    #             JSON in the console..
 
 
def test_list_of_five_user_filters(
    valid_test_filter,
    invalid_test_filter_dict, 
    non_empty_current_log
    ):
    
    print("\n")
    
    for x in {-1,5,100}:
        response_1 = client.get(BASE_ENDPOINT+f"/user-filter/{x}")
        response_2 = client.delete(BASE_ENDPOINT+f"/user-filter/{x}")
        response_3 = client.put(BASE_ENDPOINT+f"/replace-currently-active-with-stored-filter/{x}")
        print(f"{response_1.json()}\n")
        assert response_1.status_code == response_2.status_code == response_3.status_code == 400
        for y in [response_1, response_2, response_3]:
            assert "out of bounds" in y.json()["detail"]
            
    # returned list should always be size five even if it contains only null values
    returned_list_response = client.get(BASE_ENDPOINT+"/list-of-user-filters")
    data = returned_list_response.json()
    print(f"{data}\n")
    assert len(data) == 5
    
    # error on wanting to get 2nd entry in list
    response = client.get(BASE_ENDPOINT+"/user-filter/1")
    assert response.status_code == 400
    print(response.json()["detail"])
    print("\n")
    
    # after adding five entries to list no more entries can be added
    for i in range(5):
        # this also tests valid filters can be added
        response = client.post(BASE_ENDPOINT+"/store-new-user-filter",
            json = valid_test_filter.model_dump())
        assert response.status_code == 201
        # print one time to see location header
        if i==0:
            print(response.headers["location"])
            print("\n")
        
    # adding now should produce bad request
    response = client.post(BASE_ENDPOINT+"/store-new-user-filter", json = valid_test_filter.model_dump())
    data = response.json()
    print(f"{data}\n\n{(client.get(BASE_ENDPOINT+"/list-of-user-filters")).json()}\n")
    assert response.status_code == 400
    assert "Only five filters can be saved at a time" in response.json()["detail"]
    
    # can we NOW get 2nd entry in list?
    response = client.get(BASE_ENDPOINT+"/user-filter/1")
    assert response.status_code == 200
    print(f"{response}\n{response.json()}\n")
    
    # now test: Can we replace currently active with stored?
    response = client.put(BASE_ENDPOINT+"/replace-currently-active-with-stored-filter/0")
    assert response.status_code == 204
    response = client.get(BASE_ENDPOINT+"/currently-active-with-parameters")
    #print(f"{response.json()}\n")
    assert response.status_code == 200
    assert response.json() == valid_test_filter.model_dump()
    response = client.get(BASE_ENDPOINT+"/currently-active")
    assert response.status_code == 200
    assert response.json() == valid_test_filter.to_regular_Filter_Rule().model_dump()
    
    # delete all entries
    for i in range(5):
        response = client.delete(BASE_ENDPOINT+f"/user-filter/{i}")
        assert response.status_code == 204 # successful
    # now deletion should no longer be possible
    for i in range(5):
        response = client.delete(BASE_ENDPOINT+f"/user-filter/{i}")
        assert response.status_code == 400
        assert "the entry for this index is already empty" in response.json()["detail"]
        
    # finally, we cant add an invalid filter to list
    response = client.post(BASE_ENDPOINT+"/store-new-user-filter", json = invalid_test_filter_dict)
    assert response.status_code == 422
    print(f"{response.json()}\n")

    # also, leafs need to be unique
    valid_but_same_leaves = copy.deepcopy(valid_test_filter)
    valid_but_same_leaves.children[1] = valid_but_same_leaves.children[0]
    response = client.post(BASE_ENDPOINT+"/store-new-user-filter", json = valid_but_same_leaves.model_dump())
    assert response.status_code == 400
    assert "Filter rule is not well-formed" in response.json()["detail"]
    print(f"{response.json()}\n")
    
    # take a final look at list: after all these operations, should still be size 5 with nulls
    ls = (client.get(BASE_ENDPOINT+"/list-of-user-filters")).json()
    assert len(ls) == 5
    print(f"{ls}\n")
    
def test_error_on_bad_attribute_key(non_empty_current_log):
    filter_dict = { # should be well-formed apart from non-existent attribute_key
        "type_of_node": "leaf",
        "children": [],
        "filter_rule_name": "filter_log_relative_occurrence_event_attribute",
        "required_params": {
            "min_relative_stake": 0.1,
            "attribute_key": "c",
            "level": "cases"
        }
    }
    
    # should not be able to put this filter as new currently_active
    response = client.put(BASE_ENDPOINT+"/currently-active", json = filter_dict)
    assert response.status_code == 400
    assert "is not a valid attribute_key!" in response.json()["detail"]
    
    # should also not be able to store this filter
    response = client.post(BASE_ENDPOINT+"/store-new-user-filter",json = filter_dict)
    assert response.status_code == 400
    assert "is not a valid attribute_key!" in response.json()["detail"]
    
def test_success_on_good_attribute_key(non_empty_current_log):
    filter_dict = { # "b" is a valid column name
        "type_of_node": "leaf",
        "children": [],
        "filter_rule_name": "filter_log_relative_occurrence_event_attribute",
        "required_params": {
            "min_relative_stake": 0.1,
            "attribute_key": "b",
            "level": "cases"
        }
    }
    
    # should be able to put this filter as new currently_active
    response = client.put(BASE_ENDPOINT+"/currently-active", json = filter_dict)
    assert response.status_code == 204
    
    # should be able to store this filter
    response = client.post(BASE_ENDPOINT+"/store-new-user-filter",json = filter_dict)
    assert response.status_code == 201
    