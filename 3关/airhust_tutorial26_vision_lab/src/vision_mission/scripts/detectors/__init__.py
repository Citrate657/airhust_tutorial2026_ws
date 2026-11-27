"""Build a per-task detect(frame) callable returning a string or None."""

from importlib import import_module

_TASKS = {1: "color", 2: "qr", 3: "apriltag", 4: "ocr", 5: "logo"}


def create_detector(task, **options):
    if task not in _TASKS:
        raise ValueError(f"unknown task: {task}")
    module = import_module(f".{_TASKS[task]}", __name__)
    return module.create_detector(**options)
