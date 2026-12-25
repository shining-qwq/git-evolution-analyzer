"""Independent checks for the Flask 3.1.0 example. Run after analyze.py."""
import csv
from pathlib import Path
import sqlite3
import subprocess
import sys
from collections import Counter

TIP = "ab8149664182b662453a563161aa89013c806dc9"


def verify(repo, output):
    def log(fmt, *options):
        return subprocess.check_output(
            ["git", "-C", repo, "log", "--no-merges", "--format=" + fmt, *options, TIP, "--"]
        ).splitlines()

    names = Counter(log("%an"))
    hashes = set(s.decode() for s in log("%H"))
    stats = log("", "-M50%", "--numstat")
    pairs = [line.split(b"\t", 2)[:2] for line in stats if line]
    added = sum(int(a) for a, d in pairs if a != b"-")
    removed = sum(int(d) for a, d in pairs if d != b"-")
    binary = pairs.count([b"-", b"-"])
    assert (len(hashes), len(names), len(pairs)) == (3718, 838, 8901)
    assert (added, removed, binary) == (107916, 73047, 71)
    db = sqlite3.connect((output / "git_history.db").resolve().as_uri() + "?mode=ro", uri=True)
    assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    assert set(row[0] for row in db.execute("SELECT sha FROM commits")) == hashes
    assert db.execute("SELECT count(*) FROM changes").fetchone() == (len(pairs),)
    assert db.execute("SELECT count(DISTINCT author) FROM commits").fetchone() == (len(names),)
    assert db.execute("SELECT count(*),sum(commits),sum(added),sum(removed),sum(binary) FROM monthly").fetchone() == (
        176, len(hashes), added, removed, binary)
    db.close()
    with (output / "commits.csv").open(encoding="utf-8-sig", newline="") as fp:
        assert {row["sha"] for row in csv.DictReader(fp)} == hashes
    print("PASS Flask 3.1.0 | Git, SQLite, CSV | 3718 commits, 838 names, 8901 changes")


if __name__ == "__main__":
    verify(sys.argv[1], Path(sys.argv[2]) if len(sys.argv) > 2 else Path("output"))
