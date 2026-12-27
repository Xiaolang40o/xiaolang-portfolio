import unittest
from schema_validator import validate
class Edge(unittest.TestCase):
    def test_circular_ref_no_hang(self):
        schema={"$ref":"#/$defs/a","$defs":{"a":{"$ref":"#/$defs/a"}}}
        with self.assertRaises(ValueError): validate(1,schema)
    def test_unresolvable_ref(self):
        with self.assertRaises(ValueError): validate(1,{"$ref":"#/$defs/nope"})
    def test_invalid_pattern_reported_not_crash(self):
        errs=validate("x",{"pattern":"[unclosed"})
        self.assertEqual(len(errs),1); self.assertEqual(errs[0].rule,"pattern")
    def test_enum_bool_int_distinct(self):
        self.assertTrue(validate(1,{"enum":[True]}))
        self.assertFalse(validate(1,{"enum":[1.0]}))
    def test_multiple_of_zero(self):
        self.assertTrue(validate(4,{"multipleOf":0}))
    def test_ipv4_range(self):
        self.assertTrue(validate("999.1.1.1",{"format":"ipv4"}))
        self.assertFalse(validate("192.168.0.1",{"format":"ipv4"}))
    def test_deep_nesting_no_crash(self):
        data=cur={}
        for _ in range(300): cur["a"]={}; cur=cur["a"]
        schema={"type":"object","properties":{"a":{"$ref":"#"}}}
        errs=validate(data,schema)  # must terminate
        self.assertTrue(any(e.rule=="max-depth" for e in errs))
    def test_empty_and_null(self):
        self.assertFalse(validate(None,{"type":"null"}))
        self.assertFalse(validate("",{"type":"string","minLength":0}))
        self.assertTrue(validate([],{"minItems":1}))
if __name__=="__main__": unittest.main(verbosity=2)
class Unsupported(unittest.TestCase):
    def test_unsupported_keyword_flagged_not_silent(self):
        errs=validate({"a":1},{"patternProperties":{"^a":{"type":"string"}}})
        self.assertTrue(any(e.rule=="unsupported-keyword" for e in errs))
