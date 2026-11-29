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
