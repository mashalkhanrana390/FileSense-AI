"""Generate the unique FileSense AI 'Optical Strata Prism' brand mark (SVG, PNG, multi-size ICO)."""

from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
IMG_DIR = ROOT / "frontend" / "assets" / "images"
BUILD_DIR = ROOT / "build"

IMG_DIR.mkdir(parents=True, exist_ok=True)
BUILD_DIR.mkdir(parents=True, exist_ok=True)

SVG_LOGO = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128" fill="none">
  <defs>
    <linearGradient id="hexBg" x1="16" y1="10" x2="112" y2="118" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#0b1326"/>
      <stop offset="55%" stop-color="#060a14"/>
      <stop offset="100%" stop-color="#110c24"/>
    </linearGradient>
    <linearGradient id="rimGrad" x1="14" y1="12" x2="114" y2="116" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#22d3ee"/>
      <stop offset="48%" stop-color="#3b82f6"/>
      <stop offset="100%" stop-color="#8b5cf6"/>
    </linearGradient>
    <linearGradient id="sliceTop" x1="28" y1="24" x2="100" y2="56" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#22d3ee"/>
      <stop offset="100%" stop-color="#38bdf8"/>
    </linearGradient>
    <linearGradient id="sliceMid" x1="28" y1="48" x2="100" y2="78" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#3b82f6"/>
      <stop offset="100%" stop-color="#6366f1"/>
    </linearGradient>
    <linearGradient id="sliceBot" x1="28" y1="72" x2="100" y2="102" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#7c3aed"/>
      <stop offset="100%" stop-color="#a855f7"/>
    </linearGradient>
  </defs>

  <!-- Outer Precision Hexagon -->
  <polygon points="64,6 114,35 114,93 64,122 14,93 14,35" fill="url(#hexBg)" stroke="url(#rimGrad)" stroke-width="4" stroke-linejoin="round"/>
  <!-- Inner Subtle Architectural Frame -->
  <polygon points="64,16 105,40 105,88 64,112 23,88 23,40" fill="none" stroke="#22d3ee" stroke-opacity="0.16" stroke-width="1.5"/>

  <!-- Three Isometric Data Strata Slices (File Organization + Deduplication) -->
  <polygon points="64,29 94,45 64,61 34,45" fill="url(#sliceTop)" opacity="0.95"/>
  <polygon points="64,48 94,64 64,80 34,64" fill="url(#sliceMid)" opacity="0.92"/>
  <polygon points="64,67 94,83 64,99 34,83" fill="url(#sliceBot)" opacity="0.88"/>

  <!-- Converging Optical Core (The 'Sense' Intelligence Nexus) -->
  <polygon points="64,46 78,64 64,82 50,64" fill="#04070f" stroke="#e2e8f0" stroke-width="2.2" stroke-linejoin="round"/>
  <polygon points="64,53 72,64 64,75 56,64" fill="url(#rimGrad)"/>
  <circle cx="64" cy="64" r="3.4" fill="#f8fafc"/>
</svg>
"""


def lerp(c1, c2, t):
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(len(c1)))


def make_gradient(size, c_start, c_end, c_mid=None):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    px = img.load()
    for y in range(size):
        for x in range(size):
            t = max(0.0, min(1.0, (x * 0.55 + y * 0.45) / size))
            if c_mid is not None:
                if t < 0.5:
                    px[x, y] = lerp(c_start, c_mid, t * 2)
                else:
                    px[x, y] = lerp(c_mid, c_end, (t - 0.5) * 2)
            else:
                px[x, y] = lerp(c_start, c_end, t)
    return img


def poly_fill(base, pts, fill_img):
    mask = Image.new("L", base.size, 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    base.paste(fill_img, (0, 0), mask)


def generate_brand_assets():
    # Render at 2x (1024px) then downsample cleanly with LANCZOS for razor-sharp edges
    S = 1024
    k = S / 128.0
    def P(pairs):
        return [(x * k, y * k) for (x, y) in pairs]

    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))

    # Gradients
    bg_grad = make_gradient(S, (11, 19, 38, 255), (17, 12, 36, 255), (6, 10, 20, 255))
    rim_grad = make_gradient(S, (34, 211, 238, 255), (139, 92, 246, 255), (59, 130, 246, 255))
    top_grad = make_gradient(S, (34, 211, 238, 255), (56, 189, 248, 245))
    mid_grad = make_gradient(S, (59, 130, 246, 245), (99, 102, 241, 245))
    bot_grad = make_gradient(S, (124, 58, 237, 235), (168, 85, 247, 235))

    hex_outer = P([(64, 6), (114, 35), (114, 93), (64, 122), (14, 93), (14, 35)])
    hex_inner = P([(64, 16), (105, 40), (105, 88), (64, 112), (23, 88), (23, 40)])

    # Outer Hexagon Fill
    poly_fill(img, hex_outer, bg_grad)

    # Soft cyan-violet ambient core glow inside hexagon
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    cx, cy = S // 2, S // 2
    for r in range(380, 20, -14):
        alpha = int((1 - r / 380) * 32)
        gdraw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(34, 211, 238, alpha))
    hex_mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(hex_mask).polygon(hex_outer, fill=255)
    glow_clipped = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    glow_clipped.paste(glow, (0, 0), hex_mask)
    img = Image.alpha_composite(img, glow_clipped)

    # Gradient Rim Stroke
    rim_mask = Image.new("L", (S, S), 0)
    rmdraw = ImageDraw.Draw(rim_mask)
    rmdraw.line(hex_outer + [hex_outer[0]], fill=255, width=int(4.2 * k))
    for x, y in hex_outer:
        r = 2.1 * k
        rmdraw.ellipse([x - r, y - r, x + r, y + r], fill=255)
    img.paste(rim_grad, (0, 0), rim_mask)

    # Subtle architectural inner hex line
    inner_layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    idraw = ImageDraw.Draw(inner_layer)
    idraw.line(hex_inner + [hex_inner[0]], fill=(34, 211, 238, 46), width=int(1.6 * k))
    img = Image.alpha_composite(img, inner_layer)

    # Three Isometric Strata Slices
    slice_top = P([(64, 29), (94, 45), (64, 61), (34, 45)])
    slice_mid = P([(64, 48), (94, 64), (64, 80), (34, 64)])
    slice_bot = P([(64, 67), (94, 83), (64, 99), (34, 83)])

    poly_fill(img, slice_bot, bot_grad)
    poly_fill(img, slice_mid, mid_grad)
    poly_fill(img, slice_top, top_grad)

    # Thin luminous edge highlight on top slice
    edge_layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    edraw = ImageDraw.Draw(edge_layer)
    edraw.line(slice_top + [slice_top[0]], fill=(248, 250, 252, 85), width=int(1.2 * k))
    img = Image.alpha_composite(img, edge_layer)

    # Optical Diamond Core (dark cutout + crisp outline + luminous prism)
    core_outer = P([(64, 46), (78, 64), (64, 82), (50, 64)])
    core_inner = P([(64, 53), (72, 64), (64, 75), (56, 64)])

    draw = ImageDraw.Draw(img)
    draw.polygon(core_outer, fill=(4, 7, 15, 255))
    draw.line(core_outer + [core_outer[0]], fill=(241, 245, 249, 245), width=int(2.2 * k))
    r_cap = 1.1 * k
    for x, y in core_outer:
        draw.ellipse([x - r_cap, y - r_cap, x + r_cap, y + r_cap], fill=(241, 245, 249, 245))
    poly_fill(img, core_inner, rim_grad)

    # Bright center optical pinpoint
    r_dot = 3.6 * k
    draw = ImageDraw.Draw(img)
    draw.ellipse([cx - r_dot, cy - r_dot, cx + r_dot, cy + r_dot], fill=(248, 250, 252, 255))

    final_512 = img.resize((512, 512), Image.Resampling.LANCZOS)

    svg_path = IMG_DIR / "logo.svg"
    png_path = IMG_DIR / "logo.png"
    ico_path = BUILD_DIR / "icon.ico"

    svg_path.write_text(SVG_LOGO.strip() + "\n", encoding="utf-8")
    final_512.save(png_path, format="PNG")
    final_512.save(
        ico_path,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print(f"Generated unique brand mark: {svg_path}")
    print(f"Generated unique brand PNG:  {png_path}")
    print(f"Generated unique Windows ICO:{ico_path}")


if __name__ == "__main__":
    generate_brand_assets()
