"""Fail when a newer Pulp has been out for 60 days. The answer comes from pypi.org."""
import datetime
import json
import re
import sys
import urllib.request

DAYS = 60
ours = dict(re.findall(r"^(pulpcore|pulp-python)==([\d.]+)", open("requirements.txt").read(), re.M))
if len(ours) != 2:
    sys.exit("Can't find both versions in requirements.txt")
number = lambda version: tuple(map(int, version.split(".")))
late = False
for name, version in ours.items():
    with urllib.request.urlopen(f"https://pypi.org/pypi/{name}/json", timeout=30) as answer:
        releases = json.load(answer)["releases"]
    newer = {v: files[0]["upload_time"][:10] for v, files in releases.items()
             if re.fullmatch(r"[\d.]+", v) and files and not files[0]["yanked"] and number(v) > number(version)}
    if version not in releases:
        sys.exit(f"pypi.org doesn't know {name} {version}")
    if not newer:
        print(f"{name} {version} is the newest")
        continue
    first = min(newer.values())
    days = (datetime.date.today() - datetime.date.fromisoformat(first)).days
    print(f"{name} {version}: {len(newer)} newer, the first one is {days} days old")
    late |= days >= DAYS
sys.exit("Upgrade Pulp. See the README." if late else 0)
