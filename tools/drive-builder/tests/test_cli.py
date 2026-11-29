from pf_builder.cli import main
from pf_builder.sheet import read_sheet


def test_template_is_a_valid_sheet(tmp_path, capsys):
    path = tmp_path / "products.csv"
    assert main(["template", str(path)]) == 0
    sheet = read_sheet(path)
    assert sheet.missing_columns == []
    assert sheet.rows[0].ok, sheet.rows[0].problems
    assert main(["template", str(path)]) == 2  # refuses to overwrite


def test_dry_run_reports_problems(tmp_path, capsys):
    path = tmp_path / "products.csv"
    path.write_text("code,name,url\n111,Good,https://youtu.be/a\n,Bad,https://youtu.be/b\n")
    assert main(["build", str(path), str(tmp_path / "drive"), "--dry-run"]) == 1
    out = capsys.readouterr().out
    assert "row 3: Bad" in out and "no product code" in out


def test_installer_copies_app_and_scripts(tmp_path, capsys):
    apk = tmp_path / "app-release.apk"
    apk.write_bytes(b"PK fake apk")
    drive = tmp_path / "drive"
    assert main(["installer", str(drive), "--apk", str(apk)]) == 0
    install = drive / "PFFireworks" / "install"
    names = sorted(p.name for p in install.iterdir())
    assert names == ["PF-Fireworks.apk", "READ ME FIRST.txt", "install-on-tv.bat", "install-on-tv.command", "install-on-tv.sh"]
    assert main(["installer", str(drive), "--apk", str(tmp_path / "missing.apk")]) == 2


def test_import_links_learns_barcodes_and_reports_conflicts(tmp_path, capsys):
    from pf_builder.productdb import ProductDB, Record
    db_path = tmp_path / "db.csv"
    db = ProductDB([Record(name="Light Brigade", brand="Brothers Pyrotechnics", sku="BP2453"),
                    Record(name="Zeus", upcs=["012345678905"])], db_path)
    db.save()
    links = tmp_path / "pf-linked-barcodes.csv"
    links.write_text("upc,name,brand,category,linked_at\n"
                     "0712345678904,Light Brigade,Brothers Pyrotechnics,500 Gram Multishot,2026-11-29\n"
                     "012345678905,Something Else,,,2026-11-29\n")
    assert main(["import-links", str(links), "--db", str(db_path)]) == 0
    out = capsys.readouterr().out
    assert "1 new barcodes learned" in out and "1 conflicts" in out
    again = ProductDB.load(db_path)
    assert again.by_code("712345678904").name == "Light Brigade"
    assert "scan" in again.by_code("712345678904").sources
