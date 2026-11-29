import pytest

from pf_builder.sheet import parse_time, read_sheet


def write(tmp_path, text, name="products.csv"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_reads_aliased_headers_and_fields(tmp_path):
    sheet = read_sheet(write(tmp_path,
        "UPC,Product Name,YouTube Link,Manufacturer,Shots,Retail,Start,End,Colors\n"
        "071234567890,Dragon Fury,https://youtu.be/abc,Acme,36 shots,$89.99,0:05,0:50,\"gold, red\"\n"))
    row = sheet.rows[0]
    assert sheet.missing_columns == []
    assert row.ok, row.problems
    assert row.codes == ["071234567890"]
    assert row.keys == ["71234567890"]
    assert (row.name, row.brand, row.shots, row.price) == ("Dragon Fury", "Acme", 36, "$89.99")
    assert (row.start, row.end) == (5.0, 50.0)
    assert row.effects == ["gold", "red"]


def test_reports_problems_per_row_without_failing_the_sheet(tmp_path):
    sheet = read_sheet(write(tmp_path,
        "code,name,url\n"
        "111,Good One,https://youtu.be/a\n"
        ",No Code,https://youtu.be/b\n"
        "222,,https://youtu.be/c\n"
        "333,No Link,\n"
        "0111,Duplicate Of First,https://youtu.be/d\n"
        "6.90123E+12,Excel Mangled,https://youtu.be/e\n"
        "444,Missing File,clips/nope.mp4\n"))
    problems = {r.row: r.problems for r in sheet.rows}
    assert problems[2] == []
    assert any("no product code" in p for p in problems[3])
    assert "no product name" in problems[4]
    assert "no video link" in problems[5]
    assert any("already used by row 2" in p for p in problems[6])
    assert any("shortened by Excel" in p for p in problems[7])
    assert any("not a web link or a file" in p for p in problems[8])
    assert len(sheet.good) == 1


def test_local_file_next_to_sheet_is_accepted(tmp_path):
    (tmp_path / "clips").mkdir()
    (tmp_path / "clips" / "a.mp4").write_bytes(b"x")
    sheet = read_sheet(write(tmp_path, "code,name,file\n555,Local,clips/a.mp4\n"))
    assert sheet.rows[0].ok


def test_missing_required_columns_are_reported(tmp_path):
    sheet = read_sheet(write(tmp_path, "upc,price\n1,2\n"))
    assert sheet.missing_columns == ["name", "source"]


def test_xlsx_numeric_barcodes_keep_their_digits(tmp_path):
    from openpyxl import Workbook

    book = Workbook()
    sheet = book.active
    sheet.append(["Barcode", "Name", "Video"])
    sheet.append([71234567890, "Numeric Cell", "https://youtu.be/x"])
    path = tmp_path / "products.xlsx"
    book.save(path)
    row = read_sheet(path).rows[0]
    assert row.codes == ["71234567890"]
    assert row.ok


def test_windows_1252_csv_is_readable(tmp_path):
    path = tmp_path / "products.csv"
    path.write_bytes("code,name,url\n1,Jalape\xf1o Popper,https://youtu.be/a\n".encode("cp1252"))
    assert read_sheet(path).rows[0].name == "Jalapeño Popper"


@pytest.mark.parametrize("text,seconds", [("75", 75), ("1:15", 75), ("0:01:15", 75), ("1m15s", 75), ("", None)])
def test_parse_time(text, seconds):
    assert parse_time(text) == seconds


def test_parse_time_rejects_nonsense():
    with pytest.raises(ValueError):
        parse_time("soon")


def test_sku_column_is_kept_apart_and_also_scannable(tmp_path):
    sheet = read_sheet(write(tmp_path,
        "upc,sku,name,url\n"
        "071234567890,BP2453,Light Brigade,https://youtu.be/a\n"
        ",BP2975/G,Blond Joke,https://youtu.be/b\n"))
    first, second = sheet.rows
    assert first.sku == "BP2453" and first.codes == ["071234567890"]
    assert first.all_codes == ["071234567890", "BP2453"]
    assert second.ok and second.keys == ["BP2975G"]
