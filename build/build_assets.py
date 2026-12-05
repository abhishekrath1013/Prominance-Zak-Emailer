"""Builds every image used by emailer/index.html.

Usage:  python build/build_assets.py <logos_dir> <reference_slices_dir>

<logos_dir>             folder with the PNGs from the logo zip
<reference_slices_dir>  folder with 8_01.jpg, 8_03.gif, 8_04.jpg from the reference emailer
"""
import base64, io, os, random, shutil, subprocess, sys
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "emailer" / "images"
VIDEO = ROOT / "05 Days to go_051226.mp4"
LOGOS = Path(sys.argv[1])
REF = Path(sys.argv[2])
FF = imageio_ffmpeg.get_ffmpeg_exe()
OUT.mkdir(parents=True, exist_ok=True)

FONT = ('<link href="https://fonts.googleapis.com/css2?family=Outfit:wght@200;300;400;500;600;700;800'
        '&display=block" rel="stylesheet">')
INK, BLUE, GREEN = "#14181b", "#07699f", "#3f9e47"


def logo(name):
    im = Image.open(LOGOS / name).convert("RGBA")
    return im.crop(im.getchannel("A").point(lambda a: 255 if a > 12 else 0).getbbox())


def uri(im, fmt="PNG", **kw):
    b = io.BytesIO()
    im.save(b, fmt, **kw)
    return f"data:image/{fmt.lower()};base64," + base64.b64encode(b.getvalue()).decode()


# ---------------------------------------------------------------- paper texture
def paper_tile():
    """Seamless tile carrying the grain of the reference paper."""
    src = np.asarray(Image.open(REF / "8_04.jpg").convert("L").crop((20, 232, 220, 420)), np.float32)
    low = np.asarray(Image.fromarray(src.astype(np.uint8)).filter(ImageFilter.GaussianBlur(6)), np.float32)
    strength = float((src - low).std()) * 0.75
    rng = np.random.default_rng(7)
    fy, fx = np.meshgrid(np.fft.fftfreq(400), np.fft.fftfreq(400), indexing="ij")
    r = np.hypot(fx, fy)
    band = np.exp(-((r - .17) / .13) ** 2)  # filtering in frequency space keeps the tile seamless
    grain = np.fft.ifft2(np.fft.fft2(rng.standard_normal((400, 400))) * band).real
    grain *= strength / grain.std()
    tile = np.clip(234 + grain, 0, 255).astype(np.uint8)
    im = Image.fromarray(tile).convert("RGB")
    im.save(OUT / "paper.jpg", quality=82)
    return im


# ---------------------------------------------------------------- torn window
def jagged(x, y, w, h, step, lo, hi, rnd):
    """Points around a rectangle, each pushed outward by a random amount."""
    pts = []
    edges = [((x, y), (x + w, y), (0, -1)), ((x + w, y), (x + w, y + h), (1, 0)),
             ((x + w, y + h), (x, y + h), (0, 1)), ((x, y + h), (x, y), (-1, 0))]
    for (a, b, n) in edges:
        length = abs(b[0] - a[0]) + abs(b[1] - a[1])
        count = max(3, int(length / step))
        for i in range(count):
            t = (i + (rnd.uniform(-.3, .3) if i else 0)) / count
            off = rnd.uniform(lo, hi)
            pts.append((a[0] + (b[0] - a[0]) * t + n[0] * off, a[1] + (b[1] - a[1]) * t + n[1] * off))
    return pts


def poly(pts):
    return "M" + " L".join(f"{px:.1f},{py:.1f}" for px, py in pts) + "Z"


def torn_svg(w, h, pad, inner, seed, flap=1.0, uid="a", shade_w=13, shade_o=.38):
    rnd = random.Random(seed)
    iw, ih = w - 2 * pad, h - 2 * pad
    hole = jagged(pad, pad, iw, ih, 34, -5, 5, rnd)
    rim = jagged(pad, pad, iw, ih, 26, 3, 10, rnd)
    outer = []
    base = jagged(pad, pad, iw, ih, 44, 7, 11, rnd)
    flaps = ""
    for i, p in enumerate(base):
        q = base[(i + 1) % len(base)]
        mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
        dx, dy = mx - w / 2, my - h / 2
        if abs(dx) / iw > abs(dy) / ih:
            nx, ny = (1 if dx > 0 else -1), 0
        else:
            nx, ny = 0, (1 if dy > 0 else -1)
        reach = rnd.uniform(2, pad - 12) * flap
        slide = rnd.uniform(-16, 16)
        tip = (mx + nx * reach + (slide if ny else 0), my + ny * reach + (slide if nx else 0))
        outer += [p, tip]
        shade = rnd.choice(["#0b6a33", "#128a43", "#1b9d4e", "#0e7a3a"])
        flaps += f'<path d="{poly([p, tip, (mx, my)])}" fill="{shade}"/>'
        flaps += f'<path d="{poly([(mx, my), tip, q])}" fill="url(#g{uid})"/>'
    return f'''<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" style="display:block;overflow:visible">
<defs>
 <linearGradient id="g{uid}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2bb35f"/><stop offset="1" stop-color="#0f7638"/></linearGradient>
 <filter id="r{uid}" x="-15%" y="-15%" width="130%" height="130%">
  <feTurbulence type="fractalNoise" baseFrequency="0.06" numOctaves="4" seed="{seed}"/>
  <feDisplacementMap in="SourceGraphic" scale="9" xChannelSelector="R" yChannelSelector="G"/></filter>
 <filter id="s{uid}" x="-20%" y="-20%" width="140%" height="140%"><feDropShadow dx="0" dy="7" stdDeviation="7" flood-color="#000" flood-opacity=".30"/></filter>
 <filter id="b{uid}" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="6"/></filter>
 <mask id="m{uid}" maskUnits="userSpaceOnUse" x="0" y="0" width="{w}" height="{h}"><path d="{poly(hole)}" fill="#fff" filter="url(#r{uid})"/></mask>
</defs>
<g filter="url(#s{uid})"><g filter="url(#r{uid})"><path d="{poly(outer)}" fill="#128a43"/>{flaps}</g></g>
<g filter="url(#s{uid})"><path d="{poly(rim)}" fill="#fbfbf8" filter="url(#r{uid})"/></g>
<g mask="url(#m{uid})">{inner}<path d="{poly(hole)}" fill="none" stroke="#000" stroke-opacity="{shade_o}" stroke-width="{shade_w}" filter="url(#b{uid})"/></g>
</svg>'''


def shoot(browser, html, w, h, path, transparent=False, scale=2):
    pg = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=scale)
    pg.set_content(f"<!doctype html><html><head>{FONT}<style>*{{margin:0;padding:0;box-sizing:border-box}}"
                   f"body{{width:{w}px;height:{h}px;overflow:hidden;font-family:Outfit,Arial,sans-serif}}</style>"
                   f"</head><body>{html}</body></html>", wait_until="networkidle")
    pg.evaluate("document.fonts.ready")
    if not pg.evaluate("document.fonts.check('700 20px Outfit')"):
        raise SystemExit("Outfit font did not load")
    pg.wait_for_timeout(500)
    png = pg.screenshot(omit_background=transparent)
    pg.close()
    im = Image.open(io.BytesIO(png))
    if str(path).endswith(".jpg"):
        im.convert("RGB").save(path, quality=88, optimize=True, progressive=True)
    else:
        im.save(path, optimize=True)


def frame(t):
    raw = subprocess.run([FF, "-v", "error", "-ss", str(t), "-i", str(VIDEO), "-frames:v", "1",
                          "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, check=True).stdout
    return Image.open(io.BytesIO(raw)).convert("RGB")


# ---------------------------------------------------------------- hero
def hero(browser, tile):
    W, H = 600, 778
    photo = frame(23.2).crop((0, 548, 1080, 1318))
    photo = ImageEnhance.Brightness(photo).enhance(1.06)
    photo = ImageEnhance.Contrast(photo).enhance(1.05)
    photo = photo.filter(ImageFilter.UnsharpMask(radius=1.4, percent=70, threshold=2))
    inner = (f'<image href="{uri(photo, "JPEG", quality=94)}" x="26" y="26" width="524" height="374" '
             'preserveAspectRatio="xMidYMid slice"/>')
    zdw = logo("Doors-Logo-B-PNG.png")
    html = f'''
<div style="position:relative;width:{W}px;height:{H}px;background:url({uri(tile)});background-size:200px 200px">
 <div style="position:absolute;inset:0;background:radial-gradient(ellipse 70% 40% at 50% 28%,rgba(255,255,255,.75),rgba(255,255,255,0) 100%)"></div>
 <img src="{uri(zdw)}" style="position:absolute;left:30px;top:30px;width:224px">
 <div style="position:absolute;left:288px;top:36px;width:1px;height:72px;background:#b9bcbe"></div>
 <div style="position:absolute;left:310px;top:37px;color:{INK};font-size:16px;line-height:23.5px;letter-spacing:.1px">
  <div style="font-weight:300">22<sup style="font-size:9px;line-height:0">nd</sup> International Trade Fair on</div>
  <div style="font-weight:600">Doors, Windows, Facades,<br>Technologies, Components &amp; Products</div>
 </div>
 <svg width="600" height="46" viewBox="0 0 600 46" style="position:absolute;left:0;top:140px">
  <defs><linearGradient id="roof" gradientUnits="userSpaceOnUse" x1="150" y1="0" x2="450" y2="0">
   <stop offset="0" stop-color="{BLUE}"/><stop offset="1" stop-color="{GREEN}"/></linearGradient></defs>
  <path d="M168 42 L300 6 L346 18.5 L346 9 L364 9 L364 23.5 L432 42" fill="none" stroke="url(#roof)" stroke-width="3" stroke-linejoin="miter"/>
 </svg>
 <div style="position:absolute;left:0;top:190px;width:600px;text-align:center;color:{INK}">
  <div style="font-size:50px;line-height:54px;font-weight:200;letter-spacing:-.5px">One roof,</div>
  <div style="font-size:55px;line-height:62px;font-weight:700;letter-spacing:-1.4px;color:{BLUE}">three trade fairs.</div>
 </div>
 <div style="position:absolute;left:12px;top:312px">{torn_svg(576, 426, 26, inner, 11, uid="h")}</div>
 <div style="position:absolute;left:50%;transform:translateX(-50%);top:662px;display:flex;align-items:center;
      background:#101213;border:3px solid #1a9a4a;border-radius:14px;padding:11px 24px 12px;color:#fff;white-space:nowrap;
      box-shadow:0 10px 22px rgba(0,0,0,.28)">
  <div style="text-align:center">
   <div style="font-size:31px;line-height:30px;font-weight:700;letter-spacing:.2px">10&ndash;12</div>
   <div style="font-size:14px;line-height:18px;font-weight:500;letter-spacing:2.6px">DEC 2026</div>
  </div>
  <div style="width:2px;height:48px;background:#1a9a4a;margin:0 20px"></div>
  <div>
   <div style="font-size:14px;line-height:19px;font-weight:500;letter-spacing:1.3px">YASHOBHOOMI (IICC), DWARKA</div>
   <div style="font-size:27px;line-height:30px;font-weight:700;letter-spacing:3.4px">NEW DELHI</div>
  </div>
 </div>
</div>'''
    shoot(browser, html, W, H, OUT / "hero.jpg")


# ---------------------------------------------------------------- partner window
def partner(browser):
    hop = logo("Copy of HOP LOGO NEW.png")
    lw = 140
    lh = lw * hop.height / hop.width
    inner = (f'<rect width="212" height="152" fill="#fdfdfc"/>'
             f'<image href="{uri(hop)}" x="{(212 - lw) / 2}" y="{(152 - lh) / 2 - 1}" width="{lw}" height="{lh}"/>')
    art = torn_svg(212, 152, 24, inner, 29, flap=1.0, uid="p", shade_w=7, shade_o=.24)
    shoot(browser, f'<div style="position:absolute;left:8px;top:4px">{art}</div>', 228, 176, OUT / "partner-hop.png",
          transparent=True, scale=3)


# ---------------------------------------------------------------- brand panels
def panel(rows, name, width=1072, row_h=176, gap=20):
    h = len(rows) * row_h + (len(rows) - 1) * gap
    canvas = Image.new("RGBA", (width, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(canvas)
    y = 0
    for row in rows:
        cw = (width - gap * (len(row) - 1)) / len(row)
        for i, (file, maxw, maxh) in enumerate(row):
            x0 = round(i * (cw + gap))
            x1 = round(x0 + cw)
            d.rectangle([x0, y, x1 - 1, y + row_h - 1], fill=(255, 255, 255, 255), outline=(216, 219, 221, 255), width=2)
            art = logo(file)
            k = min(maxw / art.width, maxh / art.height)
            art = art.resize((round(art.width * k), round(art.height * k)), Image.LANCZOS)
            canvas.alpha_composite(art, (x0 + (x1 - x0 - art.width) // 2, y + (row_h - art.height) // 2))
        y += row_h + gap
    canvas.save(OUT / name, optimize=True)


def panels():
    panel([[("Copy of Prominance upvc-logo.png", 420, 90), ("Copy of Prominance ALUMINIUM-logo1.png", 420, 90)],
           [("Copy of WPE.png", 272, 108), ("Copy of SoffitSystems Teal Script Logo.png", 280, 112),
            ("Copy of Uniceil.png", 262, 100)]], "brands-prominance.png")
    panel([[("Copy of Logo.png", 440, 118), ("Copy of homwork SOFAS.png", 300, 92)]], "brands-homworks.png")


# ---------------------------------------------------------------- divider
def divider():
    w = 1072
    a = (np.sin(np.linspace(0, np.pi, w)) ** .8 * 255).astype(np.uint8)
    rgba = np.zeros((4, w, 4), np.uint8)
    rgba[..., :3] = (26, 154, 74)
    rgba[..., 3] = a
    Image.fromarray(rgba, "RGBA").save(OUT / "divider.png")


# ---------------------------------------------------------------- 3 steps + concurrent events + contact bar
def closing(browser):
    shutil.copyfile(REF / "8_03.gif", OUT / "easy-steps.gif")  # original animation, untouched
    src = np.asarray(Image.open(REF / "8_04.jpg").convert("RGB"), np.float32)
    out = src.copy()
    # Lift the 2025 date lettering off the paper, then rebuild the paper underneath.
    for x0, y0, x1, y1 in [(236, 306, 590, 396), (606, 306, 902, 396)]:
        reg = src[y0:y1, x0:x1]
        paper = np.median(reg[reg.mean(2) > 190], axis=0)
        donor = src[y0:y1, 20:220]  # same rows, left margin: bare paper
        donor = donor - np.asarray(Image.fromarray(donor.astype(np.uint8)).filter(ImageFilter.GaussianBlur(4)), np.float32)
        donor = np.concatenate([donor, donor[:, ::-1]] * 2, 1)[:, : x1 - x0]
        fill = paper + donor
        feather = np.ones((y1 - y0, x1 - x0), np.float32)
        for i in range(8):
            v = (i + 1) / 9
            feather[i, :] = np.minimum(feather[i, :], v)
            feather[-1 - i, :] = np.minimum(feather[-1 - i, :], v)
            feather[:, i] = np.minimum(feather[:, i], v)
            feather[:, -1 - i] = np.minimum(feather[:, -1 - i], v)
        keep_dark = reg.mean(2) < 200
        feather[keep_dark] = 1
        out[y0:y1, x0:x1] = reg * (1 - feather[..., None]) + fill * feather[..., None]
    clean = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))

    W, H = clean.size
    html = f'''<div style="position:relative;width:{W}px;height:{H}px">
<img src="{uri(clean)}" style="position:absolute;left:0;top:0">
<div id="d1" style="position:absolute;right:{W - 576}px;top:305px;font:700 27px/32px Outfit;color:#0b0b0b;white-space:nowrap" data-ref="04 - 06 DECEMBER 2025" data-w="327">10 - 11 DECEMBER 2026</div>
<div id="t1" style="position:absolute;right:{W - 574}px;top:344px;font:400 24.5px/30px Outfit;color:#0b0b0b;white-space:nowrap" data-ref="THU - SAT: 10 AM - 6:30 PM" data-w="321">THU - FRI: 10 AM - 6:30 PM</div>
<div id="d2" style="position:absolute;left:620px;top:305px;font:700 27px/32px Outfit;color:#0b0b0b;white-space:nowrap" data-ref="04 - 06 DECEMBER 2025" data-w="327">12 DECEMBER 2026</div>
<div id="t2" style="position:absolute;left:621px;top:344px;font:400 24.5px/30px Outfit;color:#0b0b0b;white-space:nowrap" data-ref="THU - SAT: 10 AM - 6:30 PM" data-w="321">SATURDAY: 10 AM - 6 PM</div>
</div>'''
    pg = browser.new_page(viewport={"width": W, "height": H})
    pg.set_content(f"<!doctype html><head>{FONT}<style>*{{margin:0;padding:0}}</style></head><body>{html}</body>",
                   wait_until="networkidle")
    pg.evaluate("document.fonts.ready")
    pg.wait_for_timeout(500)
    # Match the original lettering: calibrate tracking on the 2025 string, apply to the new one.
    pg.evaluate("""() => document.querySelectorAll('[data-ref]').forEach(e => {
        const s = document.createElement('span'); s.style.cssText = 'font:' + e.style.font + ';white-space:nowrap;position:absolute';
        s.textContent = e.dataset.ref; document.body.appendChild(s);
        e.style.letterSpacing = ((+e.dataset.w - s.getBoundingClientRect().width) / e.dataset.ref.length) + 'px';
        if (e.style.right) e.style.marginRight = '-' + e.style.letterSpacing;
        s.remove(); })""")
    full = Image.open(io.BytesIO(pg.screenshot())).convert("RGB")
    pg.close()

    # Slice so that every contact in the black bar is its own link.
    padded = Image.new("RGB", (W, 554), "black")
    padded.paste(full, (0, 0))
    padded.paste(full.crop((0, H - 1, W, H)), (0, H))

    def cut(box, name):
        padded.crop(box).save(OUT / name, quality=92, optimize=True)

    cut((0, 0, 1200, 434), "concurrent-dates.jpg")
    for name, x0, x1 in [("pad1", 0, 188), ("phone", 188, 392), ("mail", 392, 668), ("web", 668, 1040), ("pad2", 1040, 1200)]:
        cut((x0, 434, x1, 496), f"bar-{name}.jpg")
    for name, x0, x1 in [("follow", 0, 248), ("fb", 248, 496), ("ig", 496, 634), ("li", 634, 972), ("tag", 972, 1200)]:
        cut((x0, 496, x1, 554), f"bar-{name}.jpg")


# ---------------------------------------------------------------- video
def video_palette(cut, shape):
    """GIF palette with colours set aside for greens, which a plain palette washes out."""
    raw = subprocess.run(cut + ["-vf", shape, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    px = np.frombuffer(raw, np.uint8).reshape(-1, 3)
    i = px.astype(np.int16)
    green = px[(i[:, 1] - i[:, 0] > 14) & (i[:, 1] - i[:, 2] > 2)]

    def colours(pixels, n):
        sample = pixels[:: max(1, len(pixels) // 600000)]
        q = Image.fromarray(sample[: len(sample) // 600 * 600].reshape(-1, 600, 3)).quantize(
            n, method=Image.Quantize.MEDIANCUT, kmeans=3)
        return np.array(q.getpalette()[: n * 3], np.uint8).reshape(-1, 3)

    pal = np.concatenate([colours(px, 136), colours(green, 32)])
    table = np.zeros((256, 4), np.uint8)
    table[:, 3] = 255
    table[:, :3] = pal[-1]
    table[: len(pal), :3] = pal
    table[255] = (0, 255, 0, 0)  # transparent slot for frame differencing
    path = ROOT / "build" / "_palette.png"
    Image.fromarray(table.reshape(16, 16, 4), "RGBA").save(path)
    return path


def video():
    start, length, speed = 4, 20, 1.5
    shape = (f"setpts=(PTS-STARTPTS)/{speed},fps=7,crop=1080:1350:0:285,scale=360:450:flags=lanczos,"
             "hqdn3d=8:6:14:14")
    cut = [FF, "-v", "error", "-y", "-ss", str(start), "-t", str(length), "-i", str(VIDEO)]
    palette = video_palette(cut, shape)
    subprocess.run(cut + ["-i", str(palette), "-filter_complex",
                          f"[0:v]{shape}[v];[v][1:v]paletteuse=dither=none:diff_mode=rectangle",
                          "-loop", "0", str(OUT / "showcase.gif")], check=True)
    palette.unlink()
    # Full-quality 9:16 cut with sound, for hosting / social. Not referenced by the email.
    subprocess.run(cut + ["-filter_complex", f"[0:v]setpts=(PTS-STARTPTS)/{speed},fps=30[v];[0:a]atempo={speed}[a]",
                          "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "21", "-pix_fmt", "yuv420p",
                          "-c:a", "aac", "-movflags", "+faststart", str(ROOT / "showcase-4s-24s-1.5x.mp4")], check=True)


if __name__ == "__main__":
    tile = paper_tile()
    with sync_playwright() as p:
        b = p.chromium.launch()
        hero(b, tile)
        partner(b)
        closing(b)
        b.close()
    panels()
    divider()
    if "--skip-video" not in sys.argv:
        video()
    for f in sorted(OUT.iterdir()):
        print(f"{f.name:28s} {f.stat().st_size / 1024:8.0f} KB")
