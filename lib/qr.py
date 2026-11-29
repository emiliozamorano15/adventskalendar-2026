"""Claim QR codes: one PNG per day and a printable A4 sheet. Used by scripts/make_qr.py and the admin page.
Anyone holding a code can claim its coins, so the output stays in git-ignored qr_out/ or behind the admin PIN."""
import io
import segno
from PIL import Image, ImageDraw, ImageFont

W, H, COLS, ROWS = 2480, 3508, 2, 3            # A4 at 300 dpi, six codes per page

def valid_base(base: str) -> bool:
    """The address is printed into every code, so a placeholder must never reach paper."""
    return base.startswith("https://") and "CHANGE-ME" not in base

def claim_url(base: str, secret: str) -> str:
    return f"{base.rstrip('/')}/?claim={secret}"

def png(url: str, scale: int = 10) -> bytes:
    buf = io.BytesIO()
    segno.make(url, error="m").save(buf, kind="png", scale=scale, border=2)
    return buf.getvalue()

def font(size: int):
    """A TrueType font with accents (Día, lámpara); Pillow's built-in one has none."""
    for name in ("DejaVuSans.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf", "C:/Windows/Fonts/arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)

def pdf(days: list[dict], base: str) -> bytes:
    """days: dicts with date, secret, answer, sorted by date. Each cell: day, code, hiding place, cut line."""
    cell_w, cell_h = W // COLS, H // ROWS
    big, small = font(110), font(50)
    pages = []
    for i, d in enumerate(days):
        if i % (COLS * ROWS) == 0:
            pages.append(Image.new("RGB", (W, H), "white"))
        page, slot = pages[-1], i % (COLS * ROWS)
        x0, y0 = (slot % COLS) * cell_w, (slot // COLS) * cell_h
        img = Image.open(io.BytesIO(png(claim_url(base, d["secret"]), scale=24))).convert("RGB")
        page.paste(img, (x0 + (cell_w - img.width) // 2, y0 + 170))
        draw = ImageDraw.Draw(page)
        draw.text((x0 + cell_w // 2, y0 + 90), f"Día {int(d['date'][-2:])}", font=big, fill="black", anchor="mm")
        draw.text((x0 + cell_w // 2, y0 + 190 + img.height), f"Esconder en: {d['answer'] or '-'}", font=small, fill="gray", anchor="mm")
        draw.rectangle([x0 + 20, y0 + 20, x0 + cell_w - 20, y0 + cell_h - 20], outline="lightgray", width=4)   # cut line
    out = io.BytesIO()
    pages[0].save(out, "PDF", save_all=True, append_images=pages[1:], resolution=300)
    return out.getvalue()
