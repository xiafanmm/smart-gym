import pytest

from models import Point
from services.geometry_utils import calculate_angle, get_midpoint, is_point_visible


def point(x: float, y: float, z: float = 0.0, visibility: float = 1.0) -> Point:
    return Point(x=x, y=y, z=z, visibility=visibility)


def test_calculate_angle_returns_right_angle_in_xy_plane():
    angle = calculate_angle(
        point(1.0, 0.0),
        point(0.0, 0.0),
        point(0.0, 1.0),
    )

    assert angle == pytest.approx(90.0)


def test_calculate_angle_returns_straight_line_angle():
    angle = calculate_angle(
        point(-1.0, 0.0),
        point(0.0, 0.0),
        point(1.0, 0.0),
    )

    assert angle == pytest.approx(180.0)


def test_calculate_angle_returns_zero_for_degenerate_vector():
    angle = calculate_angle(
        point(0.0, 0.0),
        point(0.0, 0.0),
        point(1.0, 0.0),
    )

    assert angle == 0.0


def test_calculate_angle_can_use_z_axis():
    angle = calculate_angle(
        point(0.0, 0.0, 1.0),
        point(0.0, 0.0, 0.0),
        point(0.0, 1.0, 0.0),
        use_z=True,
    )

    assert angle == pytest.approx(90.0)


def test_is_point_visible_uses_inclusive_threshold():
    assert is_point_visible(point(0.0, 0.0, visibility=0.6))
    assert not is_point_visible(point(0.0, 0.0, visibility=0.59))


def test_get_midpoint_averages_coordinates_and_keeps_lower_visibility():
    midpoint = get_midpoint(
        point(0.2, 0.4, 0.6, visibility=0.9),
        point(0.8, 0.6, 1.0, visibility=0.5),
    )

    assert midpoint.x == pytest.approx(0.5)
    assert midpoint.y == pytest.approx(0.5)
    assert midpoint.z == pytest.approx(0.8)
    assert midpoint.visibility == pytest.approx(0.5)
