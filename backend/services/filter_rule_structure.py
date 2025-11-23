"""
This module defines the recursive data structure for filter_rules.
We use Pydantic for validation.
"""

from __future__ import annotations

from typing import List

from pydantic import BaseModel, field_validator, model_validator

import backend.services.pm4py_lookup as pm4py_lookup

pm4py_lookup_table = pm4py_lookup.pm4py_lookup_table
VALID_NODE_TYPES = {"leaf", "and", "or", "not"}


class Filter_Rule(BaseModel):
    """
    A Filter_Rule object is a recursive data structure and basically a tree node, where
    the full tree is represented by the root node. Each node must have a type_of_node in
    VALID_NODE_TYPES, a filter_rule_name that is included in our pm4py_lookup_table and
    a list of children (of type Node). For 'leaf', this list must be empty, for 'not'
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
        if value not in set(pm4py_lookup_table.keys()):
            raise ValueError(f"This is not a valid filter_rule_name: {value}")
        return value

    @model_validator(mode="after")
    def are_children_valid(self):
        if (self.type_of_node == "leaf") and self.children:
            raise ValueError("Leaf nodes cant have any children!")
        elif (self.type_of_node == "not") and (len(self.children) != 1):
            raise ValueError("Not nodes must have exactly one child!")
        else:  # must be an 'and' or 'or' node now
            if len(self.children) != 2:
                raise ValueError("And/Or nodes must have exactly two children!")

        # if we are here, no problem
        return self
