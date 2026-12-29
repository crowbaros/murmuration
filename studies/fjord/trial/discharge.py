"""Estimate whole-machine drain from discharging Linux system batteries."""

import math
from pathlib import Path
from statistics import fmean


class Discharge:
    """Only observed watts leave this object. Keep device identities in memory."""

    def __init__(self, root=Path("/sys/class/power_supply")):
        self.root = root
        self.sources = None
        self.reason = None

    def read(self):
        if self.reason:
            return None
        try:
            sources = []
            watts = 0
            for device in sorted(self.root.iterdir()):
                if (device / "type").read_text().strip() != "Battery":
                    continue
                scope = device / "scope"
                if scope.exists() and scope.read_text().strip() != "System":
                    continue
                present = device / "present"
                if present.exists() and present.read_text().strip() == "0":
                    continue
                if (device / "status").read_text().strip() != "Discharging":
                    self.reason = "A system battery was not discharging throughout."
                    return None
                power = device / "power_now"
                if power.exists():
                    reading = abs(int(power.read_text())) / 1e6
                    method = "power"
                else:
                    current = abs(int((device / "current_now").read_text()))
                    voltage = int((device / "voltage_now").read_text())
                    reading = current * voltage / 1e12
                    method = "current × voltage"
                if not math.isfinite(reading) or reading <= 0:
                    self.reason = "Invalid discharge reading."
                    return None
                watts += reading
                sources.append((device, method))
        except (OSError, ValueError, OverflowError):
            self.reason = "A system battery reading was unavailable."
            return None
        if not sources:
            self.reason = "No system battery reported a discharge rate."
            return None
        if self.sources is not None and self.sources != sources:
            self.reason = "The batteries or their sensors changed."
            return None
        self.sources = sources
        return round(watts, 6)

    def summary(self, idle, active, warmup, seconds):
        if self.reason:
            return {"unavailable": self.reason}
        if not self.sources:
            return {"unavailable": "Missing discharge samples."}
        try:
            values = estimate(idle, active, warmup, seconds)
        except ValueError as problem:
            return {"unavailable": str(problem)}
        return {
            "methods": sorted(method for _, method in self.sources),
            "baseline_readings": idle,
            "visit_readings": active,
            **values,
        }


def estimate(idle, active, warmup, seconds):
    """Compute rates from the same raw samples at capture and during replay."""
    if (
        not idle
        or len(idle) != warmup
        or len(active) != warmup + seconds
        or seconds < 1
    ):
        raise ValueError("Missing discharge samples.")
    for series in (idle, active):
        if any(
            not i <= stamp < i + 1 or not math.isfinite(watts) or watts <= 0
            for i, (stamp, watts) in enumerate(series)
        ):
            raise ValueError("Late or invalid discharge reading.")
    baseline = fmean(watts for _, watts in idle)
    load = fmean(watts for _, watts in active[warmup:])
    return {
        "baseline_w": round(baseline, 4),
        "flight_w": round(load, 4),
        "extra_w": round(load - baseline, 4),
        "flight_wh": round(load * seconds / 3600, 5),
        "extra_wh": round((load - baseline) * seconds / 3600, 5),
    }


def battery_row(name, meta):
    """Keep whole-machine battery estimates separate from board power."""
    draw = meta["discharge"]
    try:
        methods = draw["methods"]
        values = estimate(
            draw["baseline_readings"],
            draw["visit_readings"],
            meta["warmup"],
            meta["seconds"],
        )
        if (
            meta["declared"]["power"] != "battery"
            or not methods
            or any(m not in ("power", "current × voltage") for m in methods)
            or any(draw[k] != v for k, v in values.items())
        ):
            raise ValueError()
    except (TypeError, ValueError, KeyError, OverflowError) as problem:
        raise ValueError("Inconsistent discharge readings") from problem
    return {"visit": name, "methods": " + ".join(methods), **values}
