import unittest
from csv_cleaner import clean
class Edge(unittest.TestCase):
    def test_empty(self):
        out,rep=clean([]); self.assertEqual((out,rep["output_rows"]),([],0))
    def test_nan_inf_price_invalid(self):
        out,rep=clean([{"SKU":"A","price":"nan"},{"SKU":"B","price":"inf"}],key="SKU",price_col="price")
        self.assertEqual(rep["issues"].get("invalid_price"),2)
    def test_formula_injection_escaped(self):
        out,rep=clean([{"SKU":"A","name":"=cmd|' /C calc'!A0"}],key="SKU")
        self.assertTrue(out[0]["name"].startswith("'="))
        self.assertEqual(rep["issues"].get("formula_escaped"),1)
    def test_missing_key_rows_not_deduped(self):
        out,rep=clean([{"SKU":"","n":"1"},{"SKU":"","n":"2"}],key="SKU")
        self.assertEqual(len(out),2); self.assertEqual(rep["issues"].get("missing_key"),2)
    def test_none_values_and_extra_cols(self):
        out,rep=clean([{"SKU":"A","name":None,None:["x"]}],key="SKU")
        self.assertEqual(rep["issues"].get("missing:name"),1)
    def test_zero_price_ok(self):
        out,rep=clean([{"SKU":"A","price":"0"}],key="SKU",price_col="price")
        self.assertEqual(out[0]["price"],"0.00")
if __name__=="__main__": unittest.main(verbosity=2)
