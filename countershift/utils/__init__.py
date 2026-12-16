"""Small helpers with no dependencies on game state."""

from countershift.utils.geometry import (
    angle_between,
    clamp,
    clamp_vec,
    ease_out_quad,
    lerp,
    normalize,
)

__all__ = ["angle_between", "clamp", "clamp_vec", "ease_out_quad", "lerp", "normalize"]
