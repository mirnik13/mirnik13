from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


COLORS = {
    "PHP": "#a995ff",
    "C++": "#ff72af",
    "JavaScript": "#ffd263",
    "C#": "#76e5a5",
    "HTML": "#ff956f",
    "C": "#73ddf6",
    "CSS": "#87a9ff",
    "TypeScript": "#60c9ff",
    "Makefile": "#e6a1ff",
    "Другие": "#a5aed2",
}
EXTRA_COLORS = ("#75e0df", "#e7b6ff", "#ffae85", "#99b5ff", "#a9e577")


def chart_font(size, bold=False):
    candidates = [
        f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if bold else ''}.ttf",
        f"C:/Windows/Fonts/segoeui{'b' if bold else ''}.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).is_file():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default(size=size)


def fit_label(draw, label, font, max_width):
    if draw.textlength(label, font=font) <= max_width:
        return label
    while label and draw.textlength(f"{label}…", font=font) > max_width:
        label = label[:-1]
    return f"{label}…"


def save_chart(path, rows, total):
    width, row_height = 1040, 51
    height = 105 + row_height * len(rows)
    image = Image.new("RGBA", (width, height))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, width - 1, height - 1), radius=27,
                           fill="#14132b", outline="#3d3567", width=2)
    draw.rounded_rectangle((31, 29, width - 31, 48), radius=9, fill="#2a2549")
    label_font, number_font = chart_font(25, bold=True), chart_font(23)
    x_min, x_max = 272, 878
    maximum = max(size for _, size in rows)
    max_percent = min(100, max(10, ((100 * maximum + 10 * total - 1) // (10 * total)) * 10))

    # The upper ribbon uses the full total. The individual rows share the scale below it.
    cursor = 33
    for index, (language, size) in enumerate(rows):
        color = COLORS.get(language, EXTRA_COLORS[index % len(EXTRA_COLORS)])
        stop = 33 + round((width - 66) * sum(v for _, v in rows[:index + 1]) / total)
        if stop > cursor:
            draw.rectangle((cursor, 31, stop - 1, 46), fill=color)
        cursor = stop + 1

    top = 70
    bottom = top + row_height * len(rows)
    tick_font = chart_font(16)
    for percent in range(0, max_percent + 1, 10):
        x = round(x_min + (x_max - x_min) * percent / max_percent)
        draw.line((x, top, x, bottom), fill="#302b50", width=1)
        draw.text((x, bottom + 7), f"{percent}%", font=tick_font, fill="#aeb6d5", anchor="mt")

    for index, (language, size) in enumerate(rows):
        color = COLORS.get(language, EXTRA_COLORS[index % len(EXTRA_COLORS)])
        y = top + index * row_height + row_height // 2
        percent = 100 * size / total
        label = fit_label(draw, language, label_font, x_min - 75)
        display = f"{percent:.1f}%".replace(".", ",") if percent >= 0.1 else "<0,1%"
        draw.ellipse((35, y - 6, 47, y + 6), fill=color)
        draw.text((60, y), label, font=label_font, fill="#f3f0ff", anchor="lm")
        bar_end = max(x_min + 3, round(x_min + (x_max - x_min) * percent / max_percent))
        draw.rounded_rectangle((x_min, y - 8, bar_end, y + 8), radius=8, fill=color)
        draw.text((width - 33, y), display, font=number_font, fill="#f3f0ff", anchor="rm")

    output = BytesIO()
    image.save(output, format="PNG", optimize=True)
    data = output.getvalue()
    if not path.exists() or path.read_bytes() != data:
        path.write_bytes(data)
