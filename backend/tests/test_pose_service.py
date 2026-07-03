import pytest

from models import Point
from services.pose_service import _apply_ema


def point(x: float, y: float, visibility: float) -> Point:
    return Point(x=x, y=y, z=0.0, visibility=visibility)


def test_apply_ema_freezes_low_confidence_coordinates_but_keeps_low_visibility():
    smoothed = {"left_wrist": point(0.40, 0.50, visibility=0.95)}
    current = {"left_wrist": point(0.90, 1.20, visibility=0.20)}

    result = _apply_ema(smoothed, current, alpha=0.4)

    assert result["left_wrist"].x == pytest.approx(0.40)
    assert result["left_wrist"].y == pytest.approx(0.50)
    assert result["left_wrist"].visibility == pytest.approx(0.20)
