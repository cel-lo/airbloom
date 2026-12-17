"""Filter kelayakan, skor berbobot yang bisa dijelaskan, dan baseline katalog."""
from dataclasses import dataclass

from airbloom.kb import LIGHTS, LOCATIONS, Plant
from airbloom.rec.criteria import Criteria

WEIGHTS = {"difficulty": 0.5, "heat": 0.3, "harvest": 0.2}
_DIFF_LIMIT = {"sedikit": 1, "sedang": 2, "banyak": 3, None: 2}  # kosong → 2: target pengguna orang awam
_DIFF_REASON = {1: "mudah dirawat", 2: "perawatannya sedang", 3: "perlu perhatian lebih"}
_GOAL_LABEL = {"pangan": "hanya tanaman pangan", "hias": "hanya tanaman hias"}


@dataclass(frozen=True)
class Scored:
    plant: Plant
    score: float
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class Recommendation:
    items: tuple[Scored, ...]
    limiting: tuple[str, ...]


def _filters(c: Criteria):
    """(nama syarat, uji) untuk setiap syarat yang aktif."""
    out = [(f"tempat: {LOCATIONS[c.location]}", lambda p: c.location in p.locations),
           (f"cahaya: {LIGHTS[c.light]}", lambda p: c.light in p.lights)]
    if c.goal in _GOAL_LABEL:
        out.append((f"tujuan: {_GOAL_LABEL[c.goal]}",
                    lambda p: (p.group == "hias") == (c.goal == "hias")))
    return out


def feasible(p: Plant, c: Criteria) -> bool:
    return all(test(p) for _, test in _filters(c))


def _score(p: Plant, c: Criteria) -> Scored:
    reasons = [f"cocok untuk {LOCATIONS[c.location].lower()}", f"cocok dengan cahaya {LIGHTS[c.light].lower()}"]
    limit, total = _DIFF_LIMIT[c.time], 0.0
    if p.difficulty is not None and p.difficulty <= limit + 1:
        total += WEIGHTS["difficulty"] * (1 if p.difficulty <= limit else 0.5)
        reasons.append(_DIFF_REASON[p.difficulty])
    if c.hot and p.heat_tolerance in ("high", "medium"):
        total += WEIGHTS["heat"] * (1 if p.heat_tolerance == "high" else 0.5)
        reasons.append("tahan panas" if p.heat_tolerance == "high" else "cukup tahan panas")
    if c.quick_harvest and p.days_to_harvest is not None and p.days_to_harvest <= 75:
        total += WEIGHTS["harvest"] * (1 if p.days_to_harvest <= 45 else 0.5)
        reasons.append(f"bisa dipanen sekitar {p.days_to_harvest} hari")
    return Scored(p, round(total, 4), tuple(reasons))


def _limiting(plants, c: Criteria) -> tuple[str, ...]:
    filters = _filters(c)
    binding = [name for i, (name, test) in enumerate(filters)
               if any(not test(p) and all(t(p) for j, (_, t) in enumerate(filters) if j != i) for p in plants)]
    return tuple(binding or [name for name, _ in filters])  # tak ada satu pun yang tunggal: gabungannya


def recommend(plants, c: Criteria, k: int = 5) -> Recommendation:
    scored = sorted((_score(p, c) for p in plants if feasible(p, c)),
                    key=lambda s: (-s.score, s.plant.local_name.casefold()))
    items = tuple(scored[:k])
    return Recommendation(items, _limiting(plants, c) if len(items) < k else ())


def baseline(plants, c: Criteria, k: int = 5) -> list[Plant]:
    return sorted((p for p in plants if feasible(p, c)), key=lambda p: p.local_name.casefold())[:k]
