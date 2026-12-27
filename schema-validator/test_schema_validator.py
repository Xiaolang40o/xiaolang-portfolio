#!/usr/bin/env python3
import unittest
from schema_validator import validate

JOB_SCHEMA = {
    "type": "object",
    "required": ["id", "title", "budgetUsdc"],
    "additionalProperties": False,
    "properties": {
        "id": {"type": "string", "pattern": "^[0-9a-f-]{36}$"},
        "title": {"type": "string", "minLength": 3, "maxLength": 80},
        "budgetUsdc": {"type": "number", "minimum": 0, "maximum": 10000},
        "status": {"enum": ["open", "assigned", "done"]},
        "tags": {"type": "array", "items": {"type": "string"},
                 "maxItems": 5, "uniqueItems": True},
        "owner": {"type": "object", "required": ["email"],
                  "properties": {"email": {"type": "string", "format": "email"}}},
    },
}

class TestValidator(unittest.TestCase):
    def test_valid(self):
        data = {"id": "948a45ed-b806-465d-8269-9a5f2b30c5f6", "title": "Validator",
                "budgetUsdc": 40, "status": "open", "tags": ["python"],
                "owner": {"email": "a@b.com"}}
        self.assertEqual(validate(data, JOB_SCHEMA), [])

    def test_missing_required_and_path(self):
        errs = validate({"title": "x"}, JOB_SCHEMA)
        msgs = [str(e) for e in errs]
        self.assertTrue(any("missing required property 'id'" in m for m in msgs))
        self.assertTrue(any("$.title" in m and "minLength" in m for m in msgs))

    def test_enum_minimum_additional(self):
        data = {"id": "948a45ed-b806-465d-8269-9a5f2b30c5f6", "title": "Ok title",
                "budgetUsdc": -5, "status": "bogus", "surprise": 1}
        rules = {e.rule for e in validate(data, JOB_SCHEMA)}
        self.assertTrue({"minimum", "enum", "additionalProperties"} <= rules)

    def test_nested_array_and_format_paths(self):
        data = {"id": "948a45ed-b806-465d-8269-9a5f2b30c5f6", "title": "Ok title",
                "budgetUsdc": 10, "tags": ["a", "a", 3],
                "owner": {"email": "not-an-email"}}
        paths = {e.path for e in validate(data, JOB_SCHEMA)}
        self.assertIn("$.tags[1]", paths)   # duplicate
        self.assertIn("$.tags[2]", paths)   # wrong item type
        self.assertIn("$.owner.email", paths)

    def test_combinators_and_ref(self):
        schema = {"$defs": {"pos": {"type": "integer", "minimum": 1}},
                  "type": "object",
                  "properties": {"n": {"$ref": "#/$defs/pos"},
                                 "v": {"anyOf": [{"type": "string"},
                                                  {"type": "boolean"}]}}}
        self.assertEqual(validate({"n": 2, "v": True}, schema), [])
        self.assertEqual(len(validate({"n": 0, "v": 3.5}, schema)), 2)

    def test_type_union_and_bool_not_int(self):
        schema = {"type": ["string", "null"]}
        self.assertEqual(validate(None, schema), [])
        self.assertEqual(len(validate(True, {"type": "integer"})), 1)

if __name__ == "__main__":
    unittest.main(verbosity=2)
