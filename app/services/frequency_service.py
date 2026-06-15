import json
from pathlib import Path

FILE_PATH = Path("app/data/user_dictionary.json")

_cached_frequency_data = None

def load_frequency():
    global _cached_frequency_data
    if _cached_frequency_data is not None:
        return _cached_frequency_data

    if not FILE_PATH.exists():
        _cached_frequency_data = {}
        return _cached_frequency_data

    try:
        with open(FILE_PATH, "r") as file:
            _cached_frequency_data = json.load(file)
    except Exception:
        _cached_frequency_data = {}
    return _cached_frequency_data


def save_frequency(data):
    global _cached_frequency_data
    _cached_frequency_data = data
    FILE_PATH.parent.mkdir(exist_ok=True)
    with open(FILE_PATH, "w") as file:
        json.dump(data, file, indent=4)


def increase_frequency(text: str):
    data = load_frequency()
    text = text.lower().strip()
    if text in data:
        data[text] += 1
    else:
        data[text] = 1
    save_frequency(data)


def get_frequency(text: str):
    data = load_frequency()
    return data.get(text.lower().strip(), 0)
