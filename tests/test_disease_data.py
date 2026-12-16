from airbloom.disease_data import drop_duplicates, leaf_split


def rows_two_labels():
    rows = []
    for label in ("a", "b"):
        for leaf in range(50):
            rows += [(f"{label}{leaf}", label)] * (3 if leaf % 7 == 0 else 1)
    return rows


def test_leaf_split_no_leaf_on_both_sides():
    rows = [(f"L{i % 40}", "x") for i in range(100)]
    train, val = leaf_split(rows, 0.2, seed=42)
    assert train.isdisjoint(val)
    assert train | val == {f"L{i}" for i in range(40)}


def test_leaf_split_fraction_per_label():
    train, val = leaf_split(rows_two_labels(), 0.2, seed=42)
    for label in ("a", "b"):
        n = sum(1 for leaf in val if leaf.startswith(label))
        assert 9 <= n <= 11


def test_leaf_split_deterministic():
    assert leaf_split(rows_two_labels(), 0.2, seed=1) == leaf_split(rows_two_labels(), 0.2, seed=1)


def test_drop_duplicates_removes_calib_copies_of_test(tmp_path):
    def f(name, data):
        p = tmp_path / name
        p.write_bytes(data)
        return p
    test = [f("t1.jpg", b"same"), f("t2.jpg", b"other")]
    calib = [f("c1.jpg", b"same"), f("c2.jpg", b"unique")]
    assert drop_duplicates(calib, test) == [calib[1]]


def test_pv_leaf_id_matches_official_rules():
    from airbloom.disease_data import pv_leaf_id
    leaf_map = {"rs_early.b 7557": ["Potato___Early_blight:::115.0"],
                "mary_hl 1": ["Raspberry___healthy:::1.0", "Tomato___healthy:::9.0"]}
    assert pv_leaf_id("raw/color/Potato___Early_blight/ab-12___RS_Early.B 7557.JPG", leaf_map) \
        == "Potato___Early_blight:::115.0"
    assert pv_leaf_id("raw/color/Tomato___healthy/x___Mary_HL 1 copy.jpg", leaf_map) == "Tomato___healthy:::9.0"
    assert pv_leaf_id("raw/color/Tomato___healthy/x___Unknown 5.JPG", leaf_map) == "fallback_Unknown 5"
