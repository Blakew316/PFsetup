import json
import shutil

from pf_builder.build import build
from pf_builder.catalog import Store
from pf_builder.media import MediaError, probe
from pf_builder.sheet import read_sheet
from pf_builder.validate import validate


def fake_fetcher(source_video, calls):
    """Stands in for yt-dlp: 'downloads' by copying a real local clip."""
    def fetch(url, cache, fingerprint, run=None):
        calls.append(url)
        if "broken" in url:
            raise MediaError("the video was removed or is unavailable")
        cache.mkdir(parents=True, exist_ok=True)
        target = cache / f"{fingerprint}.mkv"
        shutil.copy(source_video, target)
        return target
    return fetch


def sheet_file(tmp_path, body):
    path = tmp_path / "products.csv"
    path.write_text("code,name,url,brand,start,end\n" + body, encoding="utf-8")
    return path


def test_build_writes_tv_safe_videos_and_catalog(tmp_path, make_video):
    clip = make_video("source.mkv", codec="mpeg4", seconds=4)
    calls = []
    sheet = read_sheet(sheet_file(tmp_path,
        "071234567890,Dragon Fury,https://youtu.be/a,Acme,1,3\n"
        "222,Broken Link,https://youtu.be/broken,,,\n"
        ",No Code,https://youtu.be/c,,,\n"))
    drive = tmp_path / "drive"
    report = build(sheet.rows, drive, store=Store(name="Boom Town"), log=lambda m: None,
                   fetch=fake_fetcher(clip, calls))

    assert report.count("added") == 1
    assert {o.row.name for o in report.failed} == {"Broken Link", "No Code"}

    library = drive / "PFFireworks"
    video = library / "videos" / "071234567890__Dragon Fury.mp4"
    info = probe(video)
    assert info.tv_safe and info.video_codec == "h264"
    assert 1.5 < info.duration < 2.6  # trimmed 1s..3s

    data = json.loads((library / "catalog.json").read_text())
    assert data["store"]["name"] == "Boom Town"
    assert data["products"][0]["video"] == "videos/071234567890__Dragon Fury.mp4"
    assert data["products"][0]["codes"] == ["071234567890"]
    assert (library / "catalog.csv").read_text().startswith("codes,name,video")
    assert not (drive / ".pf-cache").exists() or not any((drive / ".pf-cache").iterdir())
    assert validate(library).ok


def test_rerun_skips_unchanged_and_redoes_changed(tmp_path, make_video):
    clip = make_video("source.mkv", seconds=2)
    drive = tmp_path / "drive"
    calls = []
    fetch = fake_fetcher(clip, calls)
    first = read_sheet(sheet_file(tmp_path, "111,Alpha,https://youtu.be/a,,,\n222,Bravo,https://youtu.be/b,,,\n"))
    build(first.rows, drive, log=lambda m: None, fetch=fetch)
    assert len(calls) == 2

    second = read_sheet(sheet_file(tmp_path, "111,Alpha Renamed,https://youtu.be/a,,,\n222,Bravo,https://youtu.be/NEW,,,\n"))
    report = build(second.rows, drive, log=lambda m: None, fetch=fetch)
    assert report.count("unchanged") == 1 and report.count("updated") == 1
    assert calls[2:] == ["https://youtu.be/NEW"]  # renamed product was not downloaded again
    names = sorted(p.name for p in (drive / "PFFireworks" / "videos").glob("*.mp4"))
    assert names == ["111__Alpha Renamed.mp4", "222__Bravo.mp4"]


def test_prune_removes_only_unlisted_videos(tmp_path, make_video):
    clip = make_video("source.mkv", seconds=1)
    drive = tmp_path / "drive"
    videos = drive / "PFFireworks" / "videos"
    videos.mkdir(parents=True)
    (videos / "999__Old Product.mp4").write_bytes(b"old")
    sheet = read_sheet(sheet_file(tmp_path, "111,Alpha,https://youtu.be/a,,,\n"))

    kept = build(sheet.rows, drive, log=lambda m: None, fetch=fake_fetcher(clip, []))
    assert [p.name for p in kept.orphans] == ["999__Old Product.mp4"]
    assert (videos / "999__Old Product.mp4").exists()

    pruned = build(sheet.rows, drive, prune=True, log=lambda m: None, fetch=fake_fetcher(clip, []))
    assert [p.name for p in pruned.pruned] == ["999__Old Product.mp4"]
    assert not (videos / "999__Old Product.mp4").exists()


def test_validate_finds_missing_files_and_loose_videos(tmp_path, make_video):
    clip = make_video("source.mkv", seconds=1)
    drive = tmp_path / "drive"
    sheet = read_sheet(sheet_file(tmp_path, "111,Alpha,https://youtu.be/a,,,\n"))
    build(sheet.rows, drive, log=lambda m: None, fetch=fake_fetcher(clip, []))
    library = drive / "PFFireworks"
    shutil.copy(clip, library / "videos" / "555__Loose One.mkv")
    (library / "videos" / "holiday.mp4").write_bytes(b"x")
    (library / "videos" / "111__Alpha.mp4").unlink()

    result = validate(library)
    assert not result.ok
    assert any("video file missing" in e for e in result.errors)
    assert result.loose_videos == 1
    assert any("holiday.mp4" in w and "never play" in w for w in result.warnings)
    assert any("555__Loose One.mkv" in w and ".mp4" in w for w in result.warnings)
