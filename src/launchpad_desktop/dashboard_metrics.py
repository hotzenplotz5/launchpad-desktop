"""Structured Launchpad counters and presentation preferences without Qt."""
from dataclasses import dataclass


COUNTERS = (
    ("total", "Gesamt", "Alle vom Server gezählten Binär-Builds."),
    ("pending", "Wartend / laufend", "Pending-Zähler laut Launchpad; kein exakter Queue- oder Laufstatus."),
    ("failed", "Fehler / Abhängigkeiten", "Failed-Zähler laut Launchpad, einschließlich zugehöriger Fehlerzustände."),
    ("succeeded", "Erfolgreich", "Erfolgreiche Binär-Builds, nicht automatisch veröffentlichte Pakete."),
    ("superseded", "Überholt", "Superseded-Zähler laut Launchpad."),
)
THEMES = (("system", "System"), ("light", "Hell"), ("dark", "Dunkel"))


def theme_preference(value):
    return value if value in tuple(key for key, _ in THEMES) else "system"


@dataclass(frozen=True)
class DashboardMetrics:
    ppa: str
    values: tuple[int | None, ...]
    observed_at: str
    current: bool = False

    @classmethod
    def from_counters(cls, ppa, counters, observed_at):
        def count(key):
            value = counters.get(key)
            return value if type(value) is int and value >= 0 else None
        return cls(ppa, tuple(count(key) for key, _, _ in COUNTERS), observed_at)

    def summary(self):
        return " · ".join(f"{label}: {value if value is not None else 'unbekannt'}"
                          for (_, label, _), value in zip(COUNTERS, self.values)) + " · Stand " + self.observed_at

    def display_values(self):
        return tuple(str(value) if value is not None else "—" for value in self.values)
