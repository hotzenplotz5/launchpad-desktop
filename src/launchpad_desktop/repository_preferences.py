"""Local user-selected repository associations; never remote authority."""
from hashlib import sha256
import json
from urllib.parse import urlsplit


def association_key(launchpad_account, github_account, repository):
    values = [value.strip().casefold() for value in (launchpad_account, github_account, repository)]
    if not all(values):
        raise ValueError("Missing association identity")
    digest = sha256(json.dumps(values, ensure_ascii=True).encode("ascii")).hexdigest()
    return "repository_associations/v1/" + digest


def _valid_link(value):
    if not isinstance(value, str):
        return False
    try:
        parts = urlsplit(value)
        return (parts.scheme == "https" and parts.netloc == "api.launchpad.net"
                and parts.path.startswith("/devel/~") and "/+git/" in parts.path
                and bool(parts.path.split("/+git/", 1)[1])
                and not parts.query and not parts.fragment)
    except ValueError:
        return False


def read_association(settings, identity):
    value = settings.value(association_key(*identity), "", type=str)
    return value if _valid_link(value) else ""


def save_association(settings, identity, link):
    if not _valid_link(link):
        raise ValueError("Expected canonical public Launchpad Git repository link")
    settings.setValue(association_key(*identity), link)


def forget_association(settings, identity):
    settings.remove(association_key(*identity))
