"""Demo links in the form the TV players can stream.

Product pages publish demo links that a browser copes with but the TV players do not:

* Dominator, OX and Pyrobuy serve their product pages over https with valid certificates, yet those pages
  link the demo MP4s over plain http. The web TV and the Android TV app only stream https, so the links
  are upgraded for those sites (and only those: an unknown site may not answer over https at all).
* Shogun's file paths hold spaces, and some an HTML-escaped "&amp;". Players will not take a raw space in
  a URL; a browser would have sent %20, so that is what the link now says.
* A Dropbox file link ending in dl=0 opens Dropbox's preview page, not the video. raw=1 is Dropbox's
  documented way to get the file itself. Folder links stay as they are (only the phone can show those).

``streamable`` is idempotent, and the product database applies it when it loads and when it saves.
"""

from __future__ import annotations

from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit

# Sites whose pages were crawled over https (valid certificates) but which link their own videos over http.
HTTPS_HOSTS = frozenset({"dominatorfireworks.com", "oxfireworks.com", "pyrobuy.com"})

# Characters a URL path may carry as they are; anything else (spaces, non-ASCII) is percent-encoded.
_PATH_SAFE = "/%:@!$&'()*+,;=-._~"


def streamable(url: str) -> str:
    """Return ``url`` as the TV players can stream it; links that already work come back unchanged."""
    if not url or not url.lower().startswith(("http://", "https://")):
        return url
    # Only the explicit entity: a general HTML unescape would turn "&copy=" or "&region=" into symbols.
    parts = urlsplit(url.strip().replace("&amp;", "&"))
    host = parts.hostname or ""
    site = host[4:] if host.startswith("www.") else host
    scheme = "https" if parts.scheme == "http" and site in HTTPS_HOSTS and parts.port is None else parts.scheme
    path = quote(parts.path, safe=_PATH_SAFE)
    query = parts.query
    if site == "dropbox.com" and path.startswith(("/scl/fi/", "/s/")):
        pairs = [(k, v) for k, v in parse_qsl(query, keep_blank_values=True) if k not in ("dl", "raw")]
        query = urlencode(pairs + [("raw", "1")])
    return urlunsplit((scheme, parts.netloc, path, query, parts.fragment))
