from pf_builder.inventory import parse_receipt, write_products
from pf_builder.sheet import read_sheet

RECEIPT = """Order #N7BSA
Donut Shells                     1   $195.95
SKU : P8084
Light Brigade
1
$98.88
SKU : BP2453
Blond Joke
SKU : BP2975/G
Items $567.73
Total $567.73
Thank you for your order!
"""


def test_receipt_items_become_products_without_prices():
    rows = parse_receipt(RECEIPT)
    assert [(r.name, r.sku) for r in rows] == [
        ("Donut Shells", "P8084"), ("Light Brigade", "BP2453"), ("Blond Joke", "BP2975/G")]
    assert all(r.price == "" for r in rows)  # receipt amounts are the store's cost


def test_products_csv_round_trips_through_the_sheet_reader(tmp_path):
    rows = parse_receipt(RECEIPT)
    rows[0].source = "https://youtu.be/x"
    path = tmp_path / "products.csv"
    write_products(rows, path, {rows[0].row: {"match": "high", "video_title": "Donut Shells demo"}})
    sheet = read_sheet(path)
    assert sheet.unknown_columns == []
    assert sheet.rows[0].sku == "P8084" and sheet.rows[0].source == "https://youtu.be/x"
    assert sheet.rows[0].ok
