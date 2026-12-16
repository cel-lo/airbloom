import io
from datetime import date, timedelta

import pytest
from PIL import Image

from airbloom.garden import MAX_PHOTO_BYTES, GardenError, GardenStore

START = date(2026, 12, 1)
TODAY = date(2026, 12, 16)


def png_bytes(size=(50, 40)):
    buf = io.BytesIO()
    Image.new("RGB", size, (30, 140, 60)).save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture
def store(tmp_path):
    return GardenStore(tmp_path)


@pytest.fixture
def gp(store):
    return store.add_plant("cabai-rawit", "Cabe teras", START)


def photo_files(store_root):
    return list((store_root / "photos").iterdir())


def test_add_and_list_plant(store, gp):
    [plant] = store.list_plants()
    assert (plant.id, plant.plant_id, plant.nickname, plant.started_on) == (gp, "cabai-rawit", "Cabe teras", START)
    assert store.get_plant(gp) == plant
    assert store.get_plant(999) is None


def test_add_plant_rejects_blank_nickname(store):
    with pytest.raises(GardenError):
        store.add_plant("cabai-rawit", "   ", START)


def test_add_entry_with_photo_saves_jpeg(store, gp, tmp_path):
    store.add_entry(gp, "foto", TODAY, "daun baru", photo=png_bytes(), today=TODAY)
    [entry] = store.entries(gp)
    assert entry.photo_path.startswith("photos/") and entry.photo_path.endswith(".jpg")
    with Image.open(tmp_path / entry.photo_path) as img:
        assert img.format == "JPEG"


def test_large_photo_is_downscaled(store, gp, tmp_path):
    store.add_entry(gp, "foto", TODAY, photo=png_bytes((3000, 1500)), today=TODAY)
    with Image.open(tmp_path / store.entries(gp)[0].photo_path) as img:
        assert max(img.size) == 1280


def test_add_entry_rejects_non_image(store, gp, tmp_path):
    with pytest.raises(GardenError):
        store.add_entry(gp, "foto", TODAY, photo=b"bukan gambar", today=TODAY)
    assert store.entries(gp) == [] and photo_files(tmp_path) == []


def test_add_entry_rejects_oversized_photo(store, gp):
    with pytest.raises(GardenError):
        store.add_entry(gp, "foto", TODAY, photo=b"x" * (MAX_PHOTO_BYTES + 1), today=TODAY)


def test_add_entry_rejects_future_date(store, gp):
    with pytest.raises(GardenError):
        store.add_entry(gp, "siram", TODAY + timedelta(days=1), today=TODAY)


def test_add_entry_rejects_before_start(store, gp):
    with pytest.raises(GardenError):
        store.add_entry(gp, "siram", START - timedelta(days=1), today=TODAY)


def test_add_entry_rejects_unknown_kind(store, gp):
    with pytest.raises(GardenError):
        store.add_entry(gp, "menari", TODAY, today=TODAY)


def test_add_entry_rejects_unknown_plant(store):
    with pytest.raises(GardenError):
        store.add_entry(42, "siram", TODAY, today=TODAY)


def test_entries_newest_first(store, gp):
    a = store.add_entry(gp, "siram", date(2026, 12, 10), today=TODAY)
    b = store.add_entry(gp, "pupuk", date(2026, 12, 12), today=TODAY)
    c = store.add_entry(gp, "catatan", date(2026, 12, 12), "tunas", today=TODAY)
    assert [e.id for e in store.entries(gp)] == [c, b, a]


def test_remove_plant_deletes_entries_and_photos(store, gp, tmp_path):
    store.add_entry(gp, "foto", TODAY, photo=png_bytes(), today=TODAY)
    store.add_entry(gp, "siram", TODAY, today=TODAY)
    store.remove_plant(gp)
    assert store.list_plants() == [] and store.entries(gp) == [] and photo_files(tmp_path) == []


def test_data_persists_across_instances(store, gp, tmp_path):
    store.add_entry(gp, "siram", TODAY, today=TODAY)
    again = GardenStore(tmp_path)
    assert [p.id for p in again.list_plants()] == [gp]
    assert len(again.entries(gp)) == 1


def image_bytes(mode, size, fmt="PNG", exif=None):
    buf = io.BytesIO()
    kwargs = {"exif": exif} if exif is not None else {}
    Image.new(mode, size).save(buf, fmt, **kwargs)
    return buf.getvalue()


def test_add_entry_rejects_decompression_bomb(store, gp, tmp_path):
    with pytest.raises(GardenError):
        store.add_entry(gp, "foto", TODAY, photo=image_bytes("1", (20000, 20000)), today=TODAY)
    assert store.entries(gp) == [] and photo_files(tmp_path) == []


def test_add_entry_rejects_huge_dimensions_below_bomb_limit(store, gp):
    with pytest.raises(GardenError):
        store.add_entry(gp, "foto", TODAY, photo=image_bytes("1", (11000, 11000)), today=TODAY)


def test_photo_exif_orientation_is_applied(store, gp, tmp_path):
    exif = Image.Exif()
    exif[0x0112] = 6  # rotate 90° clockwise when displayed
    store.add_entry(gp, "foto", TODAY, photo=image_bytes("RGB", (40, 20), "JPEG", exif), today=TODAY)
    with Image.open(tmp_path / store.entries(gp)[0].photo_path) as img:
        assert img.size == (20, 40)
