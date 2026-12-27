from csv_cleaner import clean
rows = [
 {"SKU":" A1 ","name":"Widget","price":"$12.5"},
 {"SKU":"A1","name":"Widget","price":"12.50"},
 {"SKU":"B2","name":"","price":"-3"},
 {"SKU":"C3","name":"Gadget","price":"abc"},
 {"SKU":"D4","name":"Gizmo","price":"1,299"},
]
out, rep = clean(rows, key="SKU", price_col="price")
assert rep["input_rows"] == 5 and rep["output_rows"] == 4, rep
assert out[0]["price"] == "12.50" and out[0]["SKU"] == "A1"
assert rep["issues"]["duplicate"] == 1
assert rep["issues"]["invalid_price"] == 2
assert rep["issues"]["missing:name"] == 1
print("ALL TESTS PASSED", rep["issues"])
