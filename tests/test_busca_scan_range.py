"""The niche region's Scan range always passes through the champion (`core/busca/scan_range.py`)."""
import pytest

from core.busca.scan_range import scan_range


@pytest.mark.parametrize(("values", "step", "champion", "expected"), [
    ([3, 5, 7], 1, 5, (3, 7)),
    ([0.75, 1.5, 2.5], 0.5, 1.5, (1.0, 2.5)),     # 0.75 is off the 1.5 grid
    ([30, 34, 38], 50, 34, (34, 34)),             # step wider than the range
    ([10, 25, 41], 10, 25, (15, 35)),             # narrowed: never past the members
    ([1.5], 0.25, 1.5, (1.5, 1.5)),
    ([1.3, 1.5, 1.7], 0.1, 1.5, (1.3, 1.7)),
])
def test_grid_always_passes_through_the_champion(values, step, champion, expected):
    r = scan_range(values, step, champion)
    assert (r["de"], r["ate"]) == pytest.approx(expected)
    k = (champion - r["de"]) / step
    assert k == pytest.approx(round(k))
    assert r["on"] == (expected[1] > expected[0])


def test_int_fields_stay_int():
    r = scan_range([3, 4, 7], 2, 5)
    assert (r["de"], r["ate"]) == (3, 7) and isinstance(r["de"], int)
