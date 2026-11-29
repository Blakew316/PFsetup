"""Builds the LG webOS .ipk from dist/pf-fireworks-webos without LG's CLI.

An .ipk is an ar archive (like a .deb): debian-binary, control.tar.gz, data.tar.gz. The app goes to
usr/palm/applications/<id>/ and its package description to usr/palm/packages/<id>/packageinfo.json,
the layout ares-package produces. Usage: python3 make_ipk.py [app folder] [output folder]
"""
import io, json, os, sys, tarfile, time

src = sys.argv[1] if len(sys.argv) > 1 else "dist/pf-fireworks-webos"
out_dir = sys.argv[2] if len(sys.argv) > 2 else "dist"
info = json.load(open(os.path.join(src, "appinfo.json")))
app_id, version = info["id"], info["version"]
now = int(time.time())

def targz(entries):
    """entries: list of (path in archive, bytes or None for a directory)."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz", format=tarfile.GNU_FORMAT) as tar:
        for path, data in entries:
            ti = tarfile.TarInfo(path)
            ti.mtime, ti.uid, ti.gid, ti.uname, ti.gname = now, 0, 0, "root", "root"
            if data is None:
                ti.type, ti.mode = tarfile.DIRTYPE, 0o755
                tar.addfile(ti)
            else:
                ti.size, ti.mode = len(data), 0o644
                tar.addfile(ti, io.BytesIO(data))
    return buf.getvalue()

app_root = f"./usr/palm/applications/{app_id}"
pkg_root = f"./usr/palm/packages/{app_id}"
entries = [("./", None), ("./usr", None), ("./usr/palm", None), ("./usr/palm/applications", None), (app_root, None),
           ("./usr/palm/packages", None), (pkg_root, None)]
size = 0
for name in sorted(os.listdir(src)):
    data = open(os.path.join(src, name), "rb").read()
    size += len(data)
    entries.append((f"{app_root}/{name}", data))
packageinfo = json.dumps({"app": app_id, "id": app_id, "loc_name": info["title"], "package_format_version": 2,
                          "vendor": info["vendor"], "version": version}, indent=2).encode()
entries.append((f"{pkg_root}/packageinfo.json", packageinfo))

control = (f"Package: {app_id}\nVersion: {version}\nSection: misc\nPriority: optional\nArchitecture: all\n"
           f"Installed-Size: {max(1, (size + len(packageinfo)) // 1024)}\nMaintainer: {info['vendor']}\n"
           f"Description: {info['title']}\nwebOS-Package-Format-Version: 2\nwebOS-Packager-Version: 3.2.6\n").encode()

members = [("debian-binary", b"2.0\n"), ("control.tar.gz", targz([("./", None), ("./control", control)])),
           ("data.tar.gz", targz(entries))]
ar = io.BytesIO()
ar.write(b"!<arch>\n")
for name, data in members:  # BSD-style member names (no trailing slash), as dpkg writes them
    ar.write(f"{name:<16}{now:<12}{0:<6}{0:<6}{'100644':<8}{len(data):<10}`\n".encode())
    ar.write(data)
    if len(data) % 2: ar.write(b"\n")
path = os.path.join(out_dir, f"{app_id}_{version}_all.ipk")
open(path, "wb").write(ar.getvalue())
print(path, len(ar.getvalue()), "bytes")
