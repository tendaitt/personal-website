#!/usr/bin/env python3
"""Add photos to the Photos page and build photos/index.html.

Add a photo (resizes it for the web and strips its metadata, including any
GPS location, then adds it to the end of photos.json):
    python3 tools/build_photos.py add path/to/photo.jpg --place "Amsterdam" --year 2024 --alt "What the photo shows"
    (--year is optional; without it the caption shows just the place.)

Build the page from photos.json:
    python3 tools/build_photos.py build

Layout: a magazine-style spread. Photos are laid out in rows, in the order
of photos.json: a lead photo on its own, then rows of 2 and 3. Every photo in
a row is the same height and keeps its own shape, so nothing is cropped.
Set "row": "new" on a photo to start a new row with it.
"""
import argparse
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "photos.json"
ASSETS = ROOT / "assets" / "photos"
OUTPUT = ROOT / "photos" / "index.html"
SIZES = {"large": 2000, "small": 900}  # long edge, in pixels
ROW_PATTERN = [1, 2, 3, 2, 3]  # photos per row, repeating after the first


def load():
    return json.loads(SOURCE.read_text(encoding="utf-8")) if SOURCE.exists() else []


def save(entries):
    lines = ["  " + json.dumps(e, ensure_ascii=False) for e in entries]
    SOURCE.write_text("[\n" + ",\n".join(lines) + "\n]\n", encoding="utf-8")


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "photo"


def add(args):
    from PIL import Image, ImageOps

    entries = load()
    base = slugify(f"{args.place}-{args.year or ''}")
    taken = {e["id"] for e in entries}
    pid, n = base, 2
    while pid in taken:
        pid, n = f"{base}-{n}", n + 1
    ASSETS.mkdir(parents=True, exist_ok=True)
    with Image.open(args.file) as img:
        img = ImageOps.exif_transpose(img).convert("RGB")
        width, height = img.size
        for name, edge in SIZES.items():
            copy = img.copy()
            copy.thumbnail((edge, edge), Image.LANCZOS)
            # Saving without exif= drops all metadata, GPS included.
            copy.save(ASSETS / f"{pid}-{name}.jpg", "JPEG", quality=82, optimize=True, progressive=True)
    entries.append(
        {"id": pid, "place": args.place, "year": args.year, "alt": args.alt, "w": width, "h": height}
    )
    save(entries)
    print(f"Added {pid} ({width}×{height}). Now run: python3 tools/build_photos.py build")


def rows(entries):
    out, i, p = [], 0, 0
    while i < len(entries):
        size = ROW_PATTERN[0] if not out else ROW_PATTERN[1 + (p % (len(ROW_PATTERN) - 1))]
        if out:
            p += 1
        # A lone portrait photo would fill the screen; give it a partner.
        if size == 1 and entries[i]["w"] < entries[i]["h"]:
            size = 2
        row = [entries[i]]
        i += 1
        while i < len(entries) and len(row) < size and entries[i].get("row") != "new":
            row.append(entries[i])
            i += 1
        out.append(row)
    # A last row with a single photo would be huge; fold it into the row before.
    if len(out) > 1 and len(out[-1]) == 1:
        out[-2].extend(out.pop())
    return out


def width_of(path):
    from PIL import Image

    with Image.open(path) as img:
        return img.size[0]


def figure(e, index):
    ratio = e["w"] / e["h"]
    caption = html.escape(e["place"]) + (f', {e["year"]}' if e.get("year") else "")
    small, large = f'/assets/photos/{e["id"]}-small.jpg', f'/assets/photos/{e["id"]}-large.jpg'
    sw, lw = (width_of(ASSETS / f'{e["id"]}-{n}.jpg') for n in ("small", "large"))
    return f"""          <figure style="--r: {ratio:.4f}">
            <a href="{large}" data-index="{index}"><img src="{small}" srcset="{small} {sw}w, {large} {lw}w" sizes="(max-width: 640px) 100vw, 60vw" width="{e["w"]}" height="{e["h"]}" alt="{html.escape(e["alt"])}" loading="{"eager" if index == 0 else "lazy"}"></a>
            <figcaption>{caption}</figcaption>
          </figure>"""


def build(_args):
    entries = load()
    if not entries:
        sys.exit("photos.json has no photos yet. Add one with: python3 tools/build_photos.py add …")
    blocks, index = [], 0
    for row in rows(entries):
        figs = []
        for e in row:
            figs.append(figure(e, index))
            index += 1
        blocks.append('        <div class="spread-row">\n' + "\n".join(figs) + "\n        </div>")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(TEMPLATE.replace("{rows}", "\n".join(blocks)), encoding="utf-8")
    print(f"Wrote {OUTPUT.relative_to(ROOT)} with {len(entries)} photos.")


TEMPLATE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>Photos · Tendai Mudyiwa</title>
  <meta name="description" content="Street photography by Tendai Mudyiwa.">
  <link rel="canonical" href="https://www.tendaimudyiwa.com/photos/">
  <link rel="icon" href="/favicon.svg" type="image/svg+xml">
  <meta property="og:type" content="website">
  <meta property="og:title" content="Photos · Tendai Mudyiwa">
  <meta property="og:url" content="https://www.tendaimudyiwa.com/photos/">
  <meta property="og:image" content="https://www.tendaimudyiwa.com/assets/share-wide.jpg">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="A black vinyl record with a glowing pink label on a pale wall">
  <meta name="twitter:card" content="summary_large_image">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:ital,wght@0,400;0,700;1,400&display=swap">
  <link rel="stylesheet" href="/style.css">
</head>
<body>
  <div class="page wide">
    <header>
      <a class="name" href="/">Tendai Mudyiwa</a>
      <nav aria-label="Pages">
        <a href="/">About</a>
        <a href="/playlists/">Curated playlists</a>
        <a href="/projects/">Things I'm building</a>
        <a href="/notes/">Notes</a>
        <a href="/photos/" aria-current="page">Photos</a>
        <a href="/hello/">Say hello</a>
      </nav>
    </header>

    <main>
      <h1>Photos</h1>
      <p>Street and travel photography from more than a decade with a camera.</p>

      <div class="spread">
{rows}
      </div>
    </main>
  </div>

  <dialog class="lightbox" aria-label="Photo viewer">
    <figure>
      <img alt="">
      <figcaption></figcaption>
    </figure>
    <button type="button" class="lb-close" aria-label="Close">×</button>
    <button type="button" class="lb-prev" aria-label="Previous photo">‹</button>
    <button type="button" class="lb-next" aria-label="Next photo">›</button>
  </dialog>

  <script>
    (function () {
      var links = [].slice.call(document.querySelectorAll('.spread a'));
      var box = document.querySelector('.lightbox');
      if (!box.showModal) return;
      var img = box.querySelector('img');
      var cap = box.querySelector('figcaption');
      var at = 0, startX = null;
      function show(i) {
        at = (i + links.length) % links.length;
        var a = links[at], thumb = a.querySelector('img');
        img.src = a.getAttribute('href');
        img.alt = thumb.alt;
        cap.textContent = a.parentNode.querySelector('figcaption').textContent;
      }
      links.forEach(function (a, i) {
        a.addEventListener('click', function (e) {
          if (e.metaKey || e.ctrlKey || e.shiftKey) return;
          e.preventDefault();
          show(i);
          box.showModal();
        });
      });
      box.querySelector('.lb-close').addEventListener('click', function () { box.close(); });
      box.querySelector('.lb-prev').addEventListener('click', function () { show(at - 1); });
      box.querySelector('.lb-next').addEventListener('click', function () { show(at + 1); });
      box.addEventListener('click', function (e) { if (e.target === box) box.close(); });
      box.addEventListener('keydown', function (e) {
        if (e.key === 'ArrowLeft') show(at - 1);
        if (e.key === 'ArrowRight') show(at + 1);
      });
      box.addEventListener('touchstart', function (e) { startX = e.touches[0].clientX; }, { passive: true });
      box.addEventListener('touchend', function (e) {
        if (startX === null) return;
        var dx = e.changedTouches[0].clientX - startX;
        if (Math.abs(dx) > 50) show(at + (dx < 0 ? 1 : -1));
        startX = null;
      });
      box.addEventListener('close', function () { links[at].focus(); });
    })();
  </script>
  <script data-goatcounter="https://tendaimudyiwa.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    a = sub.add_parser("add", help="add a photo")
    a.add_argument("file")
    a.add_argument("--place", required=True)
    a.add_argument("--year", type=int, help="leave out if you're not sure")
    a.add_argument("--alt", required=True, help="a short description of the photo, for screen readers")
    a.set_defaults(run=add)
    b = sub.add_parser("build", help="build photos/index.html")
    b.set_defaults(run=build)
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
