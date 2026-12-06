"""Frozen executable entry point; retain the normal application composition root."""
from launchpad_desktop.__main__ import main


if __name__ == "__main__":
    raise SystemExit(main())
