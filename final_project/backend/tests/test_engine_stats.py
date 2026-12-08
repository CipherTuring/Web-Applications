import pytest

from app.engine.stats import mad, median, robust_z, theil_sen_slope


def test_median_odd_and_even():
    assert median([3, 1, 2]) == 2
    assert median([4, 1, 3, 2]) == 2.5


def test_median_empty_raises():
    with pytest.raises(ValueError):
        median([])


def test_mad_is_robust_to_outlier():
    assert mad([1, 2, 3, 4, 100]) == 1


def test_robust_z_formula():
    assert robust_z(9, 7, 1) == pytest.approx(0.6745 * 2)
    assert robust_z(5, 7, 1) == pytest.approx(-0.6745 * 2)


def test_robust_z_mad_floor_avoids_division_by_zero():
    assert robust_z(8, 7, 0, floor=0.5) == pytest.approx(0.6745 * 2)


def test_theil_sen_ignores_single_outlier():
    xs = list(range(10))
    ys = [2 * x + 1 for x in xs]
    ys[5] = 100
    assert theil_sen_slope(xs, ys) == pytest.approx(2)


def test_theil_sen_flat():
    assert theil_sen_slope([0, 1, 2], [5, 5, 5]) == 0
