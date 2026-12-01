import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "experiments"))

from seed_demo_data import create_demo  # noqa: E402


def test_demo_is_the_same_every_time(tmp_path):
    """The demo has fixed dates, so it gives the same results on any day."""
    first = create_demo(tmp_path / "a.db", n_days=30)
    second = create_demo(tmp_path / "b.db", n_days=30)
    assert first == second
