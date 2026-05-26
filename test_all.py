from pathlib import Path
import unittest


def load_tests(loader: unittest.TestLoader, tests: unittest.TestSuite, pattern: str | None):  # noqa: D401
    root = Path(__file__).resolve().parent
    return loader.discover(
        start_dir=str(root / "source" / "tests"),
        top_level_dir=str(root / "source" / "tests"),
        pattern=pattern or "test*.py",
    )
