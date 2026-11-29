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
