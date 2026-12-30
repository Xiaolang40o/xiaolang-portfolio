import unittest
from csv_cleaner import clean
ROWS = [
 {"SKU":" A1 ","name":"Widget","price":"$12.5"},
 {"SKU":"A1","name":"Widget","price":"12.50"},
 {"SKU":"B2","name":"","price":"-3"},
 {"SKU":"C3","name":"Gadget","price":"abc"},
 {"SKU":"D4","name":"Gizmo","price":"1,299"},
]
class Clean(unittest.TestCase):
    def test_demo_rows(self):
        out, rep = clean(ROWS, key="SKU", price_col="price")
        self.assertEqual((rep["input_rows"], rep["output_rows"]), (5, 4))
        self.assertEqual(out[0]["price"], "12.50"); self.assertEqual(out[0]["SKU"], "A1")
        self.assertEqual(rep["issues"]["duplicate"], 1)
        self.assertEqual(rep["issues"]["invalid_price"], 2)
        self.assertEqual(rep["issues"]["missing:name"], 1)
if __name__ == "__main__":
    unittest.main(verbosity=2)
