"""
prepare_site_images.py
======================
Makes the small, web-sized images used by index.html and science.html from the
full-size originals. The originals are only read, never changed.

All judgment calls (which source goes where, how it is cropped, output size)
are in the tables below. Change a row and re-run to swap or re-crop an image;
the output file names stay the same. If you swap a science figure, also update
its full-size link, caption, and alt text in science.html.

Usage:
    python prepare_site_images.py      # preview while DRY_RUN = True
    Set DRY_RUN = False to write the files.

Requires Pillow (pip install pillow).
"""

import io
import zipfile
from pathlib import Path

from PIL import Image, ImageOps

REPO_ROOT = Path(__file__).resolve().parent
OUTPUT_FOLDER = REPO_ROOT / "images" / "web"
DRY_RUN = True

JPEG_QUALITY = 85

# Homepage card pictures are shown about 350 px wide; 720 px stays sharp on
# high-resolution screens.
CARD_SIZE = (720, 324)

# Small square shown beside each science-result title.
THUMBNAIL_SIZE = (160, 160)

# Longest allowed width for the full figures on science.html.
FIGURE_MAX_WIDTH = 1200

# A source inside a PowerPoint file is written as (pptx path, path inside it).
GASS_FIGURE = ("images/Figure.pptx", "ppt/media/image2.jpeg")
# macOS puts a narrow no-break space (\u202f) before "PM" in this file name.
LEO_P_SINGLE_PANEL = "images/Screenshot 2026-12-21 at 2.00.01\u202fPM.png"

# Crop boxes are (left, top, right, bottom) as fractions of the source image.
# Cards and thumbnails are then trimmed evenly to the exact output shape.

# Homepage cards: output name -> (source, crop box)
CARD_IMAGES = {
    # GridView display, left panel (channel map) only: Haynes et al. 2018, Fig. 7
    "card-data.jpg": ("images/apjaac956f7_hr.jpg", (0.075, 0.18, 0.45, 0.46)),
    # Arecibo platform structure
    "card-survey-design.jpg": ("images/IMG_1891.JPG", (0.0, 0.15, 1.0, 0.85)),
    # The Acknowledgements card shows the three footer logos directly in
    # index.html, so it has no row here.
    # Leo P, panel (b) of Bernstein-Cooper et al. 2014, Fig. 4
    "card-science.jpg": (LEO_P_SINGLE_PANEL, (0.03, 0.18, 0.97, 0.66)),
    "card-education.jpg": ("images/DSC_1759.JPG", (0.05, 0.3, 0.9, 0.87)),
    # Browser screenshot of rwebhtml/index.html, below its archive notice
    "card-archives.jpg": ("images/original_website_screenshot.png", (0.1, 0.068, 0.9, 0.518)),
    # Alternates, not in use:
    #   survey design: ("images/DSC_0419.JPG", (0.0, 0.05, 1.0, 0.75))  (dome at sunset)
    #   survey design: ("rwebhtml/images/sabrina_cover.gif", (0.05, 0.08, 1.0, 0.65))  (ALFA receiver)
    #   archives:      ("images/DSC_0419.JPG", (0.0, 0.05, 1.0, 0.75))
}

# Full figures in the science results: output name -> source
# (shown whole unless listed in SCIENCE_FIGURE_CROPS below)
SCIENCE_FIGURES = {
    "science-source-distribution.jpg": "haynes2018_fig1.jpg",
    "science-mass-functions.jpg": "images/apj447270f3_hr.jpg",
    "science-leo-p.jpg": "images/aj494900f4_hr.jpg",
    "science-tidal-dwarf.jpg": "images/ajacc4c6f17_hr.jpg",
    "science-coma-p.jpg": "images/ajaafb39f1_hr.jpg",
    "science-gass-galaxies.jpg": GASS_FIGURE,
    "science-filament-infall.jpg": "images/apjaeb0a8f7_hr.jpg",
    # Fig. 14 of Papastergis et al. 2013 (arXiv 1308.2661): the ALFALFA sample.
    # images/apj483738f16_hr.jpg is NOT used: it is Fig. 16, the SDSS "red" sample.
    "science-correlation-function.jpg": "images/papastergis2013_fig14.png",
    # Guo et al. 2020, Fig. 8
    "science-halo-mass.jpg": "images/apjab886ff8_hr.jpg",
    "science-gridview.jpg": "images/apjaac956f7_hr.jpg",
}

# Full figures that show only part of the original: output name -> crop box.
# On science.html these still link to the complete original figure.
SCIENCE_FIGURE_CROPS = {
    # Left panel only (baryonic Tully-Fisher relation) of the Ball et al. 2026 figure
    "science-filament-infall.jpg": (0.0, 0.05, 0.475, 0.95),
}

# Thumbnails beside the result titles: output name -> (source, crop box)
SCIENCE_THUMBNAILS = {
    "thumb-source-distribution.jpg": ("haynes2018_fig1.jpg", (0.35, 0.02, 0.6, 0.41)),
    "thumb-mass-functions.jpg": ("images/apj447270f3_hr.jpg", (0.1, 0.02, 0.98, 0.98)),
    "thumb-leo-p.jpg": (LEO_P_SINGLE_PANEL, (0.2, 0.12, 0.85, 0.78)),
    "thumb-coma-p.jpg": ("images/ajaafb39f1_hr.jpg", (0.45, 0.2, 0.85, 0.8)),
    # One spiral galaxy stamp from the GASS figure
    "thumb-gass-galaxies.jpg": (GASS_FIGURE, (0.005, 0.68, 0.17, 0.818)),
    "thumb-correlation-function.jpg": ("images/papastergis2013_fig14.png", (0.15, 0.04, 0.91, 0.87)),
    "thumb-halo-mass.jpg": ("images/apjab886ff8_hr.jpg", (0.19, 0.0, 0.98, 0.85)),
    "thumb-gridview.jpg": ("images/apjaac956f7_hr.jpg", (0.075, 0.07, 0.45, 0.55)),
}


def open_source(source):
    """Open an image from the repo, or from inside a PowerPoint file."""
    if isinstance(source, tuple):
        powerpoint_path, inner_path = source
        with zipfile.ZipFile(REPO_ROOT / powerpoint_path) as powerpoint:
            image = Image.open(io.BytesIO(powerpoint.read(inner_path)))
    else:
        image = Image.open(REPO_ROOT / source)
    # Apply the camera's rotation flag, because camera metadata is not saved below.
    return ImageOps.exif_transpose(image).convert("RGB")


def crop_by_fraction(image, crop_box):
    """Crop using fractions of the image width and height."""
    left, top, right, bottom = crop_box
    return image.crop((
        round(left * image.width),
        round(top * image.height),
        round(right * image.width),
        round(bottom * image.height),
    ))


def save_image(image, output_name, source):
    """Report the image, and write it unless this is a dry run."""
    print(f"{output_name}: {image.width}x{image.height}  <- {source}")
    if DRY_RUN:
        return
    OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)
    # No exif argument, so camera metadata (including any location) is dropped.
    image.save(OUTPUT_FOLDER / output_name, quality=JPEG_QUALITY, optimize=True)


def main():
    # Cards and thumbnails: crop, then fit to one exact size
    for image_table, output_size in (
        (CARD_IMAGES, CARD_SIZE),
        (SCIENCE_THUMBNAILS, THUMBNAIL_SIZE),
    ):
        for output_name, (source, crop_box) in image_table.items():
            cropped = crop_by_fraction(open_source(source), crop_box)
            save_image(ImageOps.fit(cropped, output_size), output_name, source)

    # Full figures: crop only if listed, shrink to the maximum width, never enlarge
    for output_name, source in SCIENCE_FIGURES.items():
        figure = open_source(source)
        if output_name in SCIENCE_FIGURE_CROPS:
            figure = crop_by_fraction(figure, SCIENCE_FIGURE_CROPS[output_name])
        figure.thumbnail((FIGURE_MAX_WIDTH, figure.height))
        save_image(figure, output_name, source)

    if DRY_RUN:
        print("\nDRY_RUN = True: nothing was written.")


if __name__ == "__main__":
    main()
