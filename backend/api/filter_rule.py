"""
This module offers endpoints in relation to filtering rules. Can be used to get or set
the currently active filtering rule as well as get an overview of the offered pm4py filtering rules
and their description.
"""

import copy

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError

import backend.services.globalstate as globalstate
from backend.services.filter_rule_structure import Extended_Filter_Rule, Filter_Rule

router = APIRouter(prefix="/api/filter-rule", tags=["filter-rule"])


@router.get("/currently-active", response_model=Filter_Rule)
def get_currently_active():
    """
    This get route returns the JSON object of the currently_active_filter, which is a pydantic
    model of the type Filter_Rule, which contains three fields:

    - type_of_node: str (in {"leaf","and","or","not"})
    - filter_rule_name: str ("" empty string for non-leafs)
    - children: List[Filter_Rule] (empty list for leafs)

    It's recursive, if there are children they will be Filter_Rules also.
    This route can be requested even when prior to this no currently_active_filter has been posted,
    because with our design there is always a default currently_active_filter in the beginning.
    """
    return globalstate.currently_active_filter


@router.get("/currently-active-with-parameters", response_model=Extended_Filter_Rule)
def get_currently_active_with_params():
    """
    This get route returns the JSON object of the currently_active_filter with its currently
    mapped params, which is a pydantic model of the type Extended_Filter_Rule.

    Note that required_params here is the param_mapping as it is currently saved by the backend
    for this rule and as it will be applied when calling the evaluate endpoint.
    This route can be requested even when prior to this no currently_active_filter has been posted,
    because with our design there is always a default currently_active_filter in the beginning.

    An Extended_Filter_Rule object is a recursive data structure and basically a tree node, where
    the full tree/filter is represented by the root node. Each node must have a key
    - "type_of_node" in {"leaf", "not", "and", "or"} (case-insensitive, "leaf"=="LeAf"=="LEAF")
    - "filter_rule_name" , a string that is either "" (empty string) for non-leaf Filter_Rule
        nodes; or for leafs must be the exact name of a filter function which is included
        in our overview object
    - "required_params" , which is a dict/ mapping of the required parameters and their values
        (must be empty for non-leafs!)
    - "children" , which must be a list/JSON array of Extended_Filter_Rule objects. Note that
        the value of "children" must be logically consistent with "type_of_node":
        - "leaf" nodes must have no children (empty list)
        - "not" nodes  must have one child (list with one entry)
        - "and" nodes must have two children (list with two entries)
        - "or" nodes must have two children (list with two entries)

    Here is an example of a valid JSON Extended_Filter_Rule representation:

        {
            "type_of_node": "And",
            "filter_rule_name": "",
            "required_params": {},
            "children": [
                {
                "type_of_node": "NOT",
                "filter_rule_name": "",
                "required_params": {},
                "children": [
                    {
                    "type_of_node": "leaf",
                    "filter_rule_name": "filter_activity_done_different_resources",
                    "required_params": {"activity": "some_activity", "keep_violations": true},
                    "children": []
                    }
                ]
                },
                {
                "type_of_node": "leAF",
                "filter_rule_name": "filter_four_eyes_principle",
                "required_params": {"activity1": "some_activity", "activity2": "another_activity",
                    "keep_violations": false},
                "children": []
                }
            ]
        }
    """

    return globalstate.currently_active_filter_with_params


def _update_pm4py_lookup_table(efr: Extended_Filter_Rule):
    """
    This helper functions assumes that efr is a valid Extended_Filter_Rule and therefore has clean
    and valid parameter data. This function then recursively writes all parameter values into our
    global pm4py_lookup_table so that the mapped values of needed parameters are updated.
    """
    if (efr.type_of_node == "and") or (efr.type_of_node == "or"):
        _update_pm4py_lookup_table(efr.children[0])
        _update_pm4py_lookup_table(efr.children[1])
    elif efr.type_of_node == "not":
        _update_pm4py_lookup_table(efr.children[0])
    else:  # must be a leaf node now
        globalstate.pm4py_lookup_table[efr.filter_rule_name]["required_params_mapping"].update(
            efr.required_params
        )


@router.put("/currently-active", status_code=204)
def update_currently_active(payload: dict):
    """
    This put route requires a dict-like JSON of the filter rule that should replace/update
    the currently_active_filter. Specifically, the payload should have the Extended_Filter_Rule
    object structure (Filter_Rule extended with values for the required parameters).
    The required parameters as well as available filter rule names can be seen by the frontend by
    first calling the GET /api/filter-rule/overview-of-all-rules ENDPOINT. The filter rule names
    are the keys of that object on the highest level.

    An Extended_Filter_Rule object is a recursive data structure and basically a tree node, where
    the full tree/filter is represented by the root node. Each node must have a key
    - "type_of_node" in {"leaf", "not", "and", "or"} (case-insensitive, "leaf"=="LeAf"=="LEAF")
    - "filter_rule_name" , a string that is either "" (empty string) for non-leaf Filter_Rule
        nodes; or for leafs must be the exact name of a filter function which is included
        in our overview object
    - "required_params" , which is a dict/ mapping of the required parameters and their values
        (must be empty for non-leafs!)
    - "children" , which must be a list/JSON array of Extended_Filter_Rule objects. Note that
        the value of "children" must be logically consistent with "type_of_node":
        - "leaf" nodes must have no children (empty list)
        - "not" nodes  must have one child (list with one entry)
        - "and" nodes must have two children (list with two entries)
        - "or" nodes must have two children (list with two entries)

    Here is an example of a valid JSON Extended_Filter_Rule representation:

        {
            "type_of_node": "And",
            "filter_rule_name": "",
            "required_params": {},
            "children": [
                {
                "type_of_node": "NOT",
                "filter_rule_name": "",
                "required_params": {},
                "children": [
                    {
                    "type_of_node": "leaf",
                    "filter_rule_name": "filter_activity_done_different_resources",
                    "required_params": {"activity": "some_activity", "keep_violations": true},
                    "children": []
                    }
                ]
                },
                {
                "type_of_node": "leAF",
                "filter_rule_name": "filter_four_eyes_principle",
                "required_params": {"activity1": "some_activity", "activity2": "another_activity",
                    "keep_violations": false},
                "children": []
                }
            ]
        }
    """

    try:
        efr = Extended_Filter_Rule(**payload)
        efr.are_leaf_filter_rules_unique()
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=f"Wrong payload format: {ve}")
    except ValidationError as ve:
        raise HTTPException(status_code=422, detail=ve.errors())

    # if we are here, efr is successfully instantiated as an Extended_Filter_Rule object.
    # this means that all the heavy validation lifting is already done, the payload is
    # well-formed and we have validated correct types for all required_parameters
    # now all that is left to do is update our pm4py_lookup_table with the given parameter values,
    # and then finally to update the global currently_active_filter

    _update_pm4py_lookup_table(efr)
    globalstate.currently_active_filter = efr.to_regular_Filter_Rule()
    globalstate.currently_active_filter_with_params = efr


def _reduced_view_of_table_entry(d: dict):
    res_dict = {
        key: copy.deepcopy(val)
        for key, val in d.items()
        if (key not in {"required_params_mapping", "callable"})
    }
    # to make it JSON serializable we need to stringify all types
    for param in res_dict["required_params_types"]:
        res_dict["required_params_types"][param] = str(res_dict["required_params_types"][param])

    return res_dict


@router.get("/overview-of-all-rules")
def get_overview():
    """
    This route returns a view of the pm4py_lookup_table that is reduced to what is interesting for
    the frontend. Note that the description strings include linebreaks (\\n) that should be obeyed
    by the frontend rendering because they are needed for a nice clean structure of the
    description.
    Also note that required_params_types is only there as a reference; the required name, input
    and format/type for each needed parameter is fully explained to the user in the description
    string. Also, required_params_types includes standard Python types like 'bool', but also
    custom types which are strings such as "first_or_last_str" which are used by the backend for
    custom validation purposes.

    Specifically, the JSON that gets returned will look like this:


        {"filter_1_name":
            {"description" : str,
             "required_params_types": dict{ "requiredParam" : type }
            },
         "filter_2_name":
            ...
        }

    """
    return {k: _reduced_view_of_table_entry(v) for k, v in globalstate.pm4py_lookup_table.items()}


def _check_filter_id(filter_id: int):
    """
    this helper function simply checks whether the filter_id is potentially valid.
    """
    if (filter_id < 0) or (filter_id > 4):
        raise HTTPException(
            status_code=400,
            detail=f"filter_id {filter_id} is out of bounds! Must "
            "be between 0 and 4, inclusive.",
        )
    else:
        return


def _find_first_None(ls: list) -> int:
    # return index i if ls[i] is None
    for i in range(len(ls)):
        if ls[i] is None:
            return i
    # return default return -1 if no None was found
    return -1


@router.get("/user-filter/{filter_id}", response_model=Extended_Filter_Rule)
def get_user_filter(filter_id: int):
    """
    returns user filter with index filter_id from our list_of_user_filters, if existent (not null).
    The list can store five entries at max, and the filter_id is the index of the filter in the
    list, if existent. The internal logic is such that the same filter_id that was returned in
    the "POST /api/filter-rule/store-new-user-filter" ENDPOINT can always be used to get that user
    filter, regardless of whether other entries have been deleted in the meanwhile.

    A User filter is an Extended_Filter_Rule object.
    An Extended_Filter_Rule object is a recursive data structure and basically a tree node, where
    the full tree/filter is represented by the root node. Each node must have a key
    - "type_of_node" in {"leaf", "not", "and", "or"} (case-insensitive, "leaf"=="LeAf"=="LEAF")
    - "filter_rule_name" , a string that is either "" (empty string) for non-leaf Filter_Rule
        nodes; or for leafs must be the exact name of a filter function which is included
        in our overview object
    - "required_params" , which is a dict/ mapping of the required parameters and their values
        (must be empty for non-leafs!)
    - "children" , which must be a list/JSON array of Extended_Filter_Rule objects. Note that
        the value of "children" must be logically consistent with "type_of_node":
        - "leaf" nodes must have no children (empty list)
        - "not" nodes  must have one child (list with one entry)
        - "and" nodes must have two children (list with two entries)
        - "or" nodes must have two children (list with two entries)

    Here is an example of a valid JSON Extended_Filter_Rule representation:

        {
            "type_of_node": "And",
            "filter_rule_name": "",
            "required_params": {},
            "children": [
                {
                "type_of_node": "NOT",
                "filter_rule_name": "",
                "required_params": {},
                "children": [
                    {
                    "type_of_node": "leaf",
                    "filter_rule_name": "filter_activity_done_different_resources",
                    "required_params": {"activity": "some_activity", "keep_violations": true},
                    "children": []
                    }
                ]
                },
                {
                "type_of_node": "leAF",
                "filter_rule_name": "filter_four_eyes_principle",
                "required_params": {"activity1": "some_activity", "activity2": "another_activity",
                    "keep_violations": false},
                "children": []
                }
            ]
        }
    """

    _check_filter_id(filter_id)
    if globalstate.list_of_user_filters[filter_id] is None:
        raise HTTPException(
            status_code=400, detail=f"There is currently no filter stored at " f"index {filter_id}."
        )
    else:
        return globalstate.list_of_user_filters[filter_id]


@router.post("/store-new-user-filter", status_code=201)
def add_user_filter_to_list(efr: Extended_Filter_Rule, request: Request):
    """
    this route can be called with an Extended_Filter_Rule parameter. If it is well-formed and the
    list_of_user_filters still has room (less than five entries currently), the Extended_Filter_Rule
    will get saved.

    The required parameters as well as available filter rule names can be seen by the frontend by
    first calling the GET /api/filter-rule/overview-of-all-rules ENDPOINT. The filter rule names
    are the keys of that object on the highest level.

    An Extended_Filter_Rule object is a recursive data structure and basically a tree node, where
    the full tree/filter is represented by the root node. Each node must have a key
    - "type_of_node" in {"leaf", "not", "and", "or"} (case-insensitive, "leaf"=="LeAf"=="LEAF")
    - "filter_rule_name" , a string that is either "" (empty string) for non-leaf Filter_Rule
        nodes; or for leafs must be the exact name of a filter function which is included
        in our overview object
    - "required_params" , which is a dict/ mapping of the required parameters and their values
        (must be empty for non-leafs!)
    - "children" , which must be a list/JSON array of Extended_Filter_Rule objects. Note that
        the value of "children" must be logically consistent with "type_of_node":
        - "leaf" nodes must have no children (empty list)
        - "not" nodes  must have one child (list with one entry)
        - "and" nodes must have two children (list with two entries)
        - "or" nodes must have two children (list with two entries)

    Here is an example of a valid JSON Extended_Filter_Rule representation:

        {
            "type_of_node": "And",
            "filter_rule_name": "",
            "required_params": {},
            "children": [
                {
                "type_of_node": "NOT",
                "filter_rule_name": "",
                "required_params": {},
                "children": [
                    {
                    "type_of_node": "leaf",
                    "filter_rule_name": "filter_activity_done_different_resources",
                    "required_params": {"activity": "some_activity", "keep_violations": true},
                    "children": []
                    }
                ]
                },
                {
                "type_of_node": "leAF",
                "filter_rule_name": "filter_four_eyes_principle",
                "required_params": {"activity1": "some_activity", "activity2": "another_activity",
                    "keep_violations": false},
                "children": []
                }
            ]
        }
    """

    index = _find_first_None(globalstate.list_of_user_filters)
    if index == -1:
        raise HTTPException(
            status_code=400,
            detail="Only five filters can be saved at a time, " "please delete an old one first.",
        )
    else:
        try:
            efr.are_leaf_filter_rules_unique()
        except ValueError as ve:
            raise HTTPException(status_code=400, detail=f"Filter rule is not well-formed: {ve}")
        globalstate.list_of_user_filters[index] = efr
        location = str(request.url_for("get_user_filter", filter_id=index))

        return JSONResponse(content={"id": index}, headers={"Location": location}, status_code=201)


@router.get("/list-of-user-filters")
def get_list_of_user_filters():
    """
    Returns the currently saved list of user filters of the Extended_Filter_Rule type.
    Contains NULL Values for every spot in the 5-entry list that is currently empty.

    An Extended_Filter_Rule object is a recursive data structure and basically a tree node, where
    the full tree/filter is represented by the root node. Each node must have a key
    - "type_of_node" in {"leaf", "not", "and", "or"} (case-insensitive, "leaf"=="LeAf"=="LEAF")
    - "filter_rule_name" , a string that is either "" (empty string) for non-leaf Filter_Rule
        nodes; or for leafs must be the exact name of a filter function which is included
        in our overview object
    - "required_params" , which is a dict/ mapping of the required parameters and their values
        (must be empty for non-leafs!)
    - "children" , which must be a list/JSON array of Extended_Filter_Rule objects. Note that
        the value of "children" must be logically consistent with "type_of_node":
        - "leaf" nodes must have no children (empty list)
        - "not" nodes  must have one child (list with one entry)
        - "and" nodes must have two children (list with two entries)
        - "or" nodes must have two children (list with two entries)

    Here is an example of a valid JSON Extended_Filter_Rule representation:

        {
            "type_of_node": "And",
            "filter_rule_name": "",
            "required_params": {},
            "children": [
                {
                "type_of_node": "NOT",
                "filter_rule_name": "",
                "required_params": {},
                "children": [
                    {
                    "type_of_node": "leaf",
                    "filter_rule_name": "filter_activity_done_different_resources",
                    "required_params": {"activity": "some_activity", "keep_violations": true},
                    "children": []
                    }
                ]
                },
                {
                "type_of_node": "leAF",
                "filter_rule_name": "filter_four_eyes_principle",
                "required_params": {"activity1": "some_activity", "activity2": "another_activity",
                    "keep_violations": false},
                "children": []
                }
            ]
        }
    """

    return globalstate.list_of_user_filters


@router.delete("/user-filter/{filter_id}", status_code=204)
def delete_user_filter(filter_id: int):
    """
    deletes user_filter with index filter_id from our list_of_user_filters. The list can store
    five entries at max, and the filter_id is the index of the filter in the list, if existent.
    """
    _check_filter_id(filter_id)
    if globalstate.list_of_user_filters[filter_id] is None:
        raise HTTPException(
            status_code=400,
            detail=f"No need to delete filter with index "
            f"{filter_id}, the entry for this index is already empty!",
        )
    else:
        globalstate.list_of_user_filters[filter_id] = None


@router.put("/replace-currently-active-with-stored-filter/{filter_id}", status_code=204)
def swap_currently_active(filter_id: int):
    """
    this route replaces the current active filter with the one stored in our list_of_user_filters
    at index filter_id, provided filter_id is a valid, non-empty index.
    """
    _check_filter_id(filter_id)
    if globalstate.list_of_user_filters[filter_id] is None:
        raise HTTPException(
            status_code=400,
            detail="Cant replace currently active filter since "
            f"there is no filter stored at index {filter_id}.",
        )
    else:
        update_currently_active(globalstate.list_of_user_filters[filter_id].model_dump())
