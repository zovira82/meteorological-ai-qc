import json
from dataclasses import asdict, dataclass

from .paths import project_path


@dataclass(frozen=True)
class QCConfig:
    history_hours: float = 12
    max_gap_hours: float = 3
    neighbor_age_minutes: float = 90
    neighbor_radius_km: float = 150
    neighbor_elevation_m: float = 400
    min_neighbors: int = 2
    temp_rate_c_per_hour: float = 6
    temp_neighbor_c: float = 6
    flat_hours: float = 5
    flat_tolerance_c: float = 0.05
    temp_min_c: float = -90
    temp_max_c: float = 60
    dewpoint_min_c: float = -100
    dewpoint_max_c: float = 60
    wind_max_ms: float = 100
    pressure_min_hpa: float = 850
    pressure_max_hpa: float = 1100
    precip_max_mm: float = 500
    heat_c: float = 35
    cold_c: float = -15
    extreme_wind_ms: float = 17.2
    extreme_precip_mm: float = 20
    seed: int = 20261014
    trees: int = 80
    contamination: float = 0.03
    max_rows: int = 20000

    def __post_init__(self):
        positive = ("history_hours", "max_gap_hours", "neighbor_age_minutes", "neighbor_radius_km",
                    "neighbor_elevation_m", "min_neighbors", "flat_hours", "trees", "max_rows",
                    "temp_rate_c_per_hour", "temp_neighbor_c", "flat_tolerance_c",
                    "wind_max_ms", "precip_max_mm", "extreme_wind_ms", "extreme_precip_mm")
        for key in positive:
            if not isinstance(getattr(self, key), (int, float)) or not 0 < getattr(self, key) < float("inf"):
                raise ValueError(f"配置 {key} 必须是有限正数")
        for key in ("trees", "max_rows", "min_neighbors", "seed"):
            if not isinstance(getattr(self, key), int):
                raise TypeError(f"配置 {key} 必须是整数")
        if not 0 <= self.seed <= 2**32-1 or self.trees > 512 or self.max_rows > 20000:
            raise ValueError("seed 必须为 32 位非负整数；trees≤512，max_rows≤20000")
        if not 0 < self.contamination <= 0.5:
            raise ValueError("contamination 必须在 (0, 0.5] 内")
        for lo, hi in ((self.temp_min_c, self.temp_max_c), (self.dewpoint_min_c, self.dewpoint_max_c),
                       (self.pressure_min_hpa, self.pressure_max_hpa), (self.cold_c, self.heat_c)):
            if not float("-inf") < lo < hi < float("inf"):
                raise ValueError("配置上下界必须有限且有序")

    def to_dict(self):
        return asdict(self)


def load_config(path=None) -> QCConfig:
    if path is None:
        return QCConfig()
    return QCConfig(**json.loads(project_path(path).read_text(encoding="utf-8")))

