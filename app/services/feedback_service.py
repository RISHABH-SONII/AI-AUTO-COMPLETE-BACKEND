import json
from pathlib import Path

FILE = Path("feedback.json")


def save_feedback(input_text: str, suggestion: str):

    data = []

    if FILE.exists():
        data = json.loads(FILE.read_text())

    data.append({"input": input_text, "suggestion": suggestion})

    FILE.write_text(json.dumps(data, indent=4))
