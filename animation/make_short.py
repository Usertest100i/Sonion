"""Render a 10-second vertical (1080x1920) animated Short with Pillow + ffmpeg.

Run: python3 animation/make_short.py  ->  animation/short_preview.mp4
"""
import math
import os
import subprocess

from PIL import Image, ImageDraw, ImageFont

W, H, FPS, SECONDS = 1080, 1920, 30, 10
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "short_preview.mp4")

BG_TOP, BG_BOT = (18, 18, 32), (44, 20, 60)
WHITE, MUTED = (245, 245, 250), (170, 170, 190)
ACCENT, ACCENT2 = (255, 64, 96), (255, 196, 64)

BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def font(size, bold=True):
    return ImageFont.truetype(BOLD if bold else REG, size)


def clamp(x):
    return max(0.0, min(1.0, x))


def ease_out(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def back_out(x):
    x = clamp(x)
    c = 1.70158
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def background():
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        d.line([(0, y), (W, y)], fill=mix(BG_TOP, BG_BOT, y / H))
    return img


BG = background()


def text_center(d, y, s, f, fill, alpha=1.0, scale_font=None):
    f = scale_font or f
    w = d.textlength(s, font=f)
    col = tuple(int(c * alpha) for c in fill)
    d.text(((W - w) / 2, y), s, font=f, fill=col)


def overlay_text(img, y, s, size, fill, alpha, scale=1.0, bold=True):
    """Draw centred text with alpha and scale via a separate layer."""
    if alpha <= 0:
        return
    f = font(max(8, int(size * scale)), bold)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    w = d.textlength(s, font=f)
    bbox = f.getbbox(s)
    th = bbox[3] - bbox[1]
    d.text(((W - w) / 2, y - th / 2 - bbox[1]), s, font=f, fill=fill + (int(255 * clamp(alpha)),))
    img.alpha_composite(layer)


def scene_hook(img, t):
    # 0.0 - 3.0 s: hook lines pop in
    lines = [("Your next 5 Shorts", WHITE, 0.0), ("are hiding inside", WHITE, 0.35),
             ("your LONG video", ACCENT, 0.7)]
    for i, (s, col, start) in enumerate(lines):
        p = (t - start) / 0.45
        if p <= 0:
            continue
        out = clamp((t - 2.6) / 0.4)
        overlay_text(img, 760 + i * 140, s, 96, col, clamp(p) * (1 - out), back_out(p) * (1 - 0.1 * out))
    # underline swipe under last line
    p = ease_out((t - 1.2) / 0.5) * (1 - clamp((t - 2.6) / 0.4))
    if p > 0:
        d = ImageDraw.Draw(img)
        half = 330 * p
        d.rounded_rectangle([W / 2 - half, 1100, W / 2 + half, 1116], 8, fill=ACCENT2 + (255,))


def scene_timeline(img, t):
    # 3.0 - 6.5 s: a long timeline, highlighted moments lift out as Shorts
    lt = t - 3.0
    fade_in = ease_out(lt / 0.4)
    fade_out = 1 - clamp((t - 6.2) / 0.3)
    a = fade_in * fade_out
    if a <= 0:
        return
    overlay_text(img, 520, "1 long video", 80, WHITE, a)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x0, x1, y0, y1 = 90, W - 90, 700, 790
    grow = ease_out(lt / 0.8)
    d.rounded_rectangle([x0, y0, x0 + (x1 - x0) * grow, y1], 20, fill=(70, 70, 100, int(255 * a)))
    # playhead
    ph = x0 + (x1 - x0) * clamp((lt - 0.3) / 2.6)
    d.rectangle([ph - 4, y0 - 20, ph + 4, y1 + 20], fill=WHITE + (int(255 * a),))
    clips = [(0.08, 0.16), (0.27, 0.35), (0.46, 0.54), (0.65, 0.73), (0.84, 0.92)]
    for i, (s, e) in enumerate(clips):
        cs, ce = x0 + (x1 - x0) * s, x0 + (x1 - x0) * e
        hit = clamp((ph - cs) / max(1, (ce - cs)))
        if hit <= 0:
            continue
        d.rounded_rectangle([cs, y0, cs + (ce - cs) * hit, y1], 12, fill=ACCENT + (int(255 * a),))
        if hit >= 1:
            # lifted phone-shaped card
            lift = ease_out((ph - ce) / 120)
            cw, ch = 150, 266
            cx = 90 + i * ((W - 180 - cw) / 4)
            cy = 1250 - 330 * lift + 330
            d.rounded_rectangle([cx, cy, cx + cw, cy + ch], 24,
                                fill=(255, 255, 255, int(235 * a * lift)))
            d.rounded_rectangle([cx + 12, cy + 12, cx + cw - 12, cy + ch - 12], 16,
                                fill=mix(ACCENT, ACCENT2, i / 4) + (int(255 * a * lift),))
            tri = [(cx + cw / 2 - 22, cy + ch / 2 - 30), (cx + cw / 2 - 22, cy + ch / 2 + 30),
                   (cx + cw / 2 + 32, cy + ch / 2)]
            d.polygon(tri, fill=(255, 255, 255, int(255 * a * lift)))
    img.alpha_composite(layer)
    n = sum(1 for s, e in clips if ph >= x0 + (x1 - x0) * e)
    if n:
        overlay_text(img, 1680, f"= {n} Short{'s' if n > 1 else ''}", 90, ACCENT2, a)


def scene_steps(img, t):
    # 6.5 - 9.0 s: three steps tick in
    lt = t - 6.5
    out = 1 - clamp((t - 8.8) / 0.3)
    if lt <= 0 or out <= 0:
        return
    overlay_text(img, 560, "How:", 90, MUTED, ease_out(lt / 0.3) * out)
    steps = ["1. Grab the transcript", "2. Find standalone moments", "3. Hook in the first second"]
    for i, s in enumerate(steps):
        p = (lt - 0.3 - i * 0.45) / 0.4
        if p <= 0:
            continue
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        x = 80 - 200 * (1 - ease_out(p))
        y = 760 + i * 210
        al = int(255 * clamp(p) * out)
        d.rounded_rectangle([x, y, x + W - 160, y + 160], 30, fill=(255, 255, 255, int(al * 0.10)))
        d.rounded_rectangle([x, y, x + 14, y + 160], 7, fill=ACCENT + (al,))
        d.text((x + 50, y + 50), s, font=font(50), fill=WHITE + (al,))
        img.alpha_composite(layer)


def scene_cta(img, t):
    # 9.0 - 10.0 s: CTA punch
    lt = t - 9.0
    if lt <= 0:
        return
    p = back_out(lt / 0.4)
    overlay_text(img, 860, "Try it on", 90, WHITE, clamp(lt / 0.3), p)
    overlay_text(img, 1010, "your last upload", 100, ACCENT2, clamp((lt - 0.15) / 0.3),
                 back_out((lt - 0.15) / 0.4))
    pulse = 1 + 0.04 * math.sin(lt * 14)
    overlay_text(img, 1240, "▶", 140, ACCENT, clamp((lt - 0.3) / 0.3), pulse)


def progress_bar(img, t):
    d = ImageDraw.Draw(img)
    d.rectangle([0, H - 14, W * t / SECONDS, H], fill=ACCENT + (255,))


def frame(i):
    t = i / FPS
    img = BG.copy().convert("RGBA")
    scene_hook(img, t)
    scene_timeline(img, t)
    scene_steps(img, t)
    scene_cta(img, t)
    progress_bar(img, t)
    return img.convert("RGB")


def main():
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
           "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", "20",
           "-movflags", "+faststart", OUT]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(FPS * SECONDS):
        proc.stdin.write(frame(i).tobytes())
    proc.stdin.close()
    proc.wait()
    print("wrote", OUT)


if __name__ == "__main__":
    main()
