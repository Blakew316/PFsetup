"""Supplier price lists: headers found by meaning, prices never read, codes validated."""
from pathlib import Path

import openpyxl

from pf_builder.pricelist import combine, parse_pricelist, source_label


def _book(path: Path, sheets: dict[str, list[list]]) -> Path:
    book = openpyxl.Workbook()
    book.remove(book.active)
    for name, rows in sheets.items():
        ws = book.create_sheet(name)
        for row in rows:
            ws.append(row)
    book.save(path)
    return path


def test_winda_style_list_with_sections_barcodes_and_videos(tmp_path):
    path = _book(tmp_path / "2027_Winda_Bright_Star_Pricelist.xlsx", {"Final": [
        ["Winda and Bright Star Fireworks"],
        ["Item No.", "Description", "Pkg", "FOB China Price (case)", "YouTube Video Link",
         "UPC Code on item", "UPC Code on carton", "Item Category"],
        ["Winda Fireworks"],
        ["2027 NEW ITEMS"],
        ["P5237", "MIDNIGHT PATRIOT 72'S", "12/1", 41.5, "https://youtu.be/lAwpNxI99Vo", "705108523702", "705108952373", "200g Cake"],
        ["Bright Star Fireworks"],
        ["BS101", "STAR BURST", "6/1", 20, "", "N/A", "", "Fountain"],
    ]})
    items = parse_pricelist(path)
    assert [i.sku for i in items] == ["P5237", "BS101"]
    first, second = items
    assert first.name == "Midnight Patriot 72's" and first.brand == "Winda Fireworks"
    assert first.upcs == ["705108523702"] and first.case_upcs == ["705108952373"]
    assert first.video == "https://youtu.be/lAwpNxI99Vo" and first.category == "200g Cake"
    assert second.brand == "Bright Star Fireworks" and second.upcs == []
    assert not any("41.5" in str(v) for v in first.__dict__.values())  # prices are never read


def test_spaced_barcodes_spill_into_unlabelled_column_and_bad_check_digits_drop(tmp_path):
    path = _book(tmp_path / "Miracle_Stock_List.xlsx", {"Miracle": [
        ["ITEM NO.", "DESCRIPTION", "PACK", "PRODUCT BARCODE", None],
        ["M843", "6'' FREEDOM BOMBS(6''LONG CANISTER SHELLS 24-PACK)", "3/4/6", "875 330 08430 9", "875 330 08438 5"],
        ["M844", "BAD CODE", "1/1", "875 330 08430 0", ""],
    ]})
    good, bad = parse_pricelist(path)
    assert good.upcs == ["875330084309", "875330084385"]
    assert good.name == "6'' Freedom Bombs" and "Canister" in good.description
    assert bad.upcs == []


def test_far_sheets_carry_the_brand_and_placeholder_codes_are_ignored(tmp_path):
    path = _book(tmp_path / "FAR_Price_List.xlsx", {"WC": [
        ["WC", "Item Code", "Description", "Packing", "FOB China 7.0"],
        ["Firecrackers"],
        ["1004123", "None", "2024 Gatling Cannon 130 shot", "8/1", 87.58],
        ["1401007", "CES100", 'Firecrackers,11/2"100S', "8/20/100", 28.81],
    ]})
    a, b = parse_pricelist(path)
    assert a.brand == b.brand == "World Class Fireworks"
    assert a.alt == "" and b.alt == "CES100"
    assert a.category == "Firecrackers"


def test_unlabelled_item_column_and_brand_codes(tmp_path):
    videos = _book(tmp_path / "2025-2026_BLACK_CAT_CUSTOMER_PRICE_LIST.xlsx", {"VIDEOS": [
        ["      ", "Item Name", "Packing", "SHOTS", "Product Videos"],
        ["BC0006", "BUCKET O'FUN ASSORTMENT", "24/1", None, "https://youtu.be/abcdefghijk"],
    ]})
    (item,) = parse_pricelist(videos)
    assert item.sku == "BC0006" and item.brand == "Black Cat Fireworks" and item.video.endswith("abcdefghijk")
    winco = _book(tmp_path / "TX_Spring_2026_M.xlsx", {"S": [
        ["Stock #", "Qty", "Brand", "Description", "Shots"],
        ["MEBC6543", None, "BC", 'PRO 8" Canisters', 18],
        ["XX1", None, "JP", "Mystery", 1],
    ]})
    known, unknown = parse_pricelist(winco)
    assert known.brand == "Black Cat Fireworks" and unknown.brand == ""


def test_combine_merges_lists_and_labels_never_use_file_names(tmp_path):
    a = _book(tmp_path / "2025-2026_WINDA_CUSTOMER_PRICE_LIST.xlsx", {"S": [
        ["ITEM NUMBER", "ITEM DESCRIPTION", "UPC Code on item"], ["P5237", "MIDNIGHT PATRIOT", "705108523702"]]})
    b = _book(tmp_path / "2027_Winda_Pricelist.xlsx", {"S": [
        ["Item No.", "Description", "YouTube Link"], ["P5237", "MIDNIGHT PATRIOT 72'S", "https://youtu.be/lAwpNxI99Vo"]]})
    (merged,) = combine([parse_pricelist(a, source="x"), parse_pricelist(b, source="y")])
    assert merged.upcs == ["705108523702"] and merged.video and merged.source == "x; y"
    assert source_label(Path("802b0467-Miracle_Stock_List_for_Joshua_Davis-20260714.xls")) == "pricelist-miracle-2026"


def test_site_export_with_sku_gtin_and_audit_columns(tmp_path):
    path = _book(tmp_path / "World_Class_Fireworks_-_Product_List.xlsx", {"Products": [
        ["Product Name", "SKU / Item #", "UPC (12-digit)", "UPC Basis", "Case Code (GTIN-14)",
         "Item # in Image File", "Cost", "Category", "Shots", "Video", "SKU Source", "SKU as Shown on Site"],
        ["ICU", "80525315212", "805253152120", "Check digit calculated 2024", "10805253152127",
         "KM1234", 99, "Finales", 25, "https://jakesfireworks.wistia.com/medias/19vm2o87b8",
         "Product page 805253000000", "8.05253E+11"],
    ]})
    [item] = parse_pricelist(path)
    assert item.brand == "World Class Fireworks" and item.name == "ICU"
    assert item.upcs == ["805253152120"] and item.case_upcs == ["10805253152127"]
    assert item.alt == "KM1234" and item.shots == "25"
    assert item.video.startswith("https://jakesfireworks.wistia.com/")
    assert "99" not in item.__dict__.values()
