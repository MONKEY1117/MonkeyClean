"""Immutable processing parameters and slider metadata."""

from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType


class Mode(StrEnum):
    ADAPTIVE = "adaptive"
    GLOBAL = "global"
    SHADOW = "shadow"
    FAINT = "faint"


BLACK = (0, 0, 0)
DARK_GRAY = (64, 64, 64)


@dataclass(frozen=True, slots=True)
class Slider:
    low: int
    high: int
    modes: tuple[Mode, ...] = tuple(Mode)


SLIDERS = MappingProxyType(
    {
        "filter_level": Slider(0, 100),
        "radius_percent": Slider(50, 250, (Mode.ADAPTIVE, Mode.SHADOW, Mode.FAINT)),
        "shadow_percent": Slider(0, 100, (Mode.SHADOW,)),
        "threshold": Slider(32, 255, (Mode.GLOBAL,)),
        "transition": Slider(1, 255, (Mode.GLOBAL,)),
        "density": Slider(0, 200),
        "thickness": Slider(-3, 3),
        "softness": Slider(0, 100),
    }
)


@dataclass(frozen=True, slots=True)
class Settings:
    mode: Mode = Mode.ADAPTIVE
    filter_level: int = 30
    radius_percent: int = 100
    shadow_percent: int = 100
    threshold: int = 250
    transition: int = 180
    density: int = 100
    thickness: int = 0
    softness: int = 0
    keep_color: bool = True
    color: tuple[int, int, int] = BLACK

    def __post_init__(self) -> None:
        if not isinstance(self.mode, Mode) or type(self.keep_color) is not bool:
            raise ValueError("Expected Mode and a boolean keep_color")
        for name, slider in SLIDERS.items():
            value = getattr(self, name)
            if type(value) is not int or not slider.low <= value <= slider.high:
                raise ValueError(f"{name} must be an integer in [{slider.low}, {slider.high}]")
        if (
            not isinstance(self.color, tuple)
            or len(self.color) != 3
            or any(type(v) is not int or not 0 <= v <= 255 for v in self.color)
        ):
            raise ValueError("Expected an RGB tuple of three integers in [0, 255]")

    def active_fields(self) -> frozenset[str]:
        keys = {key for key, slider in SLIDERS.items() if self.mode in slider.modes}
        return frozenset(keys | {"mode", "keep_color"} | (set() if self.keep_color else {"color"}))

    def reset(self) -> "Settings":
        return Settings()
