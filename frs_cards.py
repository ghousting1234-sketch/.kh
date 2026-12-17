from __future__ import annotations

import asyncio
import io
from typing import Iterable

import aiohttp
from PIL import Image, ImageDraw, ImageFont, ImageOps


WIDTH, HEIGHT = 1200, 760
BG = (7, 16, 29)
PANEL = (13, 29, 46)
CYAN = (20, 184, 232)
WHITE = (245, 247, 250)
MUTED = (174, 183, 197)


def _font(size: int, bold: bool = False):
    candidates = (
        ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
         "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf"]
        if bold else
        ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
         "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"]
    )
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    return ImageFont.load_default()


async def _load_photo(url: str | None) -> Image.Image | None:
    if not url or not url.startswith("https://"):
        return None
    timeout = aiohttp.ClientTimeout(total=8)
    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url, allow_redirects=True) as response:
                if response.status != 200:
                    return None
                if not (response.headers.get("Content-Type", "").lower().startswith("image/")):
                    return None
                raw = await response.content.read(4 * 1024 * 1024 + 1)
                if len(raw) > 4 * 1024 * 1024:
                    return None
        image = Image.open(io.BytesIO(raw)).convert("RGB")
        return ImageOps.fit(image, (340, 430), method=Image.Resampling.LANCZOS)
    except Exception:
        return None


def _fit_text(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> str:
    text = str(text)
    while text and draw.textbbox((0, 0), text, font=font)[2] > max_width:
        text = text[:-2].rstrip() + "…"
    return text


async def render_card(
    title: str,
    subtitle: str,
    photo_url: str | None = None,
    metrics: Iterable[tuple[str, str]] = (),
    details: Iterable[tuple[str, str]] = (),
    footer: str = "MYSTRIX OFFICIAL FC · REGISTRO DA FEDERAÇÃO",
) -> bytes:
    canvas = Image.new("RGB", (WIDTH, HEIGHT), BG)
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((24, 24, WIDTH - 24, HEIGHT - 24), radius=30, fill=PANEL, outline=CYAN, width=5)
    draw.rectangle((24, 24, WIDTH - 24, 112), fill=CYAN)
    draw.text((58, 48), "MYX", font=_font(42, True), fill=WHITE)
    draw.text((170, 57), "PLAYER CAREER / OFFICIAL CLUB RECORD", font=_font(25, True), fill=WHITE)

    photo = await _load_photo(photo_url)
    if photo:
        canvas.paste(photo, (58, 150))
        draw.rounded_rectangle((58, 150, 398, 580), radius=18, outline=(90, 96, 110), width=3)
    else:
        draw.rounded_rectangle((58, 150, 398, 580), radius=18, fill=(38, 43, 56), outline=(90, 96, 110), width=3)
        draw.text((130, 340), "MYX", font=_font(72, True), fill=CYAN)

    draw.text((450, 155), _fit_text(draw, title, _font(48, True), 680), font=_font(48, True), fill=WHITE)
    draw.text((452, 220), _fit_text(draw, subtitle, _font(26), 680), font=_font(26), fill=MUTED)

    metric_list = list(metrics)[:6]
    x0, y0, cell_w, cell_h = 450, 285, 215, 112
    for index, (label, value) in enumerate(metric_list):
        col, row = index % 3, index // 3
        x, y = x0 + col * (cell_w + 12), y0 + row * (cell_h + 14)
        draw.rounded_rectangle((x, y, x + cell_w, y + cell_h), radius=16, fill=(39, 45, 59))
        draw.text((x + 16, y + 15), _fit_text(draw, str(value), _font(35, True), cell_w - 30), font=_font(35, True), fill=WHITE)
        draw.text((x + 16, y + 70), _fit_text(draw, str(label).upper(), _font(16, True), cell_w - 30), font=_font(16, True), fill=MUTED)

    details_list = list(details)[:7]
    y = 540
    for label, value in details_list:
        text = f"{label}: {value}"
        draw.text((450, y), _fit_text(draw, text, _font(18), 680), font=_font(18), fill=WHITE)
        y += 22

    draw.line((58, 675, WIDTH - 58, 675), fill=(73, 80, 94), width=2)
    draw.text((58, 694), footer, font=_font(16, True), fill=MUTED)
    output = io.BytesIO()
    canvas.save(output, format="PNG", optimize=True)
    return output.getvalue()
