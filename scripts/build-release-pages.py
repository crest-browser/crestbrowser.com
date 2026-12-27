#!/usr/bin/env python3
"""Build the product site's release notes from Crest's release history.

Reads the JSON Crest's `release:history` writes and renders
`site/releases/`, which is generated at deploy time and never committed:

- `/releases/<platform>/<channel>/<version>/`: one release, alone, with everything
  that changed in it. Every release of a channel has one.
- `/releases/<platform>/<channel>/`: the channel's timeline, every release in
  full, newest first. A release's version is its anchor there.
- `/releases/<platform>/` is the timeline of the platform's first channel, and
  `/releases/` is the Mac's Stable channel.
- `release.json` beside each release page, for Crest's own What's New.
- `index.json`, which the site's 404 page reads to send an address for a version
  without a page to the release that contains it.

The history says which releases each channel has and what changed in them;
this script only decides how they look. It runs no git and reads no release
note files, so it works from any checkout that has the history file.

A release an announcement in `data/announcements/` names as its release notes
opens with the announcement's video and a link to it, on the page of that
version in every channel. Crest opens that page after an update.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import datetime
import html
import json
import pathlib
import shutil
import sys
from typing import Optional

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from site_page import FOOTER, SITE_URL, banner, head_html, header_html, icon, inline, long_date, plain  # noqa: E402


REPOSITORY = pathlib.Path(__file__).resolve().parents[1]
STYLESHEET = "/assets/releases.css?v=20261227-releases-4"
# The release history format this script reads.
HISTORY_SCHEMA = 1


# MARK: - Types


@dataclass(frozen=True)
class Category:
    """A kind of change, as a heading with its icon and color."""

    key: str
    title: str
    icon: str
    color: str


@dataclass(frozen=True)
class Channel:
    platform: str
    slug: str
    title: str
    # One of the site's brand colors, which also names its `stack-` panel.
    tone: str

    @property
    def color(self) -> str:
        return f"var(--{self.tone})"

    @property
    def path(self) -> str:
        """The channel's timeline."""
        return f"/releases/{self.platform}/{self.slug}/"


@dataclass(frozen=True)
class Platform:
    slug: str
    title: str
    icon: str
    channels: tuple[Channel, ...]


@dataclass(frozen=True)
class Note:
    """A public change that reaches the release's platform."""

    identifier: str
    category: str
    message: str
    version: str


@dataclass(frozen=True)
class WriteUp:
    """A Stable or App Store release's curated notes, for its platform."""

    summary: Optional[str]
    sections: tuple[tuple[str, tuple[str, ...]], ...]


@dataclass(frozen=True)
class Film:
    label: str
    width: int
    height: int


@dataclass(frozen=True)
class Announcement:
    """The post about a release, with the video its page shows."""

    slug: str
    # The address of the release's own page, on the channel it was announced for.
    release_notes: str
    film: Optional[Film]

    @property
    def path(self) -> str:
        return f"/announcements/{self.slug}/"

    @property
    def assets(self) -> str:
        return f"/assets/announcements/{self.slug}"


@dataclass
class Release:
    channel: Channel
    version: str
    date: Optional[str]
    write_up: Optional[WriteUp]
    # Newest version first.
    notes: list[Note]

    @classmethod
    def from_document(cls, channel: Channel, document: dict, notes: dict[str, list[Note]]) -> "Release":
        """A release from the history, with the notes of the versions it covers."""
        write_up = document["writeUp"]
        return cls(
            channel,
            document["version"],
            document["date"],
            WriteUp(
                write_up["summary"],
                tuple((section["kind"], tuple(section["items"])) for section in write_up["sections"]),
            )
            if write_up is not None
            else None,
            [note for version in document["covers"] for note in notes.get(version, ())],
        )

    @property
    def path(self) -> str:
        return f"{self.channel.path}{self.version}/"

    @property
    def timeline_path(self) -> str:
        """The release's place in its channel's timeline."""
        return f"{self.channel.path}#{self.version}"

    def write_up_sections(self) -> list[tuple[str, list[str]]]:
        return [(section, list(items)) for section, items in self.write_up.sections] if self.write_up else []


# MARK: - Icons


ICONS = {
    "sparkles": icon('<path d="M10 3.5l1.6 4.6 4.6 1.6-4.6 1.6L10 15.9l-1.6-4.6-4.6-1.6 4.6-1.6z"/><path d="M18 14l.8 2.2 2.2.8-2.2.8L18 20l-.8-2.2-2.2-.8 2.2-.8z"/>'),
    "arrow-up": icon('<circle cx="12" cy="12" r="9"/><path d="M12 16.5v-9M8 11l4-4 4 4"/>'),
    "check": icon('<circle cx="12" cy="12" r="9"/><path d="M8 12.4l2.8 2.8L16.2 9.6"/>'),
    "shield": icon('<path d="M12 3l7 3v5.5c0 4.3-3 7.9-7 9.5-4-1.6-7-5.2-7-9.5V6z"/><path d="M9 12l2.2 2.2L15.5 10"/>'),
    "minus": icon('<circle cx="12" cy="12" r="9"/><path d="M8 12h8"/>'),
    "info": icon('<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5M12 7.6v.1"/>'),
    "swap": icon('<path d="M7 7h11l-3-3M17 17H6l3 3"/>'),
    "mac": icon(
        '<path d="M12 7.6c-1.1-.7-2.3-1.2-3.6-1.2-2.7 0-4.4 2.3-4.4 5.4 0 3.8 2.3 8.9 4.7 8.9 1.2 0 2-.7 3.3-.7s2.1.7 3.3.7'
        'c1.7 0 3.3-2.3 4.2-4.7-1.6-.6-2.7-2-2.7-3.7 0-1.5.9-2.8 2.2-3.5-.9-1.5-2.1-2.4-3.4-2.4-1.3 0-2.5.5-3.6 1.2z"/>'
        '<path d="M12.2 4.7c0-1.4 1.1-2.6 2.6-2.8 0 1.5-1.1 2.7-2.6 2.8z"/>'
    ),
    "phone": icon('<rect x="6.5" y="2.5" width="11" height="19" rx="2.6"/><path d="M10.5 18.5h3"/>'),
    "windows": icon('<path d="M3 5.5 21 3v18L3 18.5zM11 4.4v15.2M3 12h18"/>'),
}

# MARK: - Catalog of channels


NOTE_CATEGORIES = (
    Category("new", "New", "sparkles", "var(--sky)"),
    Category("improved", "Improved", "arrow-up", "var(--butter)"),
    Category("fixed", "Fixed", "check", "var(--sage)"),
)
SECTION_CATEGORIES = {
    "added": Category("added", "Added", "sparkles", "var(--sky)"),
    "changed": Category("changed", "Changed", "swap", "var(--butter)"),
    "fixed": Category("fixed", "Fixed", "check", "var(--sage)"),
    "security": Category("security", "Security", "shield", "var(--coral)"),
    "removed": Category("removed", "Removed", "minus", "#C9D2E3"),
    "upgrading": Category("upgrading", "Upgrading", "info", "var(--field)"),
}

PLATFORMS = (
    Platform(
        "mac",
        "Mac",
        "mac",
        (
            Channel("mac", "stable", "Stable", "sage"),
            Channel("mac", "nightly", "Nightly", "slate"),
            Channel("mac", "development", "Development", "butter"),
        ),
    ),
    Platform(
        "ios",
        "iPhone and iPad",
        "phone",
        (
            Channel("ios", "app-store", "App Store", "sky"),
            Channel("ios", "testflight", "TestFlight", "coral"),
        ),
    ),
    Platform(
        "windows",
        "Windows",
        "windows",
        (Channel("windows", "development", "Development", "butter"),),
    ),
)

# MARK: - Release history


def read_history(path: pathlib.Path) -> dict[tuple[str, str], list[Release]]:
    """Every channel's releases, newest first, from the exported history."""
    document = json.loads(path.read_text(encoding="utf-8"))
    if document.get("schema") != HISTORY_SCHEMA:
        raise SystemExit(f"{path} is release history schema {document.get('schema')}; this site reads {HISTORY_SCHEMA}.")
    channels = {(channel.platform, channel.slug): channel for platform in PLATFORMS for channel in platform.channels}
    releases: dict[tuple[str, str], list[Release]] = {key: [] for key in channels}
    for platform, section in document["platforms"].items():
        notes = {
            version: [Note(note["id"], note["category"], note["message"], version) for note in items]
            for version, items in section["notes"].items()
        }
        for slug, items in section["channels"].items():
            channel = channels.get((platform, slug))
            if channel is None:
                raise SystemExit(f"{path} has releases for {platform}/{slug}, a channel the site doesn't show yet.")
            releases[(platform, slug)] = [Release.from_document(channel, item, notes) for item in items]
    return releases


# MARK: - Announcements


def read_announcements(data: pathlib.Path, assets: pathlib.Path) -> list[Announcement]:
    """The announcements that name a release's page."""
    announcements = []
    for path in sorted(data.glob("*/post.json")):
        post = json.loads(path.read_text(encoding="utf-8"))
        if not post.get("releaseNotes"):
            continue
        slug = path.parent.name
        film = None
        if post.get("film"):
            size = json.loads((assets / slug / "media.json").read_text(encoding="utf-8"))["film"]
            film = Film(post["film"]["label"], size["width"], size["height"])
        announcements.append(Announcement(slug, post["releaseNotes"], film))
    return announcements


# MARK: - Text


def short_date(day: Optional[str]) -> str:
    if not day:
        return ""
    value = datetime.date.fromisoformat(day)
    return f"{value:%b} {value.day}"


def month_name(month: str) -> str:
    """A `YYYY-MM` month as its name and year."""
    return f"{datetime.date.fromisoformat(f'{month}-01'):%B %Y}"


def time_element(day: Optional[str], text: str) -> str:
    return f'<time datetime="{day}">{text}</time>' if day else ""


def description_for(release: Release) -> str:
    if release.write_up and release.write_up.summary:
        text = plain(release.write_up.summary)
    else:
        notes = release.notes
        lead = plain(notes[0].message) if notes else "Behind-the-scenes improvements."
        text = f"What changed in Crest {release.version} for {platform_named(release.channel.platform).title}: {lead}"
    return text if len(text) <= 160 else text[:157].rsplit(" ", 1)[0] + "…"


def platform_named(slug: str) -> Platform:
    return next(platform for platform in PLATFORMS if platform.slug == slug)


# MARK: - Rendering


def group_html(category: Category, items: list[str], level: int) -> str:
    rows = "".join(f"<li>{inline(item)}</li>" for item in items)
    return (
        f'<section class="rn-group" style="--rn-color: {category.color}">'
        f'<h{level} class="rn-kind"><span class="rn-icon">{ICONS[category.icon]}</span>{category.title}</h{level}>'
        f"<ul>{rows}</ul></section>"
    )


def notes_html(notes: list[Note], level: int) -> str:
    groups = []
    for category in NOTE_CATEGORIES:
        items = [note.message for note in notes if note.category == category.key]
        if items:
            groups.append(group_html(category, items, level))
    return "".join(groups)


def announcement_html(announcement: Announcement) -> str:
    """The announcement's video, and the way to the announcement."""
    film = ""
    if announcement.film:
        film = (
            f'<video controls muted playsinline preload="metadata" poster="{announcement.assets}/poster.webp" '
            f'width="{announcement.film.width}" height="{announcement.film.height}" '
            f'aria-label="{html.escape(announcement.film.label)}">'
            f'<source src="{announcement.assets}/film.mp4" type="video/mp4"></video>'
        )
    return (
        f'<div class="rn-announcement">{film}'
        f'<a class="button button-primary button-medium" href="{announcement.path}">Read the full announcement</a></div>'
    )


def release_html(release: Release, *, in_timeline: bool, announcement: Optional[Announcement] = None) -> str:
    """A release's card, with everything that changed in it. In a timeline it
    sits under its month, holds its anchor, and its version opens its page. On
    its own page, its `announcement` comes first."""
    notes = release.notes
    level = 3 if in_timeline else 2
    body = [announcement_html(announcement)] if announcement else []
    if release.write_up is not None:
        if release.write_up.summary:
            body.append(f'<p class="rn-summary">{inline(release.write_up.summary)}</p>')
        for section, items in release.write_up_sections():
            body.append(group_html(SECTION_CATEGORIES[section], items, level + 1))
        if notes:
            body.append(
                f'<details class="rn-all"><summary>All changes <span>{len(notes)}</span></summary>'
                f"{notes_html(notes, level + 1)}</details>"
            )
    elif notes:
        body.append(notes_html(notes, level + 1))
    else:
        body.append('<p class="rn-quiet">Behind-the-scenes improvements.</p>')
    anchor = f' id="{release.version}"' if in_timeline else ""
    version = f'<a href="{release.path}">{release.version}</a>' if in_timeline else release.version
    return (
        f'<article class="rn-release"{anchor}>'
        f'<header><h{level} class="rn-version">{version}</h{level}>'
        f"{time_element(release.date, long_date(release.date))}</header>"
        f'{"".join(body)}</article>'
    )


def by_month(releases: list[Release]) -> list[tuple[str, list[Release]]]:
    """Releases, newest first, under their `YYYY-MM` months. One without a
    date stays in its order, under the month of the release after it."""
    months: list[tuple[str, list[Release]]] = []
    month = next((release.date[:7] for release in releases if release.date), None)
    if month is None:
        raise SystemExit(f"No {releases[0].channel.path} release has a date.")
    for release in releases:
        month = release.date[:7] if release.date else month
        if not months or months[-1][0] != month:
            months.append((month, []))
        months[-1][1].append(release)
    return months


class Site:
    """Every channel's releases, and the pages that show them."""

    def __init__(
        self, releases: dict[tuple[str, str], list[Release]], announcements: list[Announcement]
    ) -> None:
        self.releases = releases
        # An announcement whose release isn't out yet has no page to link to.
        versions = {release.path: release.version for items in releases.values() for release in items}
        self.announcements = {
            versions[announcement.release_notes]: announcement
            for announcement in announcements
            if announcement.release_notes in versions
        }

    def channels(self, platform: Platform) -> list[Channel]:
        return [channel for channel in platform.channels if self.releases[(platform.slug, channel.slug)]]

    def default_channel(self, platform: Platform) -> Optional[Channel]:
        channels = self.channels(platform)
        return channels[0] if channels else None

    def switcher_html(self, current: Channel) -> str:
        platforms = []
        for platform in PLATFORMS:
            if not self.channels(platform):
                continue
            selected = ' aria-current="page"' if platform.slug == current.platform else ""
            platforms.append(
                f'<a href="/releases/{platform.slug}/"{selected}>{ICONS[platform.icon]}{platform.title}</a>'
            )
        channels = []
        for channel in self.channels(platform_named(current.platform)):
            latest = self.releases[(channel.platform, channel.slug)][0]
            selected = ' aria-current="page"' if channel == current else ""
            channels.append(
                f'<a class="rn-channel" href="{channel.path}"{selected}>'
                f"{banner(channel.color, 'rn-banner')}<strong>{channel.title}</strong>"
                f"<span>{' · '.join(filter(None, (str(latest.version), short_date(latest.date))))}</span></a>"
            )
        return (
            f'<nav class="rn-platforms" aria-label="Platform">{"".join(platforms)}</nav>'
            f'<nav class="rn-channels" aria-label="Channel">{"".join(channels)}</nav>'
        )

    def timeline_html(self, channel: Channel, canonical: str) -> str:
        """Every release of the channel in full, newest first, by month."""
        releases = self.releases[(channel.platform, channel.slug)]
        platform = platform_named(channel.platform)
        months = by_month(releases)
        links = "".join(f'<a href="#{month}">{month_name(month)}</a>' for month, _ in months)
        sections = "".join(
            f'<section class="rn-month"><h2 id="{month}">{month_name(month)}</h2>'
            f'{"".join(release_html(release, in_timeline=True) for release in items)}</section>'
            for month, items in months
        )
        return self.page_html(
            channel,
            canonical,
            title=f"Crest for {platform.title} Release Notes · {channel.title}",
            description=f"Every {channel.title} release of Crest for {platform.title} and what changed in it, newest first.",
            head=self.switcher_html(channel) + f'<nav class="rn-months" aria-label="Month">{links}</nav>',
            content=f'<div class="rn-timeline">{sections}</div>',
        )

    def release_page_html(self, release: Release) -> str:
        """One release, alone, with the way to its place in the timeline."""
        channel = release.channel
        platform = platform_named(channel.platform)
        card = release_html(release, in_timeline=False, announcement=self.announcements.get(release.version))
        return self.page_html(
            channel,
            release.path,
            title=f"Crest {release.version} for {platform.title} · {channel.title} Release Notes",
            description=description_for(release),
            json_path=f"{release.path}release.json",
            head=(
                f'<nav class="rn-channels" aria-label="Release notes"><a class="rn-channel" href="{release.timeline_path}">'
                f"{banner(channel.color, 'rn-banner')}<strong>View timeline</strong>"
                f"<span>{platform.title} · {channel.title}</span></a></nav>"
            ),
            content=f'<div class="rn-single">{card}</div>',
        )

    def page_html(
        self,
        channel: Channel,
        canonical: str,
        *,
        title: str,
        description: str,
        head: str,
        content: str,
        json_path: Optional[str] = None,
    ) -> str:
        """The page both views share: the channel's panel, then `content`."""
        return (
            head_html(title, description, canonical, stylesheet=STYLESHEET, json_path=json_path)
            + "\n"
            + header_html(body_class="rn-page", main_id="release-notes", skip_label="Skip to release notes")
            + f"""
  <main id="release-notes" class="rn" style="--rn-accent: {channel.color}">
    <section class="rn-head stack-{channel.tone}">
      <div class="rn-head-inner">
        <h1>Release notes</h1>
        {head}
      </div>
    </section>
    {content}
  </main>
"""
            + FOOTER
        )

    def release_document(self, release: Release, older: Optional[Release], newer: Optional[Release]) -> dict:
        return {
            "platform": release.channel.platform,
            "channel": release.channel.slug,
            "version": str(release.version),
            "date": release.date,
            "url": f"{SITE_URL}{release.path}",
            "summary": release.write_up.summary if release.write_up else None,
            "sections": [{"kind": section, "items": items} for section, items in release.write_up_sections()],
            "notes": [
                {"id": note.identifier, "category": note.category, "message": note.message, "version": note.version}
                for note in release.notes
            ],
            "previous": str(older.version) if older else None,
            "next": str(newer.version) if newer else None,
        }

    def manifest(self) -> dict:
        platforms = {}
        for platform in PLATFORMS:
            channels = self.channels(platform)
            if not channels:
                continue
            platforms[platform.slug] = {
                "title": platform.title,
                "defaultChannel": channels[0].slug,
                "channels": {
                    channel.slug: [str(release.version) for release in self.releases[(platform.slug, channel.slug)]]
                    for channel in channels
                },
            }
        return {"platforms": platforms}

    def write(self, output: pathlib.Path) -> int:
        if output.exists():
            shutil.rmtree(output)
        pages = 0

        def write_page(path: str, contents: str) -> None:
            nonlocal pages
            target = output / path.removeprefix("/releases/") / "index.html"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(contents)
            pages += 1

        for platform in PLATFORMS:
            for channel in self.channels(platform):
                releases = self.releases[(platform.slug, channel.slug)]
                write_page(channel.path, self.timeline_html(channel, channel.path))
                for index, release in enumerate(releases):
                    write_page(release.path, self.release_page_html(release))
                    older = releases[index + 1] if index + 1 < len(releases) else None
                    newer = releases[index - 1] if index > 0 else None
                    document = self.release_document(release, older, newer)
                    (output / release.path.removeprefix("/releases/") / "release.json").write_text(
                        json.dumps(document, indent=2, ensure_ascii=False) + "\n"
                    )
            default = self.default_channel(platform)
            if default is not None:
                platform_path = f"/releases/{platform.slug}/"
                write_page(platform_path, self.timeline_html(default, platform_path))

        mac_stable = next(channel for channel in PLATFORMS[0].channels if channel.slug == "stable")
        write_page("/releases/", self.timeline_html(mac_stable, "/releases/"))
        (output / "index.json").write_text(json.dumps(self.manifest(), separators=(",", ":")) + "\n")
        return pages


# MARK: - Command line


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--history",
        type=pathlib.Path,
        required=True,
        help="the JSON Crest's release:history writes",
    )
    parser.add_argument(
        "--output",
        type=pathlib.Path,
        default=REPOSITORY / "site" / "releases",
    )
    parser.add_argument("--announcements", type=pathlib.Path, default=REPOSITORY / "data" / "announcements")
    parser.add_argument(
        "--announcement-assets", type=pathlib.Path, default=REPOSITORY / "site" / "assets" / "announcements"
    )
    return parser.parse_args()


def main() -> int:
    arguments = parse_arguments()
    releases = read_history(arguments.history)
    site = Site(releases, read_announcements(arguments.announcements, arguments.announcement_assets))
    pages = site.write(arguments.output)
    counts = ", ".join(f"{platform}/{channel} {len(items)}" for (platform, channel), items in releases.items())
    print(f"Wrote {pages} release pages to {arguments.output} ({counts}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
