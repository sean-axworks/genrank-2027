"""쪽마다 공유 그림을 그린다. 검은 완장에 흰 줄 셋."""
import multiprocessing
import pathlib

from PIL import Image, ImageDraw, ImageFont

FONT = str(pathlib.Path(__file__).parent.parent / "web/fonts/GowunBatang-Bold.ttf")


def fit(draw, text, size, width):
    while size > 34:
        font = ImageFont.truetype(FONT, size)
        if draw.textlength(text, font=font) <= width:
            return font
        size -= 4
    return ImageFont.truetype(FONT, size)


def plate():
    image = Image.new("L", (1200, 630), 24)
    pen = ImageDraw.Draw(image)
    for i in range(3):
        pen.rectangle((0, 70 + i * 44, 1200, 88 + i * 44), fill=236)
    pen.text((80, 520), "사흘", font=ImageFont.truetype(FONT, 52), fill=236)
    return image


def one(job):
    path, title, sub = job
    image = plate()
    pen = ImageDraw.Draw(image)
    pen.text((80, 270), title, font=fit(pen, title, 88, 1040), fill=255)
    pen.text((80, 400), sub, font=fit(pen, sub, 46, 1040), fill=190)
    image.save(path)


def draw(folder, items):
    folder.mkdir(parents=True, exist_ok=True)
    with multiprocessing.Pool() as pool:
        pool.map(one, [(folder / f"{name}.png", title, sub) for name, title, sub in items], chunksize=40)
