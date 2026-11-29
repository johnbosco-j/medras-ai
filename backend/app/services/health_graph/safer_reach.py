"""
MEDRAS Reach — Healthcare accessibility & nearest facility spatial lookup.
Adapted from source_projects/safer-pals-main/backend/safer/algo/kdtree.py.
Uses pure Python + NumPy 2-D KDTree over synthetic/public sample clinic nodes.
Never claims live ambulance dispatch or real-time bed capacity.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import numpy as np

M_PER_DEG_LAT = 110_540.0


@dataclass
class _Node:
    idx: int
    axis: int
    left: Optional[_Node]
    right: Optional[_Node]


class KDTree:
    """Adapted directly from safer-pals-main/backend/safer/algo/kdtree.py."""

    def __init__(self, lonlat: np.ndarray, ref_lat: Optional[float] = None):
        lonlat = np.asarray(lonlat, dtype=float)
        self.ref_lat = float(np.mean(lonlat[:, 1])) if ref_lat is None else ref_lat
        self.kx = math.cos(math.radians(self.ref_lat)) * 111_320.0
        self.pts = np.column_stack([lonlat[:, 0] * self.kx, lonlat[:, 1] * M_PER_DEG_LAT])
        self.root = self._build(np.arange(len(self.pts)), 0)

    def _build(self, idx: np.ndarray, depth: int) -> Optional[_Node]:
        if idx.size == 0:
            return None
        axis = depth % 2
        order = idx[np.argsort(self.pts[idx, axis], kind="stable")]
        mid = order.size // 2
        return _Node(
            int(order[mid]),
            axis,
            self._build(order[:mid], depth + 1),
            self._build(order[mid + 1 :], depth + 1),
        )

    def _xy(self, lon: float, lat: float) -> tuple[float, float]:
        return lon * self.kx, lat * M_PER_DEG_LAT

    def within(self, lon: float, lat: float, radius_m: float) -> List[int]:
        q = self._xy(lon, lat)
        out: List[int] = []

        def visit(node: Optional[_Node]) -> None:
            if node is None:
                return
            p = self.pts[node.idx]
            if math.hypot(p[0] - q[0], p[1] - q[1]) <= radius_m:
                out.append(node.idx)
            diff = q[node.axis] - p[node.axis]
            if diff - radius_m <= 0:
                visit(node.left)
            if diff + radius_m >= 0:
                visit(node.right)

        visit(self.root)
        return sorted(out)

    def nearest_k(self, lon: float, lat: float, k: int = 3) -> List[tuple[int, float]]:
        q = self._xy(lon, lat)
        dists = [
            (i, round(math.hypot(self.pts[i][0] - q[0], self.pts[i][1] - q[1]), 1))
            for i in range(len(self.pts))
        ]
        dists.sort(key=lambda x: x[1])
        return dists[:k]


# Sample Chennai-area synthetic accessibility directory (labelled clearly as sample directory)
SAMPLE_FACILITIES: List[Dict[str, Any]] = [
    {
        "id": "fac-01",
        "name": "Sample Primary Health Centre — Mylapore",
        "type": "Primary Care",
        "languages": ["Tamil", "English"],
        "wheelchair_accessible": True,
        "lat": 13.0339,
        "lon": 80.2619,
        "emergency_number": "108",
    },
    {
        "id": "fac-02",
        "name": "Sample Government General Care Unit — Egmore",
        "type": "Emergency & General",
        "languages": ["Tamil", "English", "Hindi"],
        "wheelchair_accessible": True,
        "lat": 13.0732,
        "lon": 80.2609,
        "emergency_number": "108",
    },
    {
        "id": "fac-03",
        "name": "Sample Community Diagnostic Clinic — Adyar",
        "type": "Diagnostics & Lab",
        "languages": ["Tamil", "English"],
        "wheelchair_accessible": True,
        "lat": 13.0012,
        "lon": 80.2565,
        "emergency_number": "108",
    },
    {
        "id": "fac-04",
        "name": "Sample Rural Outreach Clinic — Tambaram",
        "type": "Community Clinic",
        "languages": ["Tamil", "English"],
        "wheelchair_accessible": False,
        "lat": 12.9249,
        "lon": 80.1000,
        "emergency_number": "108",
    },
]

_TREE = KDTree(np.array([[f["lon"], f["lat"]] for f in SAMPLE_FACILITIES]))


def find_nearest_facilities(lat: float = 13.04, lon: float = 80.25, limit: int = 4) -> Dict[str, Any]:
    nearest = _TREE.nearest_k(lon=lon, lat=lat, k=min(limit, len(SAMPLE_FACILITIES)))
    results = []
    for idx, dist_m in nearest:
        fac = dict(SAMPLE_FACILITIES[idx])
        fac["distance_km"] = round(dist_m / 1000.0, 2)
        results.append(fac)
    return {
        "query": {"lat": lat, "lon": lon},
        "facilities": results,
        "notice": (
            "Sample healthcare accessibility directory using SAFER KDTree spatial lookup. "
            "Does not represent live bed availability or dispatch ambulances — dial 108/112 in emergencies."
        ),
    }
