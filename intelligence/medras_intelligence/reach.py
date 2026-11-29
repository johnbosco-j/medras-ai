"""Distance, accessibility and bounded time-window planning on caller-owned data."""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Sequence

from .evidence import SourceRef


@dataclass(frozen=True)
class Location:
    latitude: float
    longitude: float

    def __post_init__(self) -> None:
        if not -90 <= self.latitude <= 90 or not -180 <= self.longitude <= 180:
            raise ValueError("coordinates outside latitude/longitude bounds")


@dataclass(frozen=True)
class Facility:
    id: str
    name: str
    location: Location
    verified_source: str
    services: frozenset[str] = frozenset()
    wheelchair_access: bool | None = None


@dataclass(frozen=True)
class NearbyFacility:
    facility: Facility
    straight_line_km: float


def distance_km(first: Location, second: Location) -> float:
    lat1, lat2 = map(math.radians, (first.latitude, second.latitude))
    lon_delta = math.radians(second.longitude - first.longitude)
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(lon_delta / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(min(1.0, max(0.0, h))))


def rank_healthcare_facilities(location: Location, facilities: Sequence[Facility], *,
                               require_services: frozenset[str] = frozenset(),
                               require_wheelchair: bool = False, limit: int = 5) -> tuple[NearbyFacility, ...]:
    if limit < 1:
        raise ValueError("limit must be positive")
    results = [NearbyFacility(facility, distance_km(location, facility.location))
               for facility in facilities if facility.verified_source.strip()
               and require_services.issubset(facility.services)
               and (not require_wheelchair or facility.wheelchair_access is True)]
    return tuple(sorted(results, key=lambda row: (row.straight_line_km, row.facility.id))[:limit])


@dataclass(frozen=True)
class Visit:
    id: str
    earliest: datetime
    latest: datetime
    duration_minutes: int


@dataclass(frozen=True)
class TravelStop:
    visit_id: str
    arrival: datetime
    appointment_start: datetime
    departure: datetime
    travel_minutes: int


@dataclass(frozen=True)
class RoutePlan:
    status: str
    stops: tuple[TravelStop, ...] = ()
    finished_at: datetime | None = None
    reason: str | None = None


def plan_appointments(visits: Sequence[Visit], available_from: datetime,
                      travel_minutes: Sequence[Sequence[int]]) -> RoutePlan:
    """Find the earliest feasible finish over up to 10 visits using a supplied duration matrix."""
    n = len(visits)
    if n > 10 or len({visit.id for visit in visits}) != n:
        raise ValueError("provide up to ten visits with unique IDs")
    if available_from.utcoffset() is None:
        raise ValueError("timezone-aware start required")
    if len(travel_minutes) != n + 1 or any(len(row) != n + 1 for row in travel_minutes):
        raise ValueError("matrix must include origin at index zero and one index per visit")
    if any(type(minutes) is not int or not 0 <= minutes <= 10080
           for row in travel_minutes for minutes in row):
        raise ValueError("travel times must be whole minutes in [0, 10080]")
    for visit in visits:
        if (visit.earliest.utcoffset() is None or visit.latest.utcoffset() is None
                or visit.earliest.astimezone(timezone.utc) > visit.latest.astimezone(timezone.utc)
                or type(visit.duration_minutes) is not int or not 0 <= visit.duration_minutes <= 10080):
            raise ValueError("invalid visit duration, window or timezone")

    # The earliest completion dominates later completions for the same visited set and last stop.
    windows = tuple((visit.earliest.astimezone(timezone.utc), visit.latest.astimezone(timezone.utc))
                    for visit in visits)
    origin_timezone = available_from.tzinfo
    states = {(0, 0): (available_from.astimezone(timezone.utc), ())}
    for mask in range(1 << n):
        for previous in range(n + 1):
            if (mask, previous) not in states:
                continue
            departure, stops = states[mask, previous]
            for index, visit in enumerate(visits, 1):
                bit = 1 << (index - 1)
                if mask & bit:
                    continue
                minutes = travel_minutes[previous][index]
                arrival = departure + timedelta(minutes=minutes)
                earliest, latest = windows[index - 1]
                start = max(arrival, earliest)
                if start > latest:
                    continue
                finish = start + timedelta(minutes=visit.duration_minutes)
                key = (mask | bit, index)
                if key not in states or finish < states[key][0]:
                    stop = TravelStop(visit.id, arrival.astimezone(origin_timezone), start.astimezone(origin_timezone),
                                      finish.astimezone(origin_timezone), minutes)
                    states[key] = (finish, stops + (stop,))
    complete = [value for (mask, _), value in states.items() if mask == (1 << n) - 1]
    if not complete:
        return RoutePlan("infeasible", reason="no_route_fits_supplied_visit_windows")
    finish, stops = min(complete, key=lambda row: (row[0], tuple(stop.visit_id for stop in row[1])))
    return RoutePlan("planned", stops, finish.astimezone(origin_timezone))


@dataclass(frozen=True)
class PassportField:
    label: str
    value: str
    source: SourceRef
    confirmed_at: datetime
    share_approved: bool


def prepare_emergency_information(patient_id: str, fields: Sequence[PassportField]) -> tuple[PassportField, ...]:
    if not patient_id.strip():
        raise ValueError("patient_id is required")
    return tuple(field for field in fields
                 if field.source.patient_id == patient_id and field.share_approved
                 and field.label.strip() and field.value.strip() and field.confirmed_at.utcoffset() is not None)
