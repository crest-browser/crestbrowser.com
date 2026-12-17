#!/usr/bin/env python3
"""Make an announcement's pictures and video small enough for the web.

Run this once, on your own machine, when you add an announcement. It reads
the post at `data/announcements/<slug>/post.json` and writes the files its
pages show into `site/assets/announcements/<slug>/`, which is committed:

- `artwork-<width>.webp`: the release artwork, the post's first picture.
- `share.jpg`: the artwork on a 1200 × 630 card, for links shared elsewhere.
- `film.mp4` and `poster.webp`: the update video as silent H.264, and its
  first picture.
- `cards/<name>-<width>.webp` and `screenshots/<name>-<width>.webp`: every
  card and screenshot the post names, at the widths a page asks for.
- `media.json`: each file's size, which the page builder reads at deploy time,
  so the deploy needs neither Pillow nor ffmpeg.

A card or screenshot named `01-library` comes from the file in `--cards` or
`--screenshots` whose name ends in `01-library.png`. Pictures are converted
to sRGB. Needs Pillow with WebP support, and ffmpeg with libx264.

    python3 scripts/prepare-announcement-media.py crest-0.13 \\
      --artwork artwork.png --film update.mp4 --poster-at 3 \\
      --cards renders/cards --screenshots gallery
"""

from __future__ import annotations

import argparse
import io
import json
import pathlib
import shutil
import subprocess
import sys
from typing import Optional

try:
    from PIL import Image, ImageCms
except ImportError:  # pragma: no cover - a maintainer's machine only
    raise SystemExit("This script needs Pillow: python3 -m pip install Pillow")


REPOSITORY = pathlib.Path(__file__).resolve().parents[1]
# A picture gets each of these widths that's well under its own, then its own
# width up to the largest. Cards are large type, so 1600 is plenty for them.
WIDTHS = (800, 1600, 2400)
LARGEST = {"artwork": 2400, "cards": 1600, "screenshots": 2400}
WEBP_QUALITY = 80
# Link previews: the artwork, whole, on the site's cream, with room around it.
SHARE_SIZE = (1200, 630)
SHARE_MARGIN = 28
CREAM = (0xFB, 0xF5, 0xE6)
# Constant quality for the video: lower is sharper and larger.
FILM_QUALITY = 27
SRGB = ImageCms.createProfile("sRGB")


# MARK: - Pictures


def open_srgb(path: pathlib.Path) -> Image.Image:
    """The picture at `path` in sRGB, keeping its transparency."""
    image = Image.open(path)
    image.load()
    profile = image.info.get("icc_profile")
    transparent = image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info)
    image = image.convert("RGBA" if transparent else "RGB")
    if profile:
        source = ImageCms.ImageCmsProfile(io.BytesIO(profile))
        image = ImageCms.profileToProfile(image, source, SRGB, outputMode=image.mode)
    image.info.pop("icc_profile", None)
    return image


def widths_for(width: int, largest: int) -> list[int]:
    largest = min(width, largest)
    return [step for step in WIDTHS if step <= width * 0.75 and step < largest] + [largest]


def resized(image: Image.Image, width: int) -> Image.Image:
    if width == image.width:
        return image
    height = round(image.height * width / image.width)
    return image.resize((width, height), Image.Resampling.LANCZOS)


def write_webp(image: Image.Image, path: pathlib.Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, "WEBP", quality=WEBP_QUALITY, method=6)


def write_widths(image: Image.Image, folder: pathlib.Path, stem: str, largest: int) -> dict:
    """`image` as WebP at each of its widths up to `largest`, and what the page needs to know."""
    widths = widths_for(image.width, largest)
    for width in widths:
        write_webp(resized(image, width), folder / f"{stem}-{width}.webp")
    largest = resized(image, widths[-1])
    return {"width": largest.width, "height": largest.height, "widths": widths}


def share_card(artwork: Image.Image, path: pathlib.Path) -> dict:
    """The artwork, whole and never cropped, fitted inside a card the size
    link previews use, on the site's cream. A plain JPEG, which every
    previewer shows."""
    width, height = SHARE_SIZE
    room = (width - 2 * SHARE_MARGIN, height - 2 * SHARE_MARGIN)
    scale = min(room[0] / artwork.width, room[1] / artwork.height)
    fitted = artwork.convert("RGB").resize(
        (round(artwork.width * scale), round(artwork.height * scale)), Image.Resampling.LANCZOS
    )
    card = Image.new("RGB", SHARE_SIZE, CREAM)
    card.paste(fitted, ((width - fitted.width) // 2, (height - fitted.height) // 2))
    card.save(path, "JPEG", quality=88, optimize=True)
    return {"width": width, "height": height}


def source_named(folder: pathlib.Path, name: str) -> pathlib.Path:
    matches = sorted(path for path in folder.glob("*.png") if path.stem == name or path.stem.endswith(f"-{name}"))
    if len(matches) != 1:
        raise SystemExit(f"{folder} needs exactly one PNG named …{name}.png; found {len(matches)}.")
    return matches[0]


# MARK: - Video


def run(arguments: list[str]) -> str:
    return subprocess.run(arguments, check=True, capture_output=True, text=True).stdout


def write_film(source: pathlib.Path, path: pathlib.Path) -> dict:
    """The video as H.264 with no sound track, starting to play before it's all loaded."""
    run([
        "ffmpeg", "-v", "error", "-y", "-i", str(source),
        "-map", "0:v:0", "-an", "-sn", "-dn", "-map_metadata", "-1",
        "-c:v", "libx264", "-preset", "veryslow", "-crf", str(FILM_QUALITY),
        "-pix_fmt", "yuv420p", "-profile:v", "high", "-movflags", "+faststart",
        str(path),
    ])
    probe = json.loads(run([
        "ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height",
        "-show_entries", "format=duration", "-of", "json", str(path),
    ]))
    streams = probe["streams"]
    if [stream["codec_type"] for stream in streams] != ["video"]:
        raise SystemExit(f"{path} should hold one video track and nothing else.")
    return {
        "width": streams[0]["width"],
        "height": streams[0]["height"],
        "seconds": round(float(probe["format"]["duration"]), 1),
    }


def poster_from(film: pathlib.Path, at: float, scratch: pathlib.Path) -> pathlib.Path:
    frame = scratch / "poster.png"
    run(["ffmpeg", "-v", "error", "-y", "-ss", str(at), "-i", str(film), "-frames:v", "1", str(frame)])
    return frame


# MARK: - Command line


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("slug", help="the announcement's folder in data/announcements, such as crest-0.13")
    parser.add_argument("--artwork", type=pathlib.Path, required=True, help="the release artwork, a PNG")
    parser.add_argument("--film", type=pathlib.Path, help="the update video")
    poster = parser.add_mutually_exclusive_group()
    poster.add_argument("--poster", type=pathlib.Path, help="the video's first picture, as an image")
    poster.add_argument("--poster-at", type=float, help="the second of the video to show before it plays")
    parser.add_argument("--cards", type=pathlib.Path, help="the folder of key screenshot cards")
    parser.add_argument("--screenshots", type=pathlib.Path, help="the folder of screenshots")
    return parser.parse_args()


def main() -> int:
    arguments = parse_arguments()
    post_path = REPOSITORY / "data" / "announcements" / arguments.slug / "post.json"
    post = json.loads(post_path.read_text(encoding="utf-8"))
    output = REPOSITORY / "site" / "assets" / "announcements" / arguments.slug
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)
    scratch = output / ".scratch"
    scratch.mkdir()
    media: dict = {}
    try:
        artwork = open_srgb(arguments.artwork)
        media["artwork"] = write_widths(artwork, output, "artwork", LARGEST["artwork"])
        media["share"] = share_card(artwork, output / "share.jpg")

        if post.get("film"):
            if arguments.film is None or (arguments.poster is None and arguments.poster_at is None):
                raise SystemExit(f"{post_path} has a film: pass --film and --poster or --poster-at.")
            media["film"] = write_film(arguments.film, output / "film.mp4")
            poster_source = arguments.poster or poster_from(arguments.film, arguments.poster_at, scratch)
            poster = open_srgb(poster_source).convert("RGB")
            poster = resized(poster, media["film"]["width"])
            write_webp(poster, output / "poster.webp")
            media["poster"] = {"width": poster.width, "height": poster.height}

        for kind, folder in (("cards", arguments.cards), ("screenshots", arguments.screenshots)):
            figures = post.get(kind) or []
            if figures and folder is None:
                raise SystemExit(f"{post_path} has {kind}: pass --{kind}.")
            media[kind] = {
                figure["name"]: write_widths(
                    open_srgb(source_named(folder, figure["name"])), output / kind, figure["name"], LARGEST[kind]
                )
                for figure in figures
            }
    finally:
        shutil.rmtree(scratch, ignore_errors=True)

    (output / "media.json").write_text(json.dumps(media, indent=2) + "\n")
    total = sum(path.stat().st_size for path in output.rglob("*") if path.is_file())
    print(f"Wrote {arguments.slug}'s media to {output.relative_to(REPOSITORY)}: {total / 1_000_000:.1f} MB.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
