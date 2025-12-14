"""
This module defines the recursive data structure for filter_rules.
We use Pydantic for validation.
"""

from __future__ import annotations

import copy
from datetime import datetime
from typing import List

import pandas as pd
from pydantic import BaseModel, field_validator, model_validator

import backend.services.pm4py_lookup as pm4py_lookup

pm4py_lookup_table = pm4py_lookup.pm4py_lookup_table
VALID_NODE_TYPES = {"leaf", "and", "or", "not"}


class Filter_Rule(BaseModel):
    """
    A Filter_Rule object is a recursive data structure and basically a tree node, where
    the full tree is represented by the root node. Each node must have a type_of_node in
    VALID_NODE_TYPES, a filter_rule_name that is either "" (empty string for non-leafs)
    or included in our pm4py_lookup_table (for leaf nodes) and
    a list of children (of type Filter_Rule). For 'leaf', this list must be empty, for 'not'
    the list should contain one entry only, and for 'and' and 'or' the list must contain
    two entries. We enforce/ validate these structures with the help of pydantic's validators,
    which will recursively check each node and all its children for correct structure.
    This means whenever we try to instantiate a 'Filter_Rule' object we get validation and a
    ValueError should the structure not be correct.
    """

    type_of_node: str
    filter_rule_name: str
    # writing it like this will allow Pydantic's recursive checking of this data structure
    children: List["Filter_Rule"]

    @field_validator("type_of_node", mode="before")
    def normalize_lowercase(cls, value):
        # "Leaf" -> "leaf", "AND " -> "and"
        return value.lower().strip() if isinstance(value, str) else value

    @field_validator("type_of_node")
    def check_valid_type(cls, value):
        if value not in VALID_NODE_TYPES:
            raise ValueError(f"type_of_node must be in {VALID_NODE_TYPES}!")
        return value

    @field_validator("filter_rule_name")
    def check_valid_name(cls, value):
        if value not in (set(pm4py_lookup_table.keys()) | {""}):
            raise ValueError(f"This is not a valid filter_rule_name: {value}")
        return value

    @model_validator(mode="after")
    def are_children_valid(self):
        if (self.type_of_node == "leaf") and self.children:
            raise ValueError("Leaf nodes cant have any children!")
        elif (self.type_of_node == "not") and (len(self.children) != 1):
            raise ValueError("Not nodes must have exactly one child!")
        elif self.type_of_node in {"and", "or"}:
            if len(self.children) != 2:
                raise ValueError("And/Or nodes must have exactly two children!")

        # if we are here, no problem
        return self

    @model_validator(mode="after")
    def is_filter_rule_name_valid(self):
        if (self.type_of_node == "leaf") and (self.filter_rule_name == ""):
            raise ValueError("Leaf nodes must have a non-empty filter_rule_name!")
        elif (self.type_of_node != "leaf") and (self.filter_rule_name != ""):
            raise ValueError('Non-leaf nodes must have an empty string "" as filter_rule_name!')

        return self

    @classmethod
    def _recursive_helper_are_leafs_unique(cls, fr: Filter_Rule, ls: list):
        if fr.type_of_node in {"and", "or"}:
            Filter_Rule._recursive_helper_are_leafs_unique(fr.children[0], ls)
            Filter_Rule._recursive_helper_are_leafs_unique(fr.children[1], ls)
        elif fr.type_of_node == "not":
            Filter_Rule._recursive_helper_are_leafs_unique(fr.children[0], ls)
        elif fr.type_of_node == "leaf":
            ls.append(fr.filter_rule_name)

    # not a validator because Pydantic's recursive checking does not make sense here:
    # we want to check it once at the root level: Does any filter_rule_name only appear once?
    # this is necessary because our current logic cant save two independent parameter mappings,
    # and it's also conceptually not desirable (why use the same rule twice??)
    def are_leaf_filter_rules_unique(self):
        ls = list()
        # the helper function modifies ls to contain ALL appearing filter_rule_names
        Filter_Rule._recursive_helper_are_leafs_unique(self, ls)
        if len(ls) > len(set(ls)):
            # this means something appears more than once
            raise ValueError("The given Filter_Rule must not contain any filter_rule_name twice!")
        else:  # all is good
            return


def _check_list(ls: list):
    # this helper function simply returns if ls is a valid list, but raises a ValueError if not
    if not (isinstance(ls, list)):
        raise ValueError(f"{ls} is not a list, but needs to be a list!(JSON array)")
    # at this point it's gotta be a valid list
    return


def _check_str(s: str):
    # this helper function simply returns if s is a valid string, but raises a ValueError if not
    if not (isinstance(s, str)):
        raise ValueError(f"{s} is not a string, but needs to be a string!")
    # at this point it's gotta be a valid string
    return


def _without_tuples(dict_of_efr):
    """
    takes an EFR dict and mutates it. Recursively turns all of its tuple parameters to list
    so it can be JSON returned
    """
    # we have maximum nested collections of two
    for param in dict_of_efr["required_params"]:
        if isinstance(dict_of_efr["required_params"][param], (list, tuple)):
            dict_of_efr["required_params"][param] = list(dict_of_efr["required_params"][param])
            for i, entry in enumerate(dict_of_efr["required_params"][param]):
                if isinstance(entry, tuple):
                    dict_of_efr["required_params"][param][i] = list(
                        dict_of_efr["required_params"][param][i]
                    )

    for child in dict_of_efr["children"]:
        _without_tuples(child)


class Extended_Filter_Rule(Filter_Rule):
    """
    extends the Filter_Rule class by an extra field "required_params", which for non-leaf nodes
    must be empty but for leaf nodes stores the required parameters of filter_rule_name.
    We use pydantic's validators to check whether these params are the right ones of the
    right type.
    """

    required_params: dict
    # override type hint
    children: List["Extended_Filter_Rule"]

    @model_validator(mode="after")
    def only_leaves_should_have_params(self):
        if (self.type_of_node != "leaf") and self.required_params:
            raise ValueError(
                f"Non-leaf nodes must have an empty dict for required_params, not: "
                f"{self.required_params}"
            )
        return self

    @model_validator(mode="after")
    def do_params_match(self):
        if self.type_of_node != "leaf":
            # early exit if non-leaf node, because those have no valid rule names and parameters
            return self

        target_params = pm4py_lookup_table[self.filter_rule_name]["required_params_types"].keys()

        if set(target_params) != set(self.required_params.keys()):
            raise ValueError(
                f"Required parameters do not match! Given: "
                f"{set(self.required_params.keys())} versus expected: {set(target_params)}"
            )

        return self

    @model_validator(mode="after")
    def are_types_compatible(self):
        """
        types in lookup_table:
        {<class 'int'>, <class 'str'>, 'list_or_set_of_str', 'tuple_of_two_str',
        'list_of_tuples_of_str', 'datetime_str', 'list_of_lists_of_str', 'first_or_last_str',
        <class 'bool'>, <class 'float'>, 'cases_or_events_str', 'case_or_event_str',
        'list_of_tuples_of_two_str', 'mode_str'}
        """

        for key in self.required_params:
            # we check all the required parameters for their correct types. If they are not correct,
            # we try to cast them (only for primitives and tuples though!)
            expected_type = pm4py_lookup_table[self.filter_rule_name]["required_params_types"][key]

            try:
                if expected_type in {int, str, bool, float}:
                    if not (isinstance(self.required_params[key], expected_type)):
                        self.required_params[key] = expected_type(self.required_params[key])

                elif expected_type == "list_or_set_of_str":
                    _check_list(self.required_params[key])
                    for s in self.required_params[key]:
                        _check_str(s)

                elif expected_type == "tuple_of_two_str":
                    # JSON should have transmitted this as an array, which gets turned to a Python
                    # list
                    _check_list(self.required_params[key])
                    for s in self.required_params[key]:
                        _check_str(s)

                    # we convert to tuple because pm4py needs it like that
                    self.required_params[key] = tuple(self.required_params[key])
                    length = len(self.required_params[key])
                    if length != 2:
                        raise ValueError(
                            f"There should be two entries in the tuple "
                            f"{self.required_params[key]}, not {length}!"
                        )

                elif expected_type == "list_of_tuples_of_str":
                    _check_list(self.required_params[key])
                    for i, ls in enumerate(self.required_params[key]):
                        _check_list(ls)
                        for s in ls:
                            _check_str(s)
                        self.required_params[key][i] = tuple(ls)

                elif expected_type == "list_of_lists_of_str":
                    _check_list(self.required_params[key])
                    for ls in self.required_params[key]:
                        _check_list(ls)
                        for s in ls:
                            _check_str(s)

                elif expected_type == "first_or_last_str":
                    # pm4py function that needs this should really give a useful error message here
                    # but it does not. So we check beforehand to avoid that situation.
                    if self.required_params[key] not in {"first", "last"}:
                        raise ValueError(
                            f"{self.required_params[key]} is not a valid string here; "
                            "should be either 'first' or 'last'!"
                        )

                elif expected_type == "datetime_str":
                    # the param should be a string but of strict format: 2010-01-01 00:00:00
                    try:
                        datetime.strptime(str(self.required_params[key]), "%Y-%m-%d %H:%M:%S")
                        self.required_params[key] = str(self.required_params[key])
                    except ValueError:
                        raise ValueError(
                            f"Datetime strings must follow format YYYY-MM-DD HH:MM:SS, not: "
                            f"{self.required_params[key]}"
                        )

                elif expected_type == "cases_or_events_str":
                    # pm4py function that needs this should really give a useful error message here
                    # but it does not. So we check beforehand to avoid that situation.
                    if self.required_params[key] not in {"events", "cases"}:
                        raise ValueError(
                            f"{self.required_params[key]} is not a valid string here; "
                            "should be either 'cases' or 'events'!"
                        )

                elif expected_type == "case_or_event_str":
                    # pm4py function that needs this should really give a useful error message here
                    # but it does not. So we check beforehand to avoid that situation.
                    if self.required_params[key] not in {"event", "case"}:
                        raise ValueError(
                            f"{self.required_params[key]} is not a valid string here; "
                            "should be either 'case' or 'event'!"
                        )

                elif expected_type == "list_of_tuples_of_two_str":
                    _check_list(self.required_params[key])
                    for i, ls in enumerate(self.required_params[key]):
                        _check_list(ls)
                        if len(ls) != 2:
                            raise ValueError(
                                f"{self.required_params[key]} is not a valid parameter here; "
                                f"because it contains tuples of length {len(ls)}. Should only be "
                                "length two tuples."
                            )
                        for s in ls:
                            _check_str(s)
                        self.required_params[key][i] = tuple(ls)

                elif expected_type == "mode_str":
                    allowed = {"events", "traces_contained", "traces_intersecting"}
                    if self.required_params[key] not in allowed:
                        raise ValueError(
                            f"{self.required_params[key]} is not a valid string here; "
                            f"should be in {allowed}"
                        )

                else:
                    # if we are here, this is a really unexpected case since we should have checked
                    # for all possible types
                    raise ValueError(
                        f"Unexpected type: {expected_type}. Check pm4py_lookup_table; "
                        "possibly there are corrupted values"
                    )

            except ValueError as ve:
                raise ValueError(
                    f"Required parameter {key} was of wrong type and not convertible to "
                    f"required type {expected_type}: {ve}"
                )

        return self

    def to_regular_Filter_Rule(self) -> Filter_Rule:
        helper_dict = self.model_dump()
        return_dict = {k: v for k, v in helper_dict.items() if k != "required_params"}
        del helper_dict
        return Filter_Rule(**return_dict)

    def without_tuples(self):
        """
        returns a dict/model dump without tuples so it's JSON serializable
        """
        return_dict = copy.deepcopy(self.model_dump())
        _without_tuples(return_dict)
        return return_dict

    # also not a validator since this specific check is log-dependent and we want to call it when-
    # ever the frontend wants to put/post a new filter
    def is_attribute_key_valid(self, log: pd.DataFrame):
        if self.type_of_node == "leaf":
            if "attribute_key" in self.required_params.keys():
                if not (self.required_params["attribute_key"] in log.columns):
                    raise ValueError(
                        f"{self.required_params['attribute_key']} is not a valid "
                        "attribute_key! Must be a column name of the currently uploaded log!"
                    )
        else:
            for child in self.children:
                child.is_attribute_key_valid(log)
