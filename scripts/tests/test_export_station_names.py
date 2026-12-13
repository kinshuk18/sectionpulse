from scripts.export_station_names import build, tidy


def test_title_case_and_first_entry_wins():
    rows = [
        {"station_name": "kgp", "station_full_name": "KHARAGPUR JN"},
        {"station_name": "KGP", "station_full_name": "SOMETHING ELSE"},
        {"station_name": "", "station_full_name": "NO CODE"},
        {"station_name": "XYZ", "station_full_name": ""},
    ]
    assert build(rows) == {"KGP": "Kharagpur Jn"}
    assert tidy("  ambika   bhawani HALT ") == "Ambika Bhawani Halt"
