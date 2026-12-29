"""Generate a crisp GitHub README preview showcase image matching the FileSense AI Burgundy & Rose Studio UI."""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "docs"
OUT_DIR.mkdir(parents=True, exist_ok=True)
LOGO_PATH = ROOT / "frontend" / "assets" / "images" / "logo.png"


def get_font(size: int, bold: bool = False):
    candidates = [
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()


def build_preview():
    W, H = 1280, 740
    img = Image.new("RGBA", (W, H), (246, 230, 228, 255))
    px = img.load()
    # Soft warm rose-beige diagonal gradient background
    for y in range(H):
        for x in range(W):
            t = (x * 0.6 + y * 0.4) / W
            r = int(248 - t * 14)
            g = int(236 - t * 24)
            b = int(234 - t * 14)
            px[x, y] = (r, g, b, 255)

    draw = ImageDraw.Draw(img)

    # Outer desktop window frame shadow + body
    draw.rounded_rectangle([24, 24, W - 24, H - 24], radius=24, fill=(252, 242, 241, 255), outline=(125, 29, 63, 45), width=2)

    # Top Titlebar
    draw.rounded_rectangle([24, 24, W - 24, 62], radius=24, fill=(125, 29, 63, 255))
    draw.rectangle([24, 44, W - 24, 62], fill=(125, 29, 63, 255))
    draw.text((68, 34), "FileSense AI — Intelligent File Management & Storage Optimization", font=get_font(13, True), fill=(255, 255, 255, 255))
    draw.rounded_rectangle([W - 210, 32, W - 115, 54], radius=11, fill=(16, 185, 129, 90))
    draw.text((W - 194, 35), "Engine Online", font=get_font(11, True), fill=(236, 253, 245, 255))
    if LOGO_PATH.exists():
        tiny = Image.open(LOGO_PATH).convert("RGBA").resize((22, 22), Image.Resampling.LANCZOS)
        img.paste(tiny, (38, 32), tiny)

    # Left Burgundy Gradient Sidebar
    sx1, sy1, sx2, sy2 = 42, 80, 268, H - 42
    sb = Image.new("RGBA", (sx2 - sx1, sy2 - sy1), (0, 0, 0, 0))
    spx = sb.load()
    for y in range(sb.height):
        t = y / sb.height
        spx_r = int(125 + t * 43)
        spx_g = int(29 + t * 29)
        spx_b = int(63 + t * 31)
        for x in range(sb.width):
            spx[x, y] = (spx_r, spx_g, spx_b, 255)
    mask = Image.new("L", sb.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, sb.width, sb.height], radius=24, fill=255)
    img.paste(sb, (sx1, sy1), mask)

    if LOGO_PATH.exists():
        lg = Image.open(LOGO_PATH).convert("RGBA").resize((36, 36), Image.Resampling.LANCZOS)
        img.paste(lg, (sx1 + 18, sy1 + 18), lg)
    draw.text((sx1 + 64, sy1 + 19), "FileSense AI", font=get_font(16, True), fill=(255, 255, 255, 255))
    draw.text((sx1 + 64, sy1 + 39), "v1.0.0  Mashal Khan", font=get_font(10), fill=(255, 255, 255, 185))

    # Sidebar Search Box
    draw.rounded_rectangle([sx1 + 14, sy1 + 68, sx2 - 14, sy1 + 98], radius=10, fill=(104, 22, 52, 255), outline=(185, 95, 125, 255))
    draw.text((sx1 + 26, sy1 + 76), "Search tools...", font=get_font(11), fill=(242, 210, 220, 255))

    nav_items = [
        "Dashboard", "File Organizer", "Duplicate Detector", "Large File Finder",
        "Storage Analyzer", "File Search", "Bulk Renamer", "Backup Manager",
        "Reports", "Activity History", "Settings", "About FileSense AI",
    ]
    ny = sy1 + 114
    for i, label in enumerate(nav_items):
        if i == 0:
            draw.rounded_rectangle([sx1 + 12, ny, sx2 - 12, ny + 32], radius=11, fill=(255, 255, 255, 255))
            draw.text((sx1 + 26, ny + 8), label, font=get_font(12, True), fill=(125, 29, 63, 255))
        else:
            draw.text((sx1 + 26, ny + 8), label, font=get_font(12), fill=(255, 255, 255, 220))
        ny += 35

    # Profile badge at bottom
    draw.rounded_rectangle([sx1 + 14, sy2 - 58, sx2 - 14, sy2 - 14], radius=12, fill=(116, 26, 58, 255), outline=(190, 102, 132, 255))
    draw.ellipse([sx1 + 24, sy2 - 50, sx1 + 52, sy2 - 22], fill=(255, 255, 255, 255))
    draw.text((sx1 + 29, sy2 - 43), "MK", font=get_font(11, True), fill=(125, 29, 63, 255))
    draw.text((sx1 + 60, sy2 - 49), "Mashal Khan", font=get_font(11, True), fill=(255, 255, 255, 255))
    draw.text((sx1 + 60, sy2 - 33), "Developer & Admin", font=get_font(10), fill=(240, 210, 220, 255))

    # Main Content Header
    mx = 290
    draw.text((mx, 86), "Good afternoon, Mashal", font=get_font(26, True), fill=(42, 15, 25, 255))
    draw.text((mx, 118), "FileSense AI — Real-time storage telemetry, duplicate insights, and quick file operations.", font=get_font(12), fill=(92, 55, 69, 255))
    draw.rounded_rectangle([W - 280, 90, W - 180, 124], radius=17, fill=(255, 255, 255, 215), outline=(125, 29, 63, 60))
    draw.text((W - 262, 100), "Activity Log", font=get_font(11, True), fill=(42, 15, 25, 255))
    draw.rounded_rectangle([W - 168, 90, W - 44, 124], radius=17, fill=(42, 15, 25, 255))
    draw.text((W - 148, 100), "+ Scan Folder", font=get_font(11, True), fill=(255, 255, 255, 255))

    # Hero Burgundy Banner Card (left)
    hx1, hy1, hx2, hy2 = mx, 146, 895, 344
    hb = Image.new("RGBA", (hx2 - hx1, hy2 - hy1), (0, 0, 0, 0))
    hpx = hb.load()
    for y in range(hb.height):
        for x in range(hb.width):
            t = (x * 0.7 + y * 0.3) / hb.width
            hpx[x, y] = (int(125 + t * 43), int(29 + t * 29), int(63 + t * 31), 255)
    hmask = Image.new("L", hb.size, 0)
    ImageDraw.Draw(hmask).rounded_rectangle([0, 0, hb.width, hb.height], radius=24, fill=255)
    img.paste(hb, (hx1, hy1), hmask)
    draw.text((hx1 + 28, hy1 + 30), "Your storage is 96% unique", font=get_font(25, True), fill=(255, 255, 255, 255))
    draw.text((hx1 + 28, hy1 + 66), "Smart SHA-256 engine ready to organize files,", font=get_font(13), fill=(255, 255, 255, 220))
    draw.text((hx1 + 28, hy1 + 86), "detect duplicates, and reclaim disk space safely.", font=get_font(13), fill=(255, 255, 255, 220))
    draw.rounded_rectangle([hx1 + 28, hy1 + 126, hx1 + 162, hy1 + 162], radius=18, fill=(255, 255, 255, 255))
    draw.text((hx1 + 48, hy1 + 136), "Organize Files", font=get_font(12, True), fill=(125, 29, 63, 255))
    draw.rounded_rectangle([hx1 + 174, hy1 + 126, hx1 + 308, hy1 + 162], radius=18, fill=(108, 22, 52, 255), outline=(220, 145, 170, 255))
    draw.text((hx1 + 193, hy1 + 136), "Find Duplicates", font=get_font(12, True), fill=(255, 255, 255, 255))

    # Ring Gauge
    rcx, rcy, rr = hx2 - 102, (hy1 + hy2) // 2, 66
    draw.ellipse([rcx - rr, rcy - rr, rcx + rr, rcy + rr], outline=(255, 255, 255, 70), width=12)
    draw.arc([rcx - rr, rcy - rr, rcx + rr, rcy + rr], start=-90, end=255, fill=(255, 255, 255, 255), width=12)
    draw.text((rcx - 28, rcy - 18), "96%", font=get_font(26, True), fill=(255, 255, 255, 255))
    draw.text((rcx - 27, rcy + 14), "Clean Files", font=get_font(10), fill=(255, 255, 255, 210))

    # Right Calendar & Events Card
    cx1, cy1, cx2, cy2 = 915, 146, W - 44, 344
    draw.rounded_rectangle([cx1, cy1, cx2, cy2], radius=24, fill=(255, 255, 255, 200), outline=(255, 255, 255, 255), width=2)
    draw.text((cx1 + 18, cy1 + 16), "Activity & Schedule", font=get_font(14, True), fill=(42, 15, 25, 255))
    day_x = cx1 + 18
    for i, d in enumerate([26, 27, 28, 29, 30, 31, 1]):
        if i == 3:
            draw.rounded_rectangle([day_x, cy1 + 48, day_x + 34, cy1 + 78], radius=9, fill=(125, 29, 63, 255))
            draw.text((day_x + 9, cy1 + 56), str(d), font=get_font(11, True), fill=(255, 255, 255, 255))
        else:
            draw.rounded_rectangle([day_x, cy1 + 48, day_x + 34, cy1 + 78], radius=9, fill=(255, 255, 255, 240))
            draw.text((day_x + 10, cy1 + 56), str(d), font=get_font(11), fill=(42, 15, 25, 255))
        day_x += 41

    evs = [("Smart Scan Completed", "10:30  Indexed 14,820 files"), ("Duplicate Check", "14:45  SHA-256 verified")]
    ey = cy1 + 92
    for title, sub in evs:
        draw.rounded_rectangle([cx1 + 18, ey, cx2 - 18, ey + 42], radius=11, fill=(255, 255, 255, 245))
        draw.rectangle([cx1 + 18, ey + 4, cx1 + 23, ey + 38], fill=(168, 58, 94, 255))
        draw.text((cx1 + 32, ey + 5), title, font=get_font(11, True), fill=(42, 15, 25, 255))
        draw.text((cx1 + 32, ey + 21), sub, font=get_font(10), fill=(127, 89, 103, 255))
        ey += 50

    # 4 Stat Cards Row
    cards = [
        ("14,820", "Total files scanned", "+100% indexed", False, (168, 58, 94, 255)),
        ("42", "Duplicate files found", "Save 380 MB", False, (125, 29, 63, 255)),
        ("28.4 GB", "Total storage used", "Last scan: Today", True, (255, 255, 255, 230)),
        ("18", "Large files found", "12 organize runs", False, (5, 150, 105, 255)),
    ]
    cw = (W - 44 - mx - 42) // 4
    kx = mx
    ky1, ky2 = 364, 514
    for val, lbl, sub, is_wine, spark_color in cards:
        if is_wine:
            draw.rounded_rectangle([kx, ky1, kx + cw, ky2], radius=22, fill=(125, 29, 63, 255))
            vc, lc, sc = (255, 255, 255, 255), (255, 255, 255, 210), (255, 255, 255, 230)
        else:
            draw.rounded_rectangle([kx, ky1, kx + cw, ky2], radius=22, fill=(255, 255, 255, 205), outline=(255, 255, 255, 255), width=2)
            vc, lc, sc = (42, 15, 25, 255), (92, 55, 69, 255), (5, 150, 105, 255)
        draw.text((kx + 18, ky1 + 18), val, font=get_font(26, True), fill=vc)
        draw.text((kx + 18, ky1 + 52), lbl, font=get_font(12), fill=lc)
        draw.text((kx + 18, ky1 + 76), sub, font=get_font(11, True), fill=sc)
        pts = [(kx + 18, ky2 - 20), (kx + 58, ky2 - 30), (kx + 98, ky2 - 24), (kx + 138, ky2 - 38), (kx + cw - 18, ky2 - 44)]
        draw.line(pts, fill=spark_color, width=3)
        kx += cw + 14

    # Bottom Storage Composition & Feature Highlights Card
    bx1, by1, bx2, by2 = mx, 534, W - 44, H - 42
    draw.rounded_rectangle([bx1, by1, bx2, by2], radius=22, fill=(255, 255, 255, 200), outline=(255, 255, 255, 255), width=2)
    draw.text((bx1 + 22, by1 + 18), "Storage Composition", font=get_font(14, True), fill=(42, 15, 25, 255))
    draw.text((bx2 - 245, by1 + 20), "28.4 GB across 7 categories", font=get_font(11), fill=(127, 89, 103, 255))

    segs = [(0.30, (125, 29, 63)), (0.22, (168, 58, 94)), (0.18, (225, 29, 72)), (0.12, (245, 158, 11)), (0.10, (16, 185, 129)), (0.08, (156, 163, 175))]
    bar_w = (bx2 - bx1 - 44)
    sx = bx1 + 22
    for frac, col in segs:
        sw = int(bar_w * frac)
        draw.rounded_rectangle([sx, by1 + 52, sx + sw - 4, by1 + 66], radius=6, fill=col + (255,))
        sx += sw

    labels = ["Images 30%", "Documents 22%", "Videos 18%", "Archives 12%", "Code 10%", "Others 8%"]
    lx = bx1 + 22
    for lbl, (_, col) in zip(labels, segs):
        draw.rounded_rectangle([lx, by1 + 88, lx + 12, by1 + 100], radius=3, fill=col + (255,))
        draw.text((lx + 18, by1 + 86), lbl, font=get_font(11, True), fill=(42, 15, 25, 255))
        lx += 148

    draw.text((bx1 + 22, by1 + 124), "Built with Python Flask + SQLite + SHA-256 + Pandas + OpenPyXL + ReportLab + Electron  |  Developed by Mashal Khan", font=get_font(11), fill=(92, 55, 69, 255))

    out_path = OUT_DIR / "preview.png"
    img.convert("RGB").save(out_path, format="PNG", optimize=True)
    print(f"Generated README preview: {out_path}")


if __name__ == "__main__":
    build_preview()
