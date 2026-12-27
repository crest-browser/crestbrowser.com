#!/usr/bin/env python3
"""An announcement stays off the site until the release it names is out."""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import tempfile
import unittest


REPOSITORY_ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = REPOSITORY_ROOT / "scripts"


class AnnouncementReleaseTests(unittest.TestCase):
    def build(self, root: pathlib.Path, version: str) -> tuple[str, str, str]:
        """The release's page, the announcements list and the feed, with 0.13.0
        announced and `version` the only Mac Stable release out."""
        site = root / "site"
        history = root / "history.json"
        release = {"version": version, "date": "2026-12-16", "covers": [], "writeUp": None}
        history.write_text(
            json.dumps({"schema": 1, "platforms": {"mac": {"notes": {}, "channels": {"stable": [release]}}}})
        )
        data = root / "announcements"
        data.mkdir()
        (data / "crest-0.13").symlink_to(REPOSITORY_ROOT / "data" / "announcements" / "crest-0.13")
        for command in (
            ["build-release-pages.py", "--history", history, "--announcements", data, "--output", site / "releases"],
            ["build-announcement-pages.py", "--data", data, "--site", site, "--output", site / "announcements"],
        ):
            subprocess.run([sys.executable, SCRIPTS / command[0], *command[1:]], check=True, capture_output=True)
        return (
            (site / "releases" / "mac" / "stable" / version / "index.html").read_text(),
            (site / "announcements" / "index.html").read_text(),
            (site / "announcements" / "feed.xml").read_text(),
        )

    def test_announcement_and_video_appear_with_the_release(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            release, posts, feed = self.build(pathlib.Path(directory), "0.13.0")
        self.assertIn("/assets/announcements/crest-0.13/film.mp4", release)
        for page in (release, posts, feed):
            self.assertIn("/announcements/crest-0.13/", page)

    def test_nothing_shows_the_announcement_before_the_release(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            pages = self.build(pathlib.Path(directory), "0.12.9")
        for page in pages:
            self.assertNotIn("crest-0.13", page)


if __name__ == "__main__":
    unittest.main()
