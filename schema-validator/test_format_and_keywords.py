#!/usr/bin/env python3
"""Regression tests for 2026-12-28 hardening: strict format + new keywords."""
import unittest
from schema_validator import validate

def ok(data, schema):
    return validate(data, schema) == []

class StrictFormat(unittest.TestCase):
    def test_date_real_calendar(self):
        self.assertTrue(ok("2026-02-28", {"format": "date"}))
        self.assertTrue(ok("2024-02-29", {"format": "date"}))   # leap year
        self.assertFalse(ok("2026-99-99", {"format": "date"}))  # audit probe
        self.assertFalse(ok("2026-02-29", {"format": "date"}))  # not leap
        self.assertFalse(ok("2026-13-01", {"format": "date"}))
        self.assertFalse(ok("2026-1-1", {"format": "date"}))

    def test_datetime_strict(self):
        self.assertTrue(ok("2026-12-28T21:33:00Z", {"format": "date-time"}))
        self.assertTrue(ok("2026-12-28T21:33:00.5+08:00", {"format": "date-time"}))
        self.assertFalse(ok("2026-99-99T99:99:99Z", {"format": "date-time"}))
        self.assertFalse(ok("2026-12-28 21:33:00Z", {"format": "date-time"}))
        self.assertFalse(ok("2026-12-28T21:33:00", {"format": "date-time"}))  # no offset

    def test_time_and_duration(self):
        self.assertTrue(ok("23:59:60Z", {"format": "time"}))  # leap second
        self.assertFalse(ok("24:00:00Z", {"format": "time"}))
        self.assertTrue(ok("P1Y2M3DT4H5M6S", {"format": "duration"}))
        self.assertTrue(ok("P2W", {"format": "duration"}))
        self.assertFalse(ok("P", {"format": "duration"}))
        self.assertFalse(ok("1 day", {"format": "duration"}))

    def test_email_uri_uuid(self):
        self.assertTrue(ok("a.b+tag@example.co", {"format": "email"}))
        self.assertTrue(ok("a@b", {"format": "email"}))  # single-label domain is RFC-valid
        self.assertFalse(ok("a@@b.co", {"format": "email"}))
        self.assertFalse(ok(".a@b.co", {"format": "email"}))
        self.assertTrue(ok("urn:isbn:0451450523", {"format": "uri"}))  # audit probe
        self.assertTrue(ok("https://example.com/a?b=c#d", {"format": "uri"}))
        self.assertFalse(ok("not a uri", {"format": "uri"}))
        self.assertFalse(ok("/relative/path", {"format": "uri"}))
        self.assertTrue(ok("/relative/path", {"format": "uri-reference"}))
        self.assertTrue(ok("948a45ed-b806-465d-8269-9a5f2b30c5f6", {"format": "uuid"}))
        self.assertFalse(ok("not-uuid", {"format": "uuid"}))  # audit probe

    def test_unknown_format_not_silent(self):
        errs = validate("anything", {"format": "made-up-format"})
        self.assertTrue(any(e.rule == "unsupported-format" for e in errs))

    def test_ipv6_hostname_pointer_regex(self):
        self.assertTrue(ok("::1", {"format": "ipv6"}))
        self.assertFalse(ok("12345::", {"format": "ipv6"}))
        self.assertTrue(ok("sub.example.com", {"format": "hostname"}))
        self.assertFalse(ok("-bad-.example.com", {"format": "hostname"}))
        self.assertTrue(ok("/a/b~0c", {"format": "json-pointer"}))
        self.assertFalse(ok("a/b", {"format": "json-pointer"}))
        self.assertTrue(ok("^a+$", {"format": "regex"}))
        self.assertFalse(ok("[unclosed", {"format": "regex"}))

class NewKeywords(unittest.TestCase):
    def test_pattern_properties_with_additional(self):
        schema = {"patternProperties": {"^x_": {"type": "integer"}},
                  "properties": {"name": {"type": "string"}},
                  "additionalProperties": False}
        self.assertTrue(ok({"name": "a", "x_count": 3}, schema))
        self.assertFalse(ok({"x_count": "3"}, schema))
        self.assertFalse(ok({"other": 1}, schema))

    def test_dependent_required_and_schemas(self):
        schema = {"dependentRequired": {"credit_card": ["billing_address"]}}
        self.assertTrue(ok({"credit_card": 1, "billing_address": "x"}, schema))
        self.assertFalse(ok({"credit_card": 1}, schema))
        schema2 = {"dependentSchemas": {"a": {"required": ["b"]}}}
        self.assertFalse(ok({"a": 1}, schema2))
        self.assertTrue(ok({"c": 1}, schema2))

    def test_property_names_contains_prefix_if(self):
        self.assertFalse(ok({"Bad Name": 1}, {"propertyNames": {"pattern": "^[a-z_]+$"}}))
        self.assertTrue(ok([1, "x"], {"contains": {"type": "string"}}))
        self.assertFalse(ok([1, 2], {"contains": {"type": "string"}}))
        self.assertFalse(ok(["a", "b"], {"contains": {"type": "string"}, "maxContains": 1}))
        schema = {"prefixItems": [{"type": "string"}], "items": {"type": "integer"}}
        self.assertTrue(ok(["a", 1, 2], schema))
        self.assertFalse(ok(["a", "b"], schema))
        self.assertFalse(ok([1, 2], schema))
        cond = {"if": {"properties": {"kind": {"const": "a"}}, "required": ["kind"]},
                "then": {"required": ["x"]}, "else": {"required": ["y"]}}
        self.assertFalse(ok({"kind": "a"}, cond))
        self.assertTrue(ok({"kind": "b", "y": 1}, cond))

    def test_unevaluated(self):
        schema = {"allOf": [{"properties": {"a": {"type": "integer"}}}],
                  "properties": {"b": {"type": "string"}},
                  "unevaluatedProperties": False}
        self.assertTrue(ok({"a": 1, "b": "x"}, schema))
        self.assertFalse(ok({"a": 1, "c": 2}, schema))
        arr = {"prefixItems": [{"type": "string"}], "unevaluatedItems": False}
        self.assertTrue(ok(["a"], arr))
        self.assertFalse(ok(["a", 1], arr))

    def test_deep_equality_and_integer_float(self):
        self.assertTrue(ok(1.0, {"type": "integer"}))
        self.assertFalse(ok(True, {"const": 1}))
        self.assertTrue(ok({"a": [1, True]}, {"const": {"a": [1.0, True]}}))
        self.assertFalse(ok([1, 1.0], {"uniqueItems": True}))
        self.assertTrue(ok([1, True], {"uniqueItems": True}))

if __name__ == "__main__":
    unittest.main(verbosity=2)

class TestRefScoping20261229(unittest.TestCase):
    def test_dynamic_ref_outermost_scope(self):
        schema = {"$id": "https://ex.com/root", "type": "array",
                  "items": {"$dynamicRef": "#node"},
                  "$defs": {"node": {"$dynamicAnchor": "node",
                                     "type": "string"}}}
        self.assertFalse(validate(["a"], schema))
        self.assertTrue(validate([1], schema))

    def test_base_uri_change_and_external(self):
        schema = {"$id": "http://localhost:1234/",
                  "items": {"$id": "sub/", "items": {"$ref": "int.json"}}}
        ext = {"http://localhost:1234/sub/int.json": {"type": "integer"}}
        self.assertFalse(validate([[1]], schema, ext))
        self.assertTrue(validate([["x"]], schema, ext))

    def test_ecma_regex_semantics(self):
        self.assertTrue(validate("é", {"pattern": r"^\w$"}))
        self.assertFalse(validate("é", {"pattern": r"^\p{Letter}$"}))
        self.assertTrue(validate("a\n", {"pattern": r"^a$"}))
        self.assertTrue(validate("2026-02-29", {"format": "date"}))
        self.assertFalse(validate("23:59:60Z", {"format": "time"}))
        self.assertTrue(validate("12:00:60Z", {"format": "time"}))

    def test_multiple_of_exact(self):
        self.assertTrue(validate(1e308, {"multipleOf": 0.123456789}))
        self.assertFalse(validate(4.5, {"multipleOf": 1.5}))
