"""Read exact source publication relationships, never infer recipe provenance."""
from dataclasses import dataclass, replace
from collections import OrderedDict
from threading import Lock
from urllib.parse import urlsplit
from urllib.request import urlopen
from time import monotonic
import gzip
import io
import re
import tarfile

from .build_management import FailedBuild, FAILED_BUILD_STATES, failed_build_reference
from .launchpad import (BUILD_HEADERS, Cancelled, DetailRow, RecipeChanged,
                        _api_link, _page, _tail, _text, binary_build_row, public_session)


def publication_chain(account, target, kind, offset, cancelled):
    ppa, selected, _ = target
    if cancelled.is_set():
        raise Cancelled()
    lp = public_session()
    archive = lp.people[account].getPPAByName(name=ppa)
    record = lp.load(_api_link(selected.link))
    if (record.self_link != selected.link or record.archive_link != archive.self_link
            or (record.source_package_name, record.source_package_version,
                _tail(record.distro_series_link), record.pocket) !=
            (selected.name, selected.version, selected.series, selected.pocket)):
        raise RecipeChanged()
    if cancelled.is_set():
        raise Cancelled()
    title = f"{selected.name} · {selected.version} · {kind}"
    summary = (f"Quellpublikation: {ppa} / {selected.series} / {selected.pocket} · {record.status}\n"
               f"{record.self_link}\n"
               "Direkte Launchpad-Publikationsreferenz; kein Nachweis eines bestimmten Recipe-Builds.")
    if kind == "Binär-Builds":
        page = _page(record.getBuilds(), offset, cancelled,
                     lambda build: binary_build_row(build, _tail(build.archive_link)), title,
                     BUILD_HEADERS[:-1] + ("Build-Archiv",))
    elif kind == "Binärpublikationen":
        def row(binary):
            return DetailRow((_text(binary.binary_package_name), _text(binary.binary_package_version),
                              _tail(binary.distro_arch_series_link), _text(binary.status),
                              _text(binary.source_package_name), _text(binary.source_package_version),
                              _text(binary.build_link), _text(binary.self_link)))
        page = _page(record.getPublishedBinaries(active_binaries_only=False), offset, cancelled,
                     row, title, ("Binärpaket", "Version", "Architektur", "Publikationsstatus",
                                  "Quellpaket", "Quellversion", "Erzeugender Build (API)", "Publikation (API)"))
    else:
        raise ValueError("Unknown publication view")
    return replace(page, summary=summary)


# git-build-recipe writes the resolved base commit into the Debian source
# package itself (debian/git-build-recipe.manifest). This is stronger evidence
# than a recipe build timestamp or the mutable current import ref.
_SOURCE_LIMIT = 12 * 1024 * 1024
_EXPANDED_LIMIT = 64 * 1024 * 1024
_MANIFEST_LIMIT = 64 * 1024
_manifest_cache = OrderedDict()
_manifest_lock = Lock()
_SOURCE_HOSTS = {"launchpad.net", "api.launchpad.net", "launchpadlibrarian.net",
                 "ppa.launchpadcontent.net", "ppa.launchpad.net"}


@dataclass(frozen=True)
class PublishedSourceEvidence:
    sha: str = ""
    version: str = ""
    state: str = "unknown"
    note: str = ""
    failed_builds: tuple[FailedBuild, ...] = ()
    source_link: str = ""
    source_name: str = ""
    binary_publication_state: str = ""
    binary_publication_note: str = ""


def _source_check(cancelled):
    if cancelled.is_set():
        raise Cancelled()


def _source_url(url):
    parts = urlsplit(url)
    return (parts.scheme == "https" and parts.hostname in _SOURCE_HOSTS
            and not parts.username and not parts.password and parts.port in (None, 443))


def _manifest_sha(text, aliases):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines or not re.match(r"^# git-build-recipe format [0-9.]+(?:\s|$)", lines[0]):
        return ""
    root = next((line for line in lines[1:] if not line.startswith("#")), "")
    fields = root.split()
    if len(fields) != 2 or fields[0] not in aliases:
        return ""
    match = re.fullmatch(r"git-commit:([0-9a-fA-F]{40})", fields[1])
    return match.group(1).lower() if match else ""


def _expanded_source(data):
    # No extraction to disk and no execution. Bound both compressed and
    # expanded data, including archives with hostile compression ratios.
    if len(data) > _SOURCE_LIMIT:
        return b""
    if data.startswith(b"\x1f\x8b"):
        decoder = gzip.GzipFile(fileobj=io.BytesIO(data))
    elif data.startswith(b"\xfd7zXZ\x00"):
        import lzma
        decoder = lzma.LZMAFile(io.BytesIO(data))
    elif data.startswith(b"BZh"):
        import bz2
        decoder = bz2.BZ2File(io.BytesIO(data))
    else:
        return b""
    with decoder:
        expanded = decoder.read(_EXPANDED_LIMIT + 1)
    return expanded if len(expanded) <= _EXPANDED_LIMIT else b""


def _archive_manifest(data, aliases, cancelled):
    expanded = _expanded_source(data)
    if not expanded:
        return ""
    matches = []
    with tarfile.open(fileobj=io.BytesIO(expanded), mode="r:") as archive:
        for member in archive:
            _source_check(cancelled)
            parts = member.name.removeprefix("./").split("/")
            if len(parts) not in (2, 3) or parts[-2:] != ["debian", "git-build-recipe.manifest"]:
                continue
            if (not member.isfile() or not 0 < member.size <= _MANIFEST_LIMIT
                    or any(part in ("", ".", "..") for part in parts)):
                return ""
            stream = archive.extractfile(member)
            if stream is None:
                return ""
            with stream:
                matches.append(_manifest_sha(stream.read(_MANIFEST_LIMIT + 1).decode("utf-8"), aliases))
    return matches[0] if len(matches) == 1 else ""


def _read_source_archive(record, cancelled):
    """Reuse the bounded public Debian/native tarball reader."""
    _source_check(cancelled)
    from .repository_links import report_package_progress
    report_package_progress("Dateiliste des veröffentlichten Quellpakets lesen")
    urls = tuple(record.sourceFileUrls())
    # Prefer the small Debian tarball; native source packages use a single
    # tarball. Never download an orig tarball.
    debian = [u for u in urls if re.search(r"\.debian\.tar\.(?:gz|xz|bz2)$", urlsplit(u).path)]
    native = [u for u in urls if re.search(r"\.tar\.(?:gz|xz|bz2)$", urlsplit(u).path)
              and not re.search(r"\.orig(?:-[^/]+)?\.tar\.", urlsplit(u).path)]
    candidates = debian or native
    if len(candidates) != 1 or not _source_url(candidates[0]):
        return b""
    deadline = monotonic() + 15
    report_package_progress("Quellpaket-Manifest herunterladen und prüfen")
    with urlopen(candidates[0], timeout=10) as response:
        report_package_progress("Quellpaket-Manifest · HTTP-Antwort erhalten")
        if not _source_url(response.geturl()):
            return b""
        length = response.headers.get("Content-Length")
        if length and int(length) > _SOURCE_LIMIT:
            return b""
        data = bytearray()
        while len(data) <= _SOURCE_LIMIT:
            _source_check(cancelled)
            if monotonic() > deadline:
                return b""
            chunk = response.read(min(128 * 1024, _SOURCE_LIMIT + 1 - len(data)))
            if not chunk:
                break
            data.extend(chunk)
    report_package_progress(f"Quellpaket-Archiv auswerten · {len(data)} Bytes")
    return bytes(data)


def _archive_packaging_files(data, paths, cancelled):
    """Read literal Debian paths from one archive, not a patched build tree."""
    expanded = _expanded_source(data)
    if not expanded:
        raise ValueError("Unsupported or oversized source archive")
    wanted = set(paths)
    found = {}
    root = None
    with tarfile.open(fileobj=io.BytesIO(expanded), mode="r:") as archive:
        for member in archive:
            _source_check(cancelled)
            parts = member.name.removeprefix("./").split("/")
            if any(part in ("", ".", "..") for part in parts):
                continue
            if parts[0] == "debian":
                prefix, path = "", "/".join(parts)
            elif len(parts) >= 3 and parts[1] == "debian":
                prefix, path = parts[0], "/".join(parts[1:])
            else:
                continue
            if path not in wanted:
                continue
            if root is not None and prefix != root:
                raise ValueError("Ambiguous packaging archive roots")
            root = prefix
            if path in found:
                raise ValueError("Duplicate packaging archive entry")
            # A link, oversized file or non-UTF8 file is not text evidence.
            found[path] = None
            if not member.isfile() or not 0 <= member.size <= _MANIFEST_LIMIT:
                continue
            stream = archive.extractfile(member)
            if stream is None:
                continue
            with stream:
                raw = stream.read(_MANIFEST_LIMIT + 1)
            if len(raw) != member.size:
                raise ValueError("Incomplete source archive entry")
            try:
                found[path] = raw.decode("utf-8")
            except UnicodeDecodeError:
                pass
    return found


def read_source_packaging(record, paths, cancelled):
    """Read bounded packaging evidence including the historical recipe manifest."""
    wanted = tuple(dict.fromkeys(("debian/git-build-recipe.manifest",
                                  "debian/changelog", *paths)))[:8]
    wanted = tuple(path for path in wanted if path.startswith("debian/"))
    data = _read_source_archive(record, cancelled)
    if not data:
        raise ValueError("Source archive unavailable or outside read limits")
    return _archive_packaging_files(data, wanted, cancelled)


def _read_manifest(record, aliases, cancelled):
    key = (record.self_link, tuple(sorted(aliases)))
    with _manifest_lock:
        cached = _manifest_cache.get(key)
        if cached:
            _manifest_cache.move_to_end(key)
            return cached
    data = _read_source_archive(record, cancelled)
    sha = _archive_manifest(data, aliases, cancelled) if data else ""
    if sha:
        with _manifest_lock:
            _manifest_cache[key] = sha
            _manifest_cache.move_to_end(key)
            while len(_manifest_cache) > 128:
                _manifest_cache.popitem(last=False)
    return sha


def binary_publication_coverage(record, builds, cancelled):
    """Bounded evidence of published binaries per observed successful build.

    SourcePackagePublishingHistory.getPublishedBinaries returns related binary
    publishing records. Coverage of build identities is not a complete list
    of the expected output packages or architectures.
    """
    _source_check(cancelled)
    expected = {_text(getattr(b, "self_link", "")) for b in builds}
    if not expected or "" in expected or len(expected) != len(builds):
        return "unknown", "Binär-Build-Identitäten nicht eindeutig bestätigt."
    try:
        # Keep the query bounded; the normal exact publication list remains
        # pageable through the existing detail adapter.
        from .repository_links import report_package_progress
        report_package_progress("Binärpublikationen im Ziel-PPA lesen")
        binaries = tuple(record.getPublishedBinaries(active_binaries_only=False)[:201])
        _source_check(cancelled)
        if len(binaries) > 200:
            return "unknown", "Mehr als 200 Binärpublikationen; Nachweis begrenzt."
        covered, published = set(), set()
        pending = False
        for binary in binaries:
            _source_check(cancelled)
            if (binary.archive_link != record.archive_link or binary.pocket != record.pocket
                    or binary.source_package_name != record.source_package_name
                    or binary.source_package_version != record.source_package_version
                    or not _text(binary.distro_arch_series_link).startswith(record.distro_series_link.rstrip("/") + "/")):
                return "unknown", "Binärpublikationsidentität stimmt nicht überein."
            if binary.build_link not in expected:
                # A copied or historic binary cannot establish coverage of
                # one of the currently observed build identities.
                continue
            if binary.status == "Published":
                if not binary.self_link:
                    return "unknown", "Binärpublikationsreferenz fehlt."
                covered.add(binary.build_link)
                published.add(binary.self_link)
            elif binary.status == "Pending":
                pending = True
        note = f"{len(published)} veröffentlichte Binärdatensätze · {len(covered)}/{len(expected)} beobachtete Builds mit Publikation."
        if pending or covered != expected:
            return "waiting", note + " Weitere Publikationen offen."
        return "observed", note + " Vollständiger erwarteter Paketbestand nicht geprüft."
    except Cancelled:
        raise
    except Exception as exc:
        _source_check(cancelled)
        status = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
        return "unknown", "Binärpublikation nicht vollständig lesbar: " + ("HTTP " + str(status) if str(status).isdigit() else type(exc).__name__)


def published_source_evidence(archive, series, source_name, aliases, head, cancelled, *, verify_commit=True):
    """The actual source published in this exact PPA/series, not a name guess.

    The name is only a lookup hint: the manifest must independently identify
    the same recipe base URL and a full Git commit. Read binary build states
    only if the manifest matches HEAD (avoids unnecessary requests).
    With verify_commit=False, return only the observed publication version;
    this is a name-based candidate, not confirmed recipe provenance.
    """
    _source_check(cancelled)
    if not re.fullmatch(r"[a-z0-9][a-z0-9+.-]+", source_name):
        return PublishedSourceEvidence(note="Kein gültiger Quellpaketname.")
    version = sha = link = ""
    try:
        records = archive.getPublishedSources(source_name=source_name, exact_match=True,
                                               distro_series=series, pocket="Release", status="Published")
        record = next(iter(records), None)
        if record is None:
            return PublishedSourceEvidence(note="Keine aktive Quellpublikation für " + source_name + ".")
        if (record.archive_link != archive.self_link or record.distro_series_link != series.self_link
                or record.source_package_name != source_name or record.pocket != "Release"
                or record.status != "Published"):
            return PublishedSourceEvidence(note="Quellpublikationsreferenz stimmt nicht überein.")
        version = str(record.source_package_version)
        link = _text(getattr(record, "self_link", ""))
        if not verify_commit:
            return PublishedSourceEvidence(version=version, note="PPA-Quellversion zu " + source_name + " beobachtet; Rezeptzuordnung nicht bestätigt.", source_link=link, source_name=source_name)
        sha = _read_manifest(record, aliases, cancelled)
        if not sha:
            return PublishedSourceEvidence(version=version, note="Quellpaket-Manifest fehlt oder ist nicht eindeutig lesbar.", source_link=link, source_name=source_name)
        if sha != head:
            return PublishedSourceEvidence(sha, version, note="Git-Commit aus veröffentlichtem Quellpaket-Manifest.", source_link=link, source_name=source_name)
        _source_check(cancelled)
        from .repository_links import report_package_progress
        report_package_progress("Binär-Builds zum veröffentlichten Quellcommit lesen")
        builds = tuple(record.getBuilds()[:51])
        states = {b.buildstate for b in builds}
        if len(builds) > 50 or not states:
            state = "unknown"
        elif states == {"Successfully built"}:
            state = "built"
        elif states.intersection({"Needs building", "Currently building", "Uploading build", "Gathering build output"}):
            state = "building"
        elif states.intersection(FAILED_BUILD_STATES):
            state = "failed"
        else:
            state = "unknown"
        failures = tuple(ref for b in builds
                         if (ref := failed_build_reference(b, "binary")) is not None) if state == "failed" else ()
        publication_state, publication_note = binary_publication_coverage(record, builds, cancelled) if state == "built" else ("", "")
        return PublishedSourceEvidence(sha, version, state, "Quellpaket-Manifest und zugehörige Binär-Builds: " + ", ".join(sorted(states)), failures, link, source_name,
                                       publication_state, publication_note)
    except Cancelled:
        raise
    except Exception as exc:
        _source_check(cancelled)
        status = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
        from .repository_links import report_package_progress
        report_package_progress("Quellpaketprüfung fehlgeschlagen · " + ("HTTP " + str(status) if str(status).isdigit() else type(exc).__name__))
        return PublishedSourceEvidence(sha=sha, version=version, note="Quellpaket nicht vollständig lesbar: " + ("HTTP " + str(status) if str(status).isdigit() else type(exc).__name__), source_link=link, source_name=source_name if link else "")
