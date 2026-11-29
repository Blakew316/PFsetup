"""PF Fireworks drive builder (Processor Freedom).

Reads a merchant spreadsheet (CSV or XLSX) of fireworks products, downloads each
product's demo video with yt-dlp, converts it to a format every Google TV box can
play, and writes a ``PFFireworks/`` folder (videos + catalog) ready to copy onto a
USB drive.
"""

__version__ = "0.1.0"

# Name of the folder the TV app looks for at the root of the drive.
LIBRARY_DIR = "PFFireworks"
VIDEOS_DIR = "videos"
CATALOG_JSON = "catalog.json"
CATALOG_CSV = "catalog.csv"
CATALOG_VERSION = 1
