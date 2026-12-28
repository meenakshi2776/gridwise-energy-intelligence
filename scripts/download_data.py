"""Download the two raw datasets into data/raw and verify their checksums.

Both files are unmodified copies hosted on GitHub. The originals are at the UCI
Machine Learning Repository (datasets 235 and 321); see docs/data_sources.md.
"""

import hashlib
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from gridwise import config

FILES = {
    config.HOUSEHOLD_RAW: (
        "https://raw.githubusercontent.com/jbrownlee/Datasets/master/household_power_consumption.zip",
        "9f84b46ade8a2d8e1286ec4b2b6c2987a45a755c59f263be3b3b3d10dfbda3ff",
    ),
    config.CLIENTS_RAW: (
        "https://raw.githubusercontent.com/laiguokun/multivariate-time-series-data/master/electricity/electricity.txt.gz",
        "3c4c069588198c1fcc95cace7bb69c99922129edfd673b7286661dad20badefa",
    ),
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    for path, (url, expected) in FILES.items():
        if not path.exists():
            print(f"Downloading {path.name}")
            urllib.request.urlretrieve(url, path)
        if sha256(path) != expected:
            raise SystemExit(f"{path.name} does not match the expected checksum. Delete it and retry.")
        print(f"{path.name}: verified")


if __name__ == "__main__":
    main()
