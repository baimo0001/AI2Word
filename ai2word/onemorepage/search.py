"""Bounded, discrete search. Every observed page count comes from a renderer."""
from __future__ import annotations

from itertools import product
import math

from .. import ExportError
from .layout import SCALE

# Label, min, max, number of editable steps per unit.
PARAMETERS = {"line": ("行距", 1, 3, 100), "before": ("段前", 0, 72, 20),
              "after": ("段后", 0, 72, 20), "margin": ("页边距", 0.8, 5, 100),
              "size": ("正文字号", 8, 26, 2)}
BUDGET = 24


def validate(ranges):
    if not isinstance(ranges, dict) or ranges.keys() - PARAMETERS.keys():
        raise ExportError("请检查允许调整的参数名称。")
    for key, pair in ranges.items():
        name, lower, upper, steps = PARAMETERS[key]
        if not isinstance(pair, (list, tuple)) or len(pair) != 2 or not all(
                type(n) in (float, int) and lower <= n <= upper for n in pair) or pair[0] > pair[1]:
            raise ExportError(f"{name}的下限和上限须在 {lower} 到 {upper} 之间，下限不能大于上限。")
        if any(abs(n * steps - round(n * steps)) > 1e-6 for n in pair):
            raise ExportError(f"{name}请按 {1 / steps:g} 为单位设置。")


def suggestions(values, grow=False):
    """Start near the source and leave the font locked by default."""
    ranges, enabled = {}, {}
    for key, originals in values.items():
        if not originals:
            continue
        _, lower, upper, steps = PARAMETERS[key]
        numbers = []
        for v in originals - {None}:
            raw = v / SCALE[key]
            rounded = round(raw * steps) / steps
            # Avoid displaying 3.01 cm for an exact Word representation of 3 cm.
            numbers.append(rounded if round(rounded * SCALE[key]) == v else raw)
        if not numbers:
            numbers = [12]
        low, high = min(numbers), max(numbers)
        compatible = lower <= low and high <= upper
        delta = {"line": 0.25, "margin": 0.3, "size": 1, "before": 4, "after": 6}[key]
        if grow:
            high += delta
        else:
            low = 0 if key in ("before", "after") else max(
                min(low, 1.5) if key == "margin" else lower, low - delta)
        lo = math.floor(low * steps + 1e-7) / steps
        hi = math.ceil(high * steps - 1e-7) / steps
        ranges[key] = (max(lower, min(upper, lo)), min(upper, max(lower, hi)))
        if key != "size" and compatible and ranges[key][0] < ranges[key][1]:
            enabled[key] = ranges[key]
    return ranges, enabled


def search(values, ranges, pages, target, measure):
    """Clamp to the input box, then spend paragraph spacing, margins and font in order.

    Each coordinate is an integer in UI units. A single coordinate applies a cap
    (or floor) to each individual value, retaining smaller (larger) values in mixed
    documents. Probe the transition by bisection, then try releasing constraints.
    """
    bounds = {}
    for key, (lo, hi) in ranges.items():
        steps = PARAMETERS[key][-1]
        bounds[key] = round(lo * steps), round(hi * steps)
    shrink = pages >= target

    def native(key, t):
        return round(t * SCALE[key] / PARAMETERS[key][-1])

    def plan_for(point, fixed=False):
        plan = {}
        for key, (lo, hi) in bounds.items():
            if key in point:
                if fixed:
                    lo = hi = point[key]
                elif shrink:
                    hi = point[key]
                else:
                    lo = point[key]
            low, high = native(key, lo), native(key, hi)
            for old in values[key]:
                size = old if old is not None else (high if shrink else low)
                new = max(low, min(high, size))
                if new != old:
                    plan.setdefault(key, {})[old] = new
        return plan

    cache = {(): pages}

    def test(point, fixed=False):
        plan = plan_for(point, fixed)
        signature = tuple((key, tuple(changes.items())) for key, changes in plan.items())
        if signature not in cache:
            if len(cache) > BUDGET:
                return None
            cache[signature] = measure(plan)
        return cache[signature]

    initial = test({})
    if initial == target:
        return plan_for({})
    shrink = initial > target
    start, end = {}, {}
    for key, (lo, hi) in bounds.items():
        steps = PARAMETERS[key][-1]
        nums = [v * steps / SCALE[key] for v in values[key] if v is not None]
        if len(nums) != len(values[key]):
            nums.append(hi if shrink else lo)
        if nums:
            near = math.ceil(max(nums)) if shrink else math.floor(min(nums))
            start[key] = min(hi, max(lo, near))
            end[key] = lo if shrink else hi

    def crossed(count):
        return count <= target if shrink else count >= target

    def sweep(point, group):
        """Keep the last point on the original side if a discrete step skips the target."""
        steps = max((abs(end[k] - start[k]) for k in group), default=0)
        if not steps:
            return point, False

        def at(n):
            return {**point, **{k: round(start[k] + (end[k] - start[k]) * n / steps)
                                for k in group}}

        count = test(at(steps))
        if count is None:
            return point, False
        if not crossed(count):
            return at(steps), False
        lo, hi = 0, steps
        while hi - lo > 1:
            mid = (lo + hi) // 2
            observed = test(at(mid))
            if observed is None:
                break
            if crossed(observed):
                hi, count = mid, observed
            else:
                lo = mid
        if count == target:
            return at(hi), True
        return at(lo), False

    point = {}
    for group in (("line", "after", "before"), ("margin",), ("size",)):
        point, hit = sweep(point, [k for k in group if k in start])
        if hit:
            # Restore any unnecessary changes, preferring the original typography.
            for key in ("size", "margin", "line", "before", "after"):
                if key in point:
                    reduced = {k: v for k, v in point.items() if k != key}
                    if test(reduced) == target:
                        point = reduced
            return plan_for(point)

    # A layout can reflow non-monotonically around tables and section breaks.
    # Enumerate small boxes, otherwise probe independent axes and mixed corners.
    small = math.prod(hi - lo + 1 for lo, hi in bounds.values()) <= BUDGET
    if small:
        axes = [range(lo, hi + 1) for lo, hi in bounds.values()]
    else:
        axes = [(start[k], end[k]) for k in start]
        for key in start:
            point, hit = sweep({}, [key])
            if hit:
                return plan_for(point)
    for coords in product(*axes):
        point = dict(zip(start, coords))
        if test(point, fixed=small) == target:
            return plan_for(point, fixed=small)
    return None
