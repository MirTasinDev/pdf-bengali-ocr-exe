from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageFilter, ImageOps


def preprocess_image(input_path: Path, output_path: Path, variant: str = "balanced") -> Path:
    img = Image.open(input_path)
    gray = ImageOps.grayscale(img)

    # Slight contrast boost helps Bangla characters separate from background noise.
    autocontrast = ImageOps.autocontrast(gray, cutoff=1)
    denoise = autocontrast.filter(ImageFilter.MedianFilter(size=3))

    # Adaptive threshold based on page brightness instead of fixed value.
    histogram = denoise.histogram()
    total_pixels = denoise.width * denoise.height
    weighted_sum = sum(value * count for value, count in enumerate(histogram))
    mean_luma = weighted_sum / max(total_pixels, 1)
    threshold = int(max(120, min(185, mean_luma * 0.92)))

    if variant == "gray":
        upscale = denoise.resize((int(denoise.width * 2.0), int(denoise.height * 2.0)), Image.Resampling.LANCZOS)
        upscale.save(output_path, format="PNG")
        return output_path

    if variant == "soft":
        bw = denoise.point(lambda x: 255 if x > max(threshold - 10, 90) else 0, mode="1")
        upscale = bw.resize((int(bw.width * 1.4), int(bw.height * 1.4)), Image.Resampling.LANCZOS)
        upscale.save(output_path, format="PNG")
        return output_path

    if variant == "aggressive":
        filtered = denoise.filter(ImageFilter.SHARPEN)
        bw = filtered.point(lambda x: 255 if x > min(threshold + 12, 220) else 0, mode="1")
        upscale = bw.resize((int(bw.width * 1.8), int(bw.height * 1.8)), Image.Resampling.LANCZOS)
        upscale.save(output_path, format="PNG")
        return output_path

    bw = denoise.point(lambda x: 255 if x > threshold else 0, mode="1")
    upscale = bw.resize((int(bw.width * 1.6), int(bw.height * 1.6)), Image.Resampling.LANCZOS)
    upscale.save(output_path, format="PNG")
    return output_path
