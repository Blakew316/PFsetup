"""Demo links come out in a form the TV players stream: https, no raw spaces, Dropbox files rather than previews."""
import re

from pf_builder.productdb import ProductDB, Record
from pf_builder.videolinks import streamable

# The pattern the web TV and the Android TV app use to decide a link is a video file they can stream.
TV_FILE = re.compile(r"^https://[^\s]+\.(mp4|m4v|mov|webm|m3u8)(\?[^\s]*)?$", re.I)


def test_sites_that_serve_https_get_their_http_video_links_upgraded():
    assert streamable("http://dominatorfireworks.com/video/DP23E291-45.mp4") == \
        "https://dominatorfireworks.com/video/DP23E291-45.mp4"
    assert streamable("http://www.oxfireworks.com/video/OX-T0511.mp4") == "https://www.oxfireworks.com/video/OX-T0511.mp4"
    assert streamable("http://pyrobuy.com/video/PB468.mp4") == "https://pyrobuy.com/video/PB468.mp4"
    assert all(TV_FILE.match(streamable(u)) for u in ("http://dominatorfireworks.com/video/A.mp4",
                                                       "http://www.oxfireworks.com/video/B.mp4"))


def test_other_http_links_are_left_alone():
    # Brothers' site no longer resolves, so nobody knows it would answer over https.
    url = "http://www.brotherspyrotechnics.com/www/productvid/2016/bp-a081.mp4"
    assert streamable(url) == url


def test_spaces_and_escaped_ampersands_in_file_paths_are_encoded():
    assert streamable("https://www.shogunvulcan.com/storage/media/Product/USA Consumer Fireworks/500gm Cakes/LBM-223.mp4") == \
        "https://www.shogunvulcan.com/storage/media/Product/USA%20Consumer%20Fireworks/500gm%20Cakes/LBM-223.mp4"
    out = streamable("https://www.shogunvulcan.com/storage/media/Product/USA Consumer Fireworks/"
                     "Ground Spinners, Disco Flash &amp; Crackling Balls/SGW232.mp4")
    assert out.endswith("/Ground%20Spinners,%20Disco%20Flash%20&%20Crackling%20Balls/SGW232.mp4")
    assert TV_FILE.match(out)


def test_dropbox_file_links_ask_for_the_file_and_folders_stay_as_they_are():
    url = "https://www.dropbox.com/scl/fi/54izy9jc6pn18oqmvrbqk/BC6529-AMERICAN-FREEDOM-TRAIN.mp4?rlkey=axux9&st=civij3g6&dl=0"
    assert streamable(url) == \
        "https://www.dropbox.com/scl/fi/54izy9jc6pn18oqmvrbqk/BC6529-AMERICAN-FREEDOM-TRAIN.mp4?rlkey=axux9&st=civij3g6&raw=1"
    folder = "https://www.dropbox.com/scl/fo/o5abw6pm3ude5vnnca3f6/ACOwhHr9ocQK2Dm8RHop0zc?rlkey=7jmu&st=mu3n&dl=0"
    assert streamable(folder) == folder


def test_links_that_already_play_are_unchanged_and_cleanup_is_stable():
    for url in ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "https://vimeo.com/936520613",
                "https://jakesfireworks.wistia.com/medias/5tc37i1wqs", "https://fast.wistia.net/embed/iframe/jkciivawpl",
                "https://s1.tntfireworks.com/d/products/3138/preview-1318f7e16e3aa1d8209ddccc9c53d6c5-web.mp4",
                "https://example.com/a%20b.mp4?x=1&copy=2&region=3", ""):
        assert streamable(url) == url
    for url in ("http://pyrobuy.com/video/PB468.mp4", "https://www.shogunvulcan.com/storage/media/A B/C.mp4",
                "https://www.dropbox.com/s/abc/D.mp4?dl=0"):
        assert streamable(streamable(url)) == streamable(url)


def test_the_database_hands_out_and_stores_streamable_links(tmp_path):
    path = tmp_path / "db.csv"
    ProductDB([Record(name="Saturn Missile", video_url="http://dominatorfireworks.com/video/DM1.mp4",
                      confidence="high")], path).save()
    assert "https://dominatorfireworks.com/video/DM1.mp4" in path.read_text()
    path.write_text(path.read_text().replace("https://dominatorfireworks.com", "http://dominatorfireworks.com"))
    assert ProductDB.load(path).records[0].video_url == "https://dominatorfireworks.com/video/DM1.mp4"
