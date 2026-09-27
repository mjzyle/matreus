import json

import pytest
from PIL import Image

from matreus.images import main, optimize_image, web_filename


def make_image(path, size=(2000, 1000), mode="RGB", color=(200, 30, 30)):
    Image.new(mode, size, color).save(path)
    return path


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("stoneshield-mountains.PNG", "stoneshield-mountains.jpg"),
        ("Castle Blackrose (v2).png", "castle-blackrose-v2.jpg"),
        ("  __weird--name__ .webp", "weird-name.jpg"),
        ("!!!.png", "image.jpg"),
    ],
)
def test_web_filename(name, expected):
    assert web_filename(name) == expected


def test_resizes_wide_image_and_keeps_aspect_ratio(tmp_path):
    source = make_image(tmp_path / "Wide Map.PNG", size=(3200, 1600))

    result = optimize_image(source)

    assert result.output == str(tmp_path / "wide-map.jpg")
    assert result.output_size == (1600, 800)
    with Image.open(result.output) as out:
        assert out.format == "JPEG"
        assert out.size == (1600, 800)


def test_never_enlarges_small_images(tmp_path):
    source = make_image(tmp_path / "small.png", size=(800, 600))

    result = optimize_image(source)

    assert result.output_size == (800, 600)


def test_leaves_source_untouched(tmp_path):
    source = make_image(tmp_path / "keep.png")
    before = source.read_bytes()

    optimize_image(source)

    assert source.read_bytes() == before


def test_flattens_transparency_onto_background(tmp_path):
    source = make_image(tmp_path / "clear.png", size=(10, 10), mode="RGBA", color=(0, 0, 0, 0))

    result = optimize_image(source, background="#f3e9d2")

    with Image.open(result.output) as out:
        r, g, b = out.getpixel((5, 5))
    assert (abs(r - 0xF3), abs(g - 0xE9), abs(b - 0xD2)) < (6, 6, 6)


def test_applies_exif_rotation(tmp_path):
    source = tmp_path / "phone.jpg"
    exif = Image.Exif()
    exif[0x0112] = 6  # Orientation: rotate 90 degrees clockwise
    Image.new("RGB", (400, 200)).save(source, exif=exif)

    result = optimize_image(source, tmp_path / "out")

    assert result.output_size == (200, 400)
    with Image.open(result.output) as out:
        assert not out.getexif()  # metadata stripped


def test_refuses_to_overwrite_without_flag(tmp_path):
    source = make_image(tmp_path / "art.png")
    optimize_image(source)

    with pytest.raises(FileExistsError):
        optimize_image(source)
    optimize_image(source, overwrite=True)


def test_refuses_to_overwrite_source(tmp_path):
    source = make_image(tmp_path / "already.jpg")

    with pytest.raises(ValueError):
        optimize_image(source)


def test_cli_json_output_and_errors(tmp_path, capsys):
    good = make_image(tmp_path / "Good One.png")
    missing = tmp_path / "missing.png"

    exit_code = main([str(good), str(missing), "-o", str(tmp_path / "web"), "--json"])

    report = json.loads(capsys.readouterr().out)
    assert exit_code == 1
    assert report["results"][0]["output"] == str(tmp_path / "web" / "good-one.jpg")
    assert report["errors"][0]["source"] == str(missing)
