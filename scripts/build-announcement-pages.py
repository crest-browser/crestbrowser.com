#!/usr/bin/env python3
"""Build the product site's announcements from the posts in `data/announcements/`.

Each folder in `data/announcements/` is one post, named for its address:
`crest-0.13` is `/announcements/crest-0.13/`. It holds:

- `post.json`: the title, the day, the one line the list shows, the opening
  paragraph, the post's color, its release notes page, and the alt text and
  captions of its artwork, video, cards and screenshots.
- `changes.md`: what changed, as `## Section` headings over `- **Lead.** text`
  items, with items indented under an item for its details.

Its pictures and video are in `site/assets/announcements/<slug>/`, made by
`prepare-announcement-media.py`. This script renders `site/announcements/`,
which is generated at deploy time and never committed:

- `/announcements/`: every post, newest first.
- `/announcements/<slug>/`: one post.
- `/announcements/feed.xml`: the posts as an Atom feed.
- `/announcements/sitemap.xml`: the posts, for search engines.

A post waits for the release it announces: until its release notes page is in
`site/releases/`, which `build-release-pages.py` writes first, none of these
show it. So a post can merge before its release, and both go live together.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import datetime
import html
import json
import pathlib
import re
import shutil
import sys
from typing import Optional
from xml.etree import ElementTree

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from site_page import (  # noqa: E402
    ANNOUNCEMENTS_FEED,
    ANNOUNCEMENTS_FEED_TITLE,
    BANNER_PATH,
    DEFAULT_SHARE_IMAGE,
    FOOTER,
    SITE_URL,
    ShareImage,
    head_html,
    header_html,
    icon,
    inline,
    long_date,
    plain,
)


REPOSITORY = pathlib.Path(__file__).resolve().parents[1]
STYLESHEET = "/assets/announcements.css?v=20261216-announcements-1"
# The brand colors a post can wear; each names the site's `stack-` panel.
TONES = ("sky", "butter", "coral", "sage", "slate", "ink")
# The numbered banners beside a post's sections take these in turn.
BADGE_COLORS = ("#F2C14E", "#E9604B", "#62A9D8", "#8DBF9A")

ICONS = {
    "arrow-left": icon('<path d="M19 12H5M11 6l-6 6 6 6"/>'),
    "feed": icon('<path d="M5 11a8 8 0 0 1 8 8M5 5a14 14 0 0 1 14 14"/><circle cx="6" cy="18" r="1.2" fill="currentColor"/>'),
}

# Every post ends with where to get Crest today, whichever release it's about.
PLATFORMS = (
    (
        "Mac",
        "Apple silicon or Intel · macOS 15 or later",
        "Signed, notarized download with built-in updates, or <code>brew install --cask crest-browser</code>",
        "Download for Mac",
        "https://github.com/crest-browser/Crest/releases/latest",
    ),
    (
        "iPhone and iPad",
        "iOS and iPadOS 26.1 or later",
        'On the App Store, with betas on <a href="https://testflight.apple.com/join/vV1CM49Q">TestFlight</a>.',
        "App Store",
        "https://apps.apple.com/us/app/crest-browser/id6797335023",
    ),
    (
        "Windows",
        "64-bit Windows · Alpha",
        "Alpha installers come out as Development releases on GitHub. Expect rough edges.",
        "Windows alpha",
        "https://github.com/crest-browser/Crest/releases?q=prerelease%3Atrue+%22for+Windows%22",
    ),
)


# MARK: - Posts


@dataclass(frozen=True)
class Figure:
    name: str
    alt: str
    caption: str


@dataclass(frozen=True)
class Change:
    lead: Optional[str]
    text: str
    details: tuple[str, ...]


@dataclass(frozen=True)
class Section:
    title: str
    anchor: str
    changes: tuple[Change, ...]


@dataclass(frozen=True)
class Announcement:
    slug: str
    title: str
    date: str
    line: str
    summary: str
    tone: str
    release_notes: Optional[str]
    artwork_alt: str
    film_label: Optional[str]
    cards: tuple[Figure, ...]
    screenshots: tuple[Figure, ...]
    sections: tuple[Section, ...]
    media: dict

    @property
    def path(self) -> str:
        return f"/announcements/{self.slug}/"

    @property
    def url(self) -> str:
        return f"{SITE_URL}{self.path}"

    @property
    def assets(self) -> str:
        return f"/assets/announcements/{self.slug}"

    @property
    def share_image(self) -> ShareImage:
        share = self.media["share"]
        return ShareImage(f"{self.assets}/share.jpg", share["width"], share["height"], self.artwork_alt)


class PostError(SystemExit):
    pass


def read_changes(path: pathlib.Path) -> tuple[Section, ...]:
    """The sections of a post's `changes.md`."""
    heading = re.compile(r"^## (?P<title>.+)$")
    item = re.compile(r"^(?P<indent> *)- (?P<text>.+)$")
    lead = re.compile(r"^\*\*(?P<lead>[^*]+)\*\*\s*(?P<text>.*)$")
    sections: list[tuple[str, list[Change]]] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        if match := heading.match(line):
            sections.append((match.group("title").strip(), []))
            continue
        match = item.match(line)
        if match is None or not sections:
            raise PostError(f"{path}:{number}: expected a ## heading or a - item, found {line!r}.")
        changes = sections[-1][1]
        text = match.group("text").strip()
        if match.group("indent"):
            if not changes:
                raise PostError(f"{path}:{number}: a detail needs an item above it.")
            last = changes[-1]
            changes[-1] = Change(last.lead, last.text, last.details + (text,))
        elif parts := lead.match(text):
            changes.append(Change(parts.group("lead").strip(), parts.group("text"), ()))
        else:
            changes.append(Change(None, text, ()))
    anchors: set[str] = set()
    result = []
    for title, changes in sections:
        if not changes:
            raise PostError(f"{path}: the section {title!r} has no items.")
        anchor = re.sub(r"[^a-z0-9]+", "-", plain(title).lower()).strip("-")
        while anchor in anchors:
            anchor += "-more"
        anchors.add(anchor)
        result.append(Section(title, anchor, tuple(changes)))
    return tuple(result)


def read_post(folder: pathlib.Path, assets: pathlib.Path) -> Announcement:
    slug = folder.name
    document = json.loads((folder / "post.json").read_text(encoding="utf-8"))
    media_path = assets / slug / "media.json"
    if not media_path.exists():
        raise PostError(f"{media_path} is missing: run prepare-announcement-media.py {slug}.")
    media = json.loads(media_path.read_text(encoding="utf-8"))

    def required(key: str) -> str:
        value = document.get(key)
        if not isinstance(value, str) or not value.strip():
            raise PostError(f"{folder / 'post.json'} needs {key!r}.")
        return value.strip()

    datetime.date.fromisoformat(required("date"))
    tone = required("tone")
    if tone not in TONES:
        raise PostError(f"{folder / 'post.json'}: tone {tone!r} isn't one of {', '.join(TONES)}.")

    def figures(kind: str) -> tuple[Figure, ...]:
        items = tuple(Figure(item["name"], item["alt"], item["caption"]) for item in document.get(kind) or ())
        for item in items:
            if item.name not in media.get(kind, {}):
                raise PostError(f"{media_path} has no {kind} picture named {item.name!r}.")
        return items

    film = document.get("film")
    if film and "film" not in media:
        raise PostError(f"{media_path} has no film.")
    return Announcement(
        slug=slug,
        title=required("title"),
        date=required("date"),
        line=required("line"),
        summary=required("summary"),
        tone=tone,
        release_notes=document.get("releaseNotes"),
        artwork_alt=document["artwork"]["alt"],
        film_label=film["label"] if film else None,
        cards=figures("cards"),
        screenshots=figures("screenshots"),
        sections=read_changes(folder / "changes.md"),
        media=media,
    )


def read_posts(data: pathlib.Path, assets: pathlib.Path) -> list[Announcement]:
    """Every post, newest first."""
    posts = [read_post(folder, assets) for folder in sorted(data.iterdir()) if (folder / "post.json").exists()]
    return sorted(posts, key=lambda post: (post.date, post.slug), reverse=True)


def is_released(post: Announcement, site: pathlib.Path) -> bool:
    """Whether the post's release notes page is built, or it names none."""
    return post.release_notes is None or (site / post.release_notes.strip("/") / "index.html").exists()


# MARK: - Rendering


def time_element(day: str) -> str:
    return f'<time datetime="{day}">{long_date(day)}</time>'


def picture(base: str, sizes: dict, sizes_attribute: str, alt: str, *, lazy: bool = True, extra: str = "") -> str:
    """An `img` that picks the WebP width the layout needs."""
    widths = sizes["widths"]
    srcset = ", ".join(f"{base}-{width}.webp {width}w" for width in widths)
    fallback = f"{base}-{widths[-1] if len(widths) < 3 else widths[1]}.webp"
    loading = ' loading="lazy" decoding="async"' if lazy else ' fetchpriority="high"'
    return (
        f'<img src="{fallback}" srcset="{srcset}" sizes="{sizes_attribute}" '
        f'width="{sizes["width"]}" height="{sizes["height"]}" alt="{html.escape(alt)}"{loading}{extra}>'
    )


def badge(number: int) -> str:
    color = BADGE_COLORS[(number - 1) % len(BADGE_COLORS)]
    return (
        f'<svg class="badge" viewBox="0 0 32 36" aria-hidden="true"><path d="{BANNER_PATH}" fill="{color}"/>'
        f'<text x="16" y="19" text-anchor="middle">{number:02d}</text></svg>'
    )


def change_html(change: Change) -> str:
    lead = f"<strong>{inline(change.lead)}</strong> " if change.lead else ""
    details = (
        f'<ul>{"".join(f"<li>{inline(detail)}</li>" for detail in change.details)}</ul>' if change.details else ""
    )
    return f"<li>{lead}{inline(change.text)}{details}</li>"


def sections_html(post: Announcement) -> str:
    return "".join(
        f'<section id="{section.anchor}" aria-labelledby="{section.anchor}-title">{badge(number)}'
        f'<h2 id="{section.anchor}-title">{inline(section.title)}</h2>'
        f'<ul class="an-changes">{"".join(change_html(change) for change in section.changes)}</ul></section>'
        for number, section in enumerate(post.sections, start=1)
    )


FIGURE_SIZES = "(max-width: 760px) calc(100vw - 32px), (max-width: 1264px) calc(50vw - 44px), 588px"


def figures_html(post: Announcement, kind: str, framed: bool) -> str:
    figures = []
    for figure in getattr(post, kind):
        sizes = post.media[kind][figure.name]
        base = f"{post.assets}/{kind}/{figure.name}"
        largest = f"{base}-{sizes['widths'][-1]}.webp"
        frame = ' class="an-frame"' if framed else ""
        figures.append(
            f'<figure class="an-figure"><a{frame} href="{largest}">'
            f"{picture(base, sizes, FIGURE_SIZES, figure.alt)}</a>"
            f"<figcaption>{html.escape(figure.caption)}</figcaption></figure>"
        )
    return "".join(figures)


def gallery_html(post: Announcement, kind: str, title: str, framed: bool) -> str:
    if not getattr(post, kind):
        return ""
    return (
        f'<section class="an-section" id="{kind}" aria-labelledby="{kind}-title">'
        f'<h2 id="{kind}-title">{title}</h2>'
        f'<div class="an-figures">{figures_html(post, kind, framed)}</div></section>'
    )


def get_html() -> str:
    rows = "".join(
        f'<div class="platform"><div><h3>{name}</h3><small>{detail}</small></div><p>{text}</p>'
        f'<a class="button button-primary button-medium" href="{href}">{label}</a></div>'
        for name, detail, text, label, href in PLATFORMS
    )
    return (
        '<section class="an-get" id="get" aria-labelledby="get-title"><div class="get">'
        '<img src="/assets/crest-logo.svg" alt="" width="150" height="150">'
        '<h2 id="get-title">Claim your crest.</h2>'
        f'<div class="platforms">{rows}</div></div></section>'
    )


def structured_data(post: Announcement) -> str:
    document = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": post.title,
        "description": post.line,
        "datePublished": post.date,
        "url": post.url,
        "image": f"{SITE_URL}{post.assets}/share.jpg",
        "author": {"@type": "Organization", "name": "Crest", "url": f"{SITE_URL}/"},
        "publisher": {"@type": "Organization", "name": "Crest", "url": f"{SITE_URL}/"},
    }
    return f'<script type="application/ld+json">{json.dumps(document, ensure_ascii=False)}</script>'


def post_html(post: Announcement) -> str:
    artwork = post.media["artwork"]
    notes = (
        f'<a class="button button-secondary" href="{post.release_notes}">Release notes</a>' if post.release_notes else ""
    )
    film = ""
    if post.film_label:
        size = post.media["film"]
        film = (
            f'<section class="an-film" aria-label="{html.escape(post.film_label)}">'
            f'<video controls muted playsinline preload="metadata" poster="{post.assets}/poster.webp" '
            f'width="{size["width"]}" height="{size["height"]}">'
            f'<source src="{post.assets}/film.mp4" type="video/mp4"></video></section>'
        )
    contents = "".join(f'<a href="#{section.anchor}">{inline(section.title)}</a>' for section in post.sections)
    return (
        head_html(
            post.title,
            post.line,
            post.path,
            stylesheet=STYLESHEET,
            image=post.share_image,
            published=post.date,
        )
        + "\n"
        + header_html(body_class="an-page", main_id="announcement", skip_label="Skip to the announcement", current="/announcements/")
        + f"""
  <main id="announcement" class="an an-post" style="--an-tone: var(--{post.tone})">
    <section class="page-hero an-hero stack-{post.tone}" aria-labelledby="post-title">
      <div class="an-hero-inner">
        <a class="an-back" href="/announcements/">{ICONS["arrow-left"]}Announcements</a>
        {time_element(post.date)}
        <h1 id="post-title">{html.escape(post.title)}</h1>
        <p class="an-summary">{inline(post.summary)}</p>
        <div class="an-actions"><a class="button button-primary" href="#get">Download</a>{notes}</div>
      </div>
    </section>
    <figure class="an-art">{picture(f"{post.assets}/artwork", artwork, "(max-width: 640px) calc(100vw - 32px), (max-width: 1264px) calc(100vw - 64px), 1200px", post.artwork_alt, lazy=False)}</figure>
    {film}
    {gallery_html(post, "cards", "Highlights", framed=False)}
    <div class="page-layout an-layout" id="changes">
      <aside class="page-nav" aria-label="Changes in this release">
        <p class="label">Changes</p>
        {contents}
      </aside>
      <article class="page-article">{sections_html(post)}</article>
    </div>
    {gallery_html(post, "screenshots", "Screenshots", framed=True)}
    {get_html()}
    {structured_data(post)}
  </main>
"""
        + FOOTER
    )


def list_html(posts: list[Announcement]) -> str:
    entries = []
    for index, post in enumerate(posts):
        artwork = post.media["artwork"]
        image = picture(
            f"{post.assets}/artwork", artwork, "(max-width: 760px) calc(100vw - 32px), 480px", "", lazy=index > 0
        )
        entries.append(
            f'<li class="an-entry" style="--an-tone: var(--{post.tone})"><a href="{post.path}">{image}'
            f'<span class="an-entry-text">{time_element(post.date)}<h2>{html.escape(post.title)}</h2>'
            f"<span>{html.escape(post.line)}</span></span></a></li>"
        )
    return (
        head_html(
            "Crest Announcements",
            "Every Crest release, with its video, screenshots and everything that changed.",
            "/announcements/",
            stylesheet=STYLESHEET,
            image=posts[0].share_image if posts else DEFAULT_SHARE_IMAGE,
        )
        + "\n"
        + header_html(body_class="an-page", main_id="announcements", skip_label="Skip to the announcements", current="/announcements/")
        + f"""
  <main id="announcements" class="an">
    <section class="page-hero an-hero stack-ink" aria-labelledby="announcements-title">
      <div class="an-hero-inner an-list-head">
        <h1 id="announcements-title">Announcements</h1>
        <a class="button button-secondary button-small" href="{ANNOUNCEMENTS_FEED}">{ICONS["feed"]}Subscribe</a>
      </div>
    </section>
    <ol class="an-list">{"".join(entries)}</ol>
  </main>
"""
        + FOOTER
    )


# MARK: - Feed and sitemap


def rfc3339(day: str) -> str:
    return f"{day}T00:00:00Z"


def absolute(markup: str) -> str:
    """Markup whose site addresses work outside the site, as in a feed reader."""
    return re.sub(r'(href|src)="/', rf'\1="{SITE_URL}/', markup)


def feed_content(post: Announcement) -> str:
    # A JPEG, since some feed readers show no WebP.
    share = post.media["share"]
    image = (
        f'<img src="{post.assets}/share.jpg" width="{share["width"]}" height="{share["height"]}" '
        f'alt="{html.escape(post.artwork_alt)}">'
    )
    sections = "".join(
        f"<h2>{inline(section.title)}</h2><ul>{''.join(change_html(change) for change in section.changes)}</ul>"
        for section in post.sections
    )
    more = f'<p><a href="{post.path}">Video and screenshots</a></p>'
    return absolute(f"<p>{image}</p><p>{inline(post.summary)}</p>{sections}{more}")


def feed_xml(posts: list[Announcement]) -> str:
    updated = rfc3339(posts[0].date) if posts else rfc3339(datetime.date.today().isoformat())
    entries = "".join(
        f"""
  <entry>
    <title>{html.escape(post.title)}</title>
    <id>{post.url}</id>
    <link rel="alternate" type="text/html" href="{post.url}"/>
    <published>{rfc3339(post.date)}</published>
    <updated>{rfc3339(post.date)}</updated>
    <summary>{html.escape(post.line)}</summary>
    <content type="html">{html.escape(feed_content(post))}</content>
  </entry>"""
        for post in posts
    )
    return f"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="en">
  <title>{ANNOUNCEMENTS_FEED_TITLE}</title>
  <id>{SITE_URL}/announcements/</id>
  <link rel="self" type="application/atom+xml" href="{SITE_URL}{ANNOUNCEMENTS_FEED}"/>
  <link rel="alternate" type="text/html" href="{SITE_URL}/announcements/"/>
  <updated>{updated}</updated>
  <author><name>Crest</name><uri>{SITE_URL}/</uri></author>
  <icon>{SITE_URL}/assets/crest-icon-192.png</icon>
  <logo>{SITE_URL}/assets/crest-icon-512.png</logo>{entries}
</feed>
"""


def sitemap_xml(posts: list[Announcement]) -> str:
    urls = "".join(
        f"""
  <url>
    <loc>{post.url}</loc>
    <lastmod>{post.date}</lastmod>
    <changefreq>yearly</changefreq>
    <priority>0.6</priority>
  </url>"""
        for post in posts
    )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}
</urlset>
"""


# MARK: - Command line


def write(posts: list[Announcement], output: pathlib.Path) -> None:
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)
    (output / "index.html").write_text(list_html(posts))
    for post in posts:
        page = output / post.slug / "index.html"
        page.parent.mkdir(parents=True)
        page.write_text(post_html(post))
    feed = feed_xml(posts)
    ElementTree.fromstring(feed.encode("utf-8"))
    (output / "feed.xml").write_text(feed)
    (output / "sitemap.xml").write_text(sitemap_xml(posts))


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=pathlib.Path, default=REPOSITORY / "data" / "announcements")
    parser.add_argument("--assets", type=pathlib.Path, default=REPOSITORY / "site" / "assets" / "announcements")
    parser.add_argument("--output", type=pathlib.Path, default=REPOSITORY / "site" / "announcements")
    parser.add_argument(
        "--site", type=pathlib.Path, default=REPOSITORY / "site", help="the site holding the built release pages"
    )
    return parser.parse_args()


def main() -> int:
    arguments = parse_arguments()
    every_post = read_posts(arguments.data, arguments.assets)
    posts = [post for post in every_post if is_released(post, arguments.site)]
    for post in every_post:
        if post not in posts:
            print(f"{post.slug} waits for {post.release_notes}, which isn't built.")
    write(posts, arguments.output)
    print(f"Wrote {len(posts)} announcements to {arguments.output}: {', '.join(post.slug for post in posts)}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
