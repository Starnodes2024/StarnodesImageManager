"""Generated audio artwork; no album-art dependency or external assets."""


def make_icon(path: str, size: int = 256):
    """Return a detached PIL image with a scalable music-note symbol.

    The extension chooses a restrained accent color. Shapes are drawn rather
    than rendered as font glyphs, so thumbnails work on every Windows install.
    """
    import os
    from PIL import Image, ImageDraw

    ext = os.path.splitext(path)[1].lower()
    accents = {
        ".wav": (167, 139, 250),
        ".mp3": (255, 215, 106),
        ".flac": (94, 201, 138),
        ".opus": (96, 165, 250),
    }
    accent = accents.get(ext, (167, 139, 250))
    image = Image.new("RGB", (size, size), (23, 27, 35))
    draw = ImageDraw.Draw(image)
    margin = max(3, round(size * 0.045))
    draw.rounded_rectangle(
        (margin, margin, size - margin - 1, size - margin - 1),
        radius=max(8, round(size * 0.09)), fill=(30, 35, 46),
        outline=(54, 61, 76), width=max(1, round(size * 0.008)))

    # Soft concentric discs make the icon recognizable without resembling a
    # video play button. All coordinates scale with the requested thumbnail.
    cx, cy = size * 0.50, size * 0.48
    for radius, color in ((0.35, (37, 43, 56)), (0.27, (42, 49, 63))):
        r = size * radius
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=color)

    width = max(3, round(size * 0.045))
    # Eighth note: stem, flag and two filled note heads.
    draw.line((size * 0.56, size * 0.27, size * 0.56, size * 0.64),
              fill=accent, width=width)
    draw.line((size * 0.56, size * 0.28, size * 0.73, size * 0.34),
              fill=accent, width=width)
    draw.line((size * 0.73, size * 0.34, size * 0.73, size * 0.57),
              fill=accent, width=width)
    draw.ellipse((size * 0.39, size * 0.57, size * 0.58, size * 0.73), fill=accent)
    draw.ellipse((size * 0.56, size * 0.51, size * 0.75, size * 0.67), fill=accent)
    return image
