"""Detect observed build transitions without polling or retaining history."""
from dataclasses import dataclass


ACTIVE = frozenset(("Needs building", "Currently building", "Gathering build output",
                    "Uploading build", "Dependency wait"))
SUCCESS = "Successfully built"
FAILURES = frozenset(("Failed to build", "Failed to upload", "Chroot problem"))


@dataclass(frozen=True)
class BuildNotice:
    succeeded: int = 0
    failed: int = 0


class BuildNoticeTracker:
    def __init__(self):
        self.reset()

    def reset(self):
        self.context = None
        self.states = {}

    def observe(self, context, rows):
        states, duplicates = {}, set()
        for row in rows:
            index = {"binary": 4, "recipe": 3}.get(row.build_kind)
            if not row.build_link or index is None or len(row.cells) <= index:
                continue
            key = (row.build_kind, row.build_link)
            if key in states:
                duplicates.add(key)
            states[key] = row.cells[index]
        for key in duplicates:
            states.pop(key, None)
        succeeded = failed = 0
        if context == self.context:
            for key, state in states.items():
                if self.states.get(key) in ACTIVE:
                    succeeded += state == SUCCESS
                    failed += state in FAILURES
        self.context, self.states = context, states
        return BuildNotice(succeeded, failed)
