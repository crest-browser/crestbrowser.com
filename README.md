# crestbrowser.com

The website for [Crest](https://github.com/crest-browser/Crest), served at
[crestbrowser.com](https://crestbrowser.com).

| Folder | What it holds |
| --- | --- |
| `site/` | The pages, styles and assets, published as they are |
| `scripts/` | The generators for the release notes, announcements and credits pages |
| `data/credits.json` | The people, sponsors and supporters the credits page lists |
| `data/announcements/` | One folder per announcement: its words and captions |
| `marketing/` | The App Store listing text |
| `tests/` | Checks the deploy runs before it publishes |

## How it deploys

`.github/workflows/deploy.yml` runs on every push to `main`, and Crest starts
it after each release. It checks out Crest, then:

1. exports Crest's release history and renders `/releases/` from it,
2. renders `/announcements/` and its feed from `data/announcements/`,
3. builds `/credits/` from `data/credits.json`, GitHub's contributor list and Patreon,
4. builds the Help Center from Crest's `HelpCenter/` into `/guides/`,
5. publishes `site/` to GitHub Pages.

Release notes and Help Center articles are written in Crest, not here.

## Release notes

Each channel has a timeline, such as `/releases/mac/stable/`, with every release
in full, newest first, by month. Each release also has a page of its own, such as
`/releases/mac/stable/0.13.0/`, which holds that release alone and links to its
place in the timeline. Crest opens a release's own page, after an update and
from What's New, so a release with an announcement opens with the announcement's
video and a link to it there.

## Announcements

`/announcements/` lists each release's announcement, newest first, and
`/announcements/feed.xml` carries them as an Atom feed. A post is a folder in
`data/announcements/`, named for its address:

- `post.json` holds the title, the day (`YYYY-MM-DD`), the one line the list
  shows, the opening paragraph (the release's summary), a `tone` (`sky`,
  `butter`, `coral`, `sage`, `slate` or `ink`), the release notes page, and the
  alt text and captions of the artwork, the video, the cards and the screenshots.
- `changes.md` holds what changed: `## Section` headings over
  `- **Lead.** text` items, with details indented under an item.

A post stays off the site until its release notes page exists, so it can merge
before the release: the deploy that adds the release's page adds the post, and
the post's video to that page.

To add one, copy the last post's folder, change the words, then make its media
once on your own machine (it needs Pillow and ffmpeg) and commit what it writes
to `site/assets/announcements/<slug>/`:

```sh
python3 scripts/prepare-announcement-media.py crest-0.14 \
  --artwork release-artwork.png --film update.mp4 --poster poster.jpg \
  --cards renders/cards --screenshots gallery
```

It turns the pictures into WebP at the widths the pages use, the video into
silent H.264, and the artwork into the picture links show when they're shared.
Keep a post's media well under 25 MB.

## Credits

`/credits/` lists the developer, the community, the code contributors to Crest
without bots (commit authors GitHub lists, and everyone a `Co-authored-by`
trailer credits), any other roles in `data/credits.json`, in-kind
sponsors, and monthly supporters by tier, each marked with the service they give
through. When the repository secret `PATREON_ACCESS_TOKEN` holds the Patreon
campaign's creator access token, its active patrons are listed at the highest
tier their pledge reaches, by their first names and the initial of their last.

- A file entry whose `patreon` holds a patron's member ID gives them the name
  and link they asked for, without putting their Patreon name in the file, and
  drops out once that membership ends.
- Ko-fi offers no way to list members, so Ko-fi supporters are file entries
  marked `"source": "ko-fi"`.
- Anyone `supporters.hidden` names, by the name the page shows, their Patreon
  name or their member ID, never appears. `tests/test_credits_page.py` holds
  that, and the deploy runs it before it publishes.

The page saves each avatar and site icon beside it and serves sponsor images
from `site/assets/sponsors/`. The `credits.json` beside it lists the same credits.

## Preview

```sh
git clone https://github.com/crest-browser/Crest.git ../Crest
python3 ../Crest/.config/mise/tasks/release/history.py --repository ../Crest --output build/release-history.json
python3 scripts/build-release-pages.py --history build/release-history.json
python3 scripts/build-announcement-pages.py
python3 scripts/build-credits-page.py
python3 -m http.server --directory site 4818
```

## License

The site's code is available under the [Mozilla Public License 2.0](LICENSE).
The Crest name, icon and visual identity are not; see [NOTICE](NOTICE).
