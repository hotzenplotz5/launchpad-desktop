"""Read exact source publication relationships, never infer recipe provenance."""
from dataclasses import dataclass, replace, field
from collections import OrderedDict
from threading import Lock
from urllib.parse import urlsplit, unquote
from urllib.request import urlopen
from time import monotonic
import gzip
from hashlib import sha256
import io
import re
import tarfile

from .build_management import FailedBuild, FAILED_BUILD_STATES, failed_build_reference
from .launchpad import (BUILD_HEADERS, Cancelled, DetailPage, DetailRow, BinaryPublicationRow, SourcePublication, RecipeChanged,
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
    return _publication_page(record, selected, ppa, kind, offset, cancelled)


def build_publication_chain(details, kind, offset, cancelled):
    """Follow the observed current source, or ask the exact build for its latest source."""
    if cancelled.is_set():
        raise Cancelled()
    if not details.can_lookup_source_publication:
        raise ValueError("No source identity for this build")
    lp = public_session()
    if details.has_source_publication:
        record = lp.load(_api_link(details.source_publication_link))
        expected_link = details.source_publication_link
    else:
        build = lp.load(_api_link(details.link))
        if (build.self_link != details.link
                or build.resource_type_link.rsplit("#", 1)[-1] != "build"
                or build.archive_link != details.archive
                or (build.source_package_name, build.source_package_version, _tail(build.distro_series_link))
                != (details.source_name, details.source_version, details.series)):
            raise RecipeChanged("Build identity changed")
        if cancelled.is_set():
            raise Cancelled()
        record = build.getLatestSourcePublication()
        if cancelled.is_set():
            raise Cancelled()
        if record is None:
            return DetailPage(f"{details.source_name} · {details.source_version} · {kind}",
                              ("Quellpublikation",), (), 0, False,
                              "Launchpad meldet keine Quellpublikation für diesen Build.")
        expected_link = _api_link(record.self_link)
    if (record.self_link != expected_link
            or record.resource_type_link.rsplit("#", 1)[-1] != "source_package_publishing_history"
            or record.archive_link != details.archive
            or (record.source_package_name, record.source_package_version, _tail(record.distro_series_link))
            != (details.source_name, details.source_version, details.series)):
        raise RecipeChanged("Source publication does not match the observed build")
    if cancelled.is_set():
        raise Cancelled()
    selected = SourcePublication(details.source_name, details.source_version, details.series,
                                 _text(record.pocket), _text(record.status), record.self_link)
    return _publication_page(record, selected, details.archive, kind, offset, cancelled)


def _publication_page(record, selected, ppa, kind, offset, cancelled):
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
            return BinaryPublicationRow((_text(binary.binary_package_name), _text(binary.binary_package_version),
                                         _tail(binary.distro_arch_series_link), _text(binary.status),
                                         _text(binary.source_package_name), _text(binary.source_package_version),
                                         _text(binary.build_link), _text(binary.self_link)),
                                        build_link=_text(binary.build_link),
                                        build_kind="binary" if binary.build_link else "",
                                        publication_link=_text(binary.self_link))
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
    # Exact observed source-publication build relations, not expected architectures.
    binary_builds: tuple[tuple[str, str, str], ...] = ()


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


def _packaging_manifest_sha(text, root_aliases, root_sha, name, component_aliases):
    """Match precisely one debian -> debian nest-part in a historical manifest."""
    if _manifest_sha(text, root_aliases) != root_sha or not root_sha:
        return ""
    body = [line.strip().split() for line in text.splitlines()
            if line.strip() and not line.lstrip().startswith("#")]
    if len(body) != 2:
        return ""
    fields = body[1]
    if (len(fields) != 6 or fields[:2] != ["nest-part", name]
            or fields[2] not in component_aliases or fields[3:5] != ["debian", "debian"]):
        return ""
    match = re.fullmatch(r"git-commit:([0-9a-fA-F]{40})", fields[5])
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
    elif len(data) >= 13 and data[0] < 225:
        # LZMA-alone (.tar.lzma) has a 13-byte header but no fixed magic.
        # Decode explicitly, bound dictionary allocation and require EOF.
        import lzma
        try:
            legacy = lzma.LZMADecompressor(format=lzma.FORMAT_ALONE, memlimit=64 * 1024 * 1024)
            expanded = legacy.decompress(data, max_length=_EXPANDED_LIMIT + 1)
        except lzma.LZMAError:
            return b""
        if not legacy.eof or legacy.unused_data or len(expanded) > _EXPANDED_LIMIT:
            return b""
        return expanded
    else:
        return b""
    with decoder:
        expanded = decoder.read(_EXPANDED_LIMIT + 1)
    return expanded if len(expanded) <= _EXPANDED_LIMIT else b""


def _archive_manifest(data, aliases, cancelled, *, component=()):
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
                content = stream.read(_MANIFEST_LIMIT + 1).decode("utf-8")
                matches.append(_packaging_manifest_sha(content, aliases, *component)
                               if component else _manifest_sha(content, aliases))
    return matches[0] if len(matches) == 1 else ""


def _read_source_archive(record, cancelled):
    """Reuse the bounded public Debian/native tarball reader."""
    _source_check(cancelled)
    from .repository_links import report_package_progress
    report_package_progress("Dateiliste des veröffentlichten Quellpakets lesen")
    urls = tuple(record.sourceFileUrls())
    # Prefer the small Debian tarball; native source packages use a single
    # tarball. Never download an orig tarball.
    debian = [u for u in urls if re.search(r"\.debian\.tar\.(?:gz|xz|bz2|lzma)$", urlsplit(u).path)]
    native = [u for u in urls if re.search(r"\.tar\.(?:gz|xz|bz2|lzma)$", urlsplit(u).path)
              and not re.search(r"\.orig(?:-[^/]+)?\.tar\.", urlsplit(u).path)]
    candidates = debian or native
    if len(candidates) != 1 or not _source_url(candidates[0]):
        return b""
    return _download_source_file(candidates[0], _SOURCE_LIMIT, monotonic() + 15, cancelled)


def _download_source_file(url, limit, deadline, cancelled):
    """Same bounded, public read path for metadata and source archives."""
    _source_check(cancelled)
    remaining = deadline - monotonic()
    if remaining <= 0 or not _source_url(url):
        return b""
    from .repository_links import report_package_progress
    report_package_progress("Quellpaket-Datei herunterladen und prüfen")
    with urlopen(url, timeout=min(10, remaining)) as response:
        if not _source_url(response.geturl()):
            return b""
        length = response.headers.get("Content-Length")
        if length and int(length) > limit:
            return b""
        data = bytearray()
        while len(data) <= limit:
            _source_check(cancelled)
            if monotonic() > deadline:
                return b""
            chunk = response.read(min(128 * 1024, limit + 1 - len(data)))
            if not chunk:
                break
            data.extend(chunk)
    return bytes(data) if len(data) <= limit else b""


def _binary_control_text(data, cancelled):
    """Read only the bounded ar control member; no execution or filesystem extraction."""
    limit = 512 * 1024
    if not data.startswith(b"!<arch>\n"):
        raise ValueError("Unsupported Debian binary format")
    offset, member_count = 8, 0
    control = None
    version_seen = False
    data_seen = False
    while offset < len(data):
        _source_check(cancelled)
        member_count += 1
        if member_count > 8 or offset + 60 > len(data):
            raise ValueError("Invalid binary archive member count")
        header = data[offset:offset+60]
        size_field = header[48:58].strip()
        if header[58:60] != b"`\n" or not size_field.isdigit():
            raise ValueError("Invalid ar member header")
        size = int(size_field)
        name = header[:16].decode("ascii").strip().removesuffix("/")
        start = offset + 60
        end = start + size
        offset = end + (size % 2)
        if offset > len(data):
            raise ValueError("Truncated ar member")
        if member_count == 1:
            if name != "debian-binary" or data[start:end] != b"2.0\n":
                raise ValueError("Unsupported Debian binary version")
            version_seen = True
        elif name.startswith("_"):
            continue
        elif name in ("control.tar", "control.tar.gz", "control.tar.xz", "control.tar.zst"):
            if not version_seen or control is not None or data_seen or size > limit:
                raise ValueError("Invalid or oversized binary control member")
            control = (name, data[start:end])
        elif name in ("data.tar", "data.tar.gz", "data.tar.xz", "data.tar.zst", "data.tar.bz2", "data.tar.lzma"):
            if control is None or data_seen:
                raise ValueError("Unexpected binary data member")
            data_seen = True
        else:
            raise ValueError("Unsupported binary archive member")
    if control is None or not data_seen:
        raise ValueError("Missing binary control or data member")
    name, payload = control
    decoder = None
    if name.endswith(".gz"):
        import zlib
        decoder = zlib.decompressobj(wbits=31)
    elif name.endswith(".xz"):
        import lzma
        decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=32*1024*1024)
    elif name.endswith(".zst"):
        # Python 3.14 supplies this module. Older targets report unavailable.
        try:
            from compression.zstd import ZstdDecompressor, DecompressionParameter
        except ImportError as exc:
            raise ValueError("Zstandard binary control unavailable on this runtime") from exc
        decoder = ZstdDecompressor(options={DecompressionParameter.window_log_max: 24})
    if decoder is not None:
        expanded = decoder.decompress(payload, limit + 1)
        if not decoder.eof or decoder.unused_data or len(expanded) > limit:
            raise ValueError("Incomplete or oversized expanded binary control")
    else:
        expanded = payload
    if len(expanded) > limit:
        raise ValueError("Oversized expanded binary control")
    found = None
    with tarfile.open(fileobj=io.BytesIO(expanded), mode="r:") as archive:
        for index, member in enumerate(archive):
            _source_check(cancelled)
            if index >= 64:
                raise ValueError("Binary control member count exceeds budget")
            if member.name not in ("control", "./control"):
                continue
            if found is not None or not member.isfile() or not 0 < member.size <= _MANIFEST_LIMIT:
                raise ValueError("Invalid or ambiguous binary control file")
            source = archive.extractfile(member)
            if source is None:
                raise ValueError("Binary control unreadable")
            with source:
                found = source.read(_MANIFEST_LIMIT + 1).decode("utf-8")
    if not found or len(found) > _MANIFEST_LIMIT:
        raise ValueError("Binary control missing or oversized")
    return found


def _read_published_binary_bytes(record, cancelled, deadline, *, limit):
    """Shared bounded transport and digest verification for published binaries."""
    _source_check(cancelled)
    if record.status != "Published" or monotonic() >= deadline:
        raise ValueError("Binary publication not current or time budget reached")
    entries = record.binaryFileUrls(include_meta=True)
    candidates = []
    for entry in entries[:8]:
        _source_check(cancelled)
        if isinstance(entry, dict):
            url = entry.get("url")
            if isinstance(url, str) and urlsplit(url).path.endswith(".deb"):
                candidates.append(entry)
    if len(entries) > 8 or len(candidates) != 1:
        raise ValueError("Binary file metadata unavailable or ambiguous")
    entry = candidates[0]
    url, size, digest = entry["url"], entry.get("size"), entry.get("sha256")
    if (not _source_url(url) or isinstance(size, bool) or not str(size).isdigit()
            or not 0 < int(size) <= limit or not isinstance(digest, str)
            or not re.fullmatch(r"[a-fA-F0-9]{64}", digest)):
        raise ValueError("Binary file checksum, URL or size budget unverified")
    size = int(size)
    data = _download_source_file(url, size, deadline, cancelled)
    if len(data) != size or sha256(data).hexdigest() != digest.lower():
        raise ValueError("Binary file size or SHA256 mismatch")
    return data, digest.lower(), _source_filename(url)


def read_published_binary_control(record, cancelled, deadline, *, limit=2*1024*1024):
    """Verify an exact published binary's size and SHA256 before reading control."""
    data, digest, _ = _read_published_binary_bytes(record, cancelled, deadline, limit=limit)
    return _binary_control_text(data, cancelled), digest


@dataclass(frozen=True)
class PublishedDeb:
    link: str
    name: str
    version: str
    architecture: str
    publication_arch: str
    build: str


def _published_deb_records(target, cancelled):
    """Revalidate the selected exact source publication before listing its binaries."""
    _source_check(cancelled)
    lp = public_session()
    source = lp.load(_api_link(target.source_publication_link))
    if (source.self_link, source.archive_link, source.distro_series_link,
            source.source_package_name, source.source_package_version, source.status) != (
            target.source_publication_link, target.archive, target.series,
            target.source_publication_name, target.published_version, "Published"):
        raise RecipeChanged("Quellpublikation nicht mehr unverändert veröffentlicht.")
    records = tuple(source.getPublishedBinaries(active_binaries_only=True)[:201])
    result = []
    seen = set()
    for binary in records[:200]:
        _source_check(cancelled)
        if binary.status != "Published":
            continue
        if (binary.archive_link != source.archive_link or binary.pocket != source.pocket
                or binary.source_package_name != source.source_package_name
                or binary.source_package_version != source.source_package_version
                or not binary.distro_arch_series_link.startswith(source.distro_series_link.rstrip("/") + "/")):
            raise RecipeChanged("Binärpublikation stimmt nicht mit der Quellpublikation überein.")
        link = _api_link(binary.self_link)
        if link in seen:
            continue
        seen.add(link)
        arch = _tail(binary.distro_arch_series_link)
        choice = PublishedDeb(link, binary.binary_package_name, binary.binary_package_version,
                              arch if binary.architecture_specific else "all", arch, binary.build_link or "")
        result.append((choice, binary))
    return tuple(result), len(records) > 200


def published_deb_choices(target, cancelled):
    records, partial = _published_deb_records(target, cancelled)
    return tuple(choice for choice, _ in records), partial


def inspect_published_deb(target, selected, cancelled):
    """Read one explicitly selected binary; no inference from the current Git HEAD."""
    from .deb_inspection import inspect_deb_bytes
    records, _ = _published_deb_records(target, cancelled)
    matches = [record for choice, record in records if choice == selected]
    if len(matches) != 1:
        raise RecipeChanged("Gewählte Binärpublikation nicht mehr eindeutig veröffentlicht.")
    data, digest, filename = _read_published_binary_bytes(
        matches[0], cancelled, monotonic() + 60, limit=64 * 1024**2)
    result = inspect_deb_bytes(data, filename, cancelled)
    for field, expected in (("Package", selected.name), ("Version", selected.version),
                            ("Architecture", selected.architecture)):
        values = re.findall(r"^" + field + r":[ \t]*([^\r\n]+)", result.control, re.I | re.M)
        if len(values) != 1 or values[0].strip() != expected:
            raise ValueError("DEB-Control stimmt nicht mit der gewählten Binärpublikation überein: " + field)
    provenance = "\n".join((target.archive, target.series, target.source_publication_link,
                            selected.link, selected.build, "SHA256: " + digest))
    return replace(result, provenance=provenance)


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


class SourceIntegrityError(ValueError):
    """The publication's declared identity or checksums contradict the data."""


class SourceReconstructionUnavailable(ValueError):
    """A bounded inspection cannot establish the complete archive set."""


@dataclass(frozen=True)
class ReconstructedSource:
    format: str
    verified_files: tuple[str, ...]
    files: dict
    states: dict
    entry_count: int
    patch_state: str = "not verified"
    patch_note: str = ""
    applied_patches: tuple[str, ...] = ()
    patched_files: dict = field(default_factory=dict)
    patched_states: dict = field(default_factory=dict)
    packaging_files: tuple = ()
    # The source archive set, not a local build or OpenPGP signature, is verified.


def _parse_dsc(data, source_name, version):
    """Read the exact source identity and SHA-256 declarations, not the signature."""
    try:
        lines = data.decode("utf-8").splitlines()
    except UnicodeDecodeError as exc:
        raise SourceIntegrityError("Invalid DSC encoding") from exc
    if lines and lines[0] == "-----BEGIN PGP SIGNED MESSAGE-----":
        try:
            start = lines.index("") + 1
            end = lines.index("-----BEGIN PGP SIGNATURE-----", start)
        except ValueError as exc:
            raise SourceIntegrityError("Malformed clear-signed DSC") from exc
        lines = [line[2:] if line.startswith("- ") else line for line in lines[start:end]]
    fields = {}
    key = ""
    for index, line in enumerate(lines):
        if not line.strip():
            if fields and any(x.strip() for x in lines[index + 1:]):
                # A DSC is one paragraph; trailing empty lines are harmless.
                raise SourceIntegrityError("Multiple DSC paragraphs")
            continue
        if line.startswith((" ", "\t")) and key:
            fields[key].append(line.strip())
            continue
        match = re.fullmatch(r"([A-Za-z0-9-]+):[ \t]*(.*)", line)
        if not match:
            raise SourceIntegrityError("Malformed DSC field")
        key = match.group(1).lower()
        if key in fields:
            raise SourceIntegrityError("Duplicate DSC field")
        fields[key] = [match.group(2).strip()]
    if fields.get("source") != [source_name] or fields.get("version") != [version]:
        raise SourceIntegrityError("DSC source identity mismatch")
    fmt = " ".join(fields.get("format", ()))
    if fmt not in ("3.0 (native)", "3.0 (quilt)"):
        raise SourceReconstructionUnavailable("Source format not yet supported")
    entries = {}
    for line in fields.get("checksums-sha256", ()):
        if not line:
            continue
        match = re.fullmatch(r"([0-9a-fA-F]{64})[ \t]+([0-9]{1,12})[ \t]+([A-Za-z0-9][A-Za-z0-9.+_~-]{0,239})", line)
        if not match:
            raise SourceIntegrityError("Malformed DSC SHA-256 entry")
        digest, size, name = match.groups()
        if name in entries:
            raise SourceIntegrityError("Duplicate DSC filename")
        entries[name] = (int(size), digest.lower())
    if not entries:
        raise SourceReconstructionUnavailable("No DSC SHA-256 declarations")
    return fmt, entries


def _source_filename(url):
    return unquote(urlsplit(url).path.rsplit("/", 1)[-1])


def _source_archive_entries(data, wanted, cancelled, *, strip_root, read_patch_files=False, packaging_modes=None):
    """Inspect one logical archive tree. No extraction, links or executables."""
    expanded = _expanded_source(data)
    if not expanded:
        raise SourceReconstructionUnavailable("Source archive outside expanded read limits")
    entries = {}
    root = None
    patch_bytes = 0
    with tarfile.open(fileobj=io.BytesIO(expanded), mode="r:") as archive:
        for index, member in enumerate(archive):
            _source_check(cancelled)
            if index >= 20000:
                raise SourceReconstructionUnavailable("Archive entry limit")
            raw = member.name.removeprefix("./").rstrip("/")
            if raw in ("", ".") and member.isdir():
                continue
            parts = raw.split("/")
            if any(part in ("", ".", "..") or "\\" in part or "\x00" in part for part in parts):
                raise SourceReconstructionUnavailable("Non-canonical archive path")
            if strip_root:
                if root is None:
                    root = parts[0]
                if root != parts[0] or (len(parts) == 1 and not member.isdir()):
                    raise SourceReconstructionUnavailable("Archive has no unique source root")
                parts = parts[1:]
                if not parts:
                    continue
            path = "/".join(parts)
            kind = "directory" if member.isdir() else "file" if member.isfile() else "link or special entry"
            if path in entries:
                if kind == entries[path][0] == "directory":
                    continue
                raise SourceReconstructionUnavailable("Duplicate archive path")
            value = None
            packaging = packaging_modes is not None and path.startswith("debian/")
            if packaging and kind != "directory":
                if member.issym():
                    packaging_modes[path] = "120000"
                    value = member.linkname
                elif kind == "file" and 0 <= member.size <= _MANIFEST_LIMIT:
                    packaging_modes[path] = "100755" if member.mode & 0o111 else "100644"
                else:
                    raise SourceReconstructionUnavailable("Unsupported packaging entry: " + path)
                if len(packaging_modes) > 256:
                    raise SourceReconstructionUnavailable("Packaging file limit")
            patch_text = (read_patch_files and path.startswith("debian/patches/")
                          and patch_bytes + member.size <= 2 * 1024 * 1024)
            if kind == "file" and (path in wanted or patch_text or packaging) and 0 <= member.size <= _MANIFEST_LIMIT:
                if patch_text:
                    patch_bytes += member.size
                stream = archive.extractfile(member)
                if stream is None:
                    raise SourceIntegrityError("Unreadable source archive member")
                with stream:
                    content = stream.read(_MANIFEST_LIMIT + 1)
                if len(content) != member.size:
                    raise SourceIntegrityError("Incomplete source archive member")
                try:
                    value = content.decode("utf-8")
                    if packaging and ("\x00" in value or "\r" in value):
                        value = content
                except UnicodeDecodeError:
                    if packaging:
                        value = content
            entries[path] = (kind, value)
    return entries


def _overlay_source_entries(tree, incoming):
    """Overlay ordinary file entries while refusing ambiguous type collisions."""
    for path, entry in incoming.items():
        previous = tree.get(path)
        if previous is not None and previous[0] != entry[0]:
            raise SourceReconstructionUnavailable("Archive overlay changes entry type")
        tree[path] = entry


def _selected_source_states(tree, wanted):
    files, states = {}, {}
    for path in wanted:
        parts = path.split("/")
        ancestors = ("/".join(parts[:i]) for i in range(1, len(parts)))
        if any(tree.get(parent, ("directory", None))[0] != "directory" for parent in ancestors):
            states[path] = "ancestor is a link or non-directory; unresolved"
            continue
        entry = tree.get(path)
        if entry is None:
            states[path] = "no literal entry in reconstructed archive tree"
        else:
            kind, value = entry
            states[path] = kind
            if kind == "file":
                files[path] = value if isinstance(value, str) else None
    return files, states


def reconstruct_published_source(record, paths, cancelled, *, collect_packaging=False):
    """Checksum-verified archive overlay with bounded exact Quilt text replay.

    None means the publication does not expose a unique DSC. A mismatching
    checksum or identity never becomes successful reconstructed evidence.
    """
    _source_check(cancelled)
    # With include_meta=True Launchpad returns dictionaries (url, size,
    # sha256), not URL strings. Some older callers expose only URL strings.
    # Normalize at the existing source-reader boundary before URL parsing.
    entries = record.sourceFileUrls(include_meta=True)
    urls = []
    for entry in entries:
        _source_check(cancelled)
        url = entry.get("url") if isinstance(entry, dict) else entry
        if not isinstance(url, str) or not url or not _source_url(url):
            raise SourceReconstructionUnavailable("Invalid source file URL in Launchpad response")
        urls.append(url)
    dsc = [url for url in urls if _source_filename(url).endswith(".dsc")]
    if len(dsc) != 1:
        return None
    deadline = monotonic() + 35
    data = _download_source_file(dsc[0], 256 * 1024, deadline, cancelled)
    if not data:
        raise SourceReconstructionUnavailable("DSC unavailable")
    fmt, expected = _parse_dsc(data, str(record.source_package_name),
                              str(record.source_package_version))
    if len(expected) > 8 or sum(size for size, _ in expected.values()) > 24 * 1024 * 1024:
        raise SourceReconstructionUnavailable("Source archive set exceeds read budget")
    if any(size <= 0 or size > _SOURCE_LIMIT for size, _ in expected.values()):
        raise SourceReconstructionUnavailable("Source archive exceeds read budget")
    by_name = {}
    for url in urls:
        name = _source_filename(url)
        if name not in expected:
            continue
        if name in by_name and by_name[name] != url:
            raise SourceReconstructionUnavailable("Ambiguous source file URL")
        by_name[name] = url
    if set(by_name) != set(expected):
        raise SourceReconstructionUnavailable("DSC file not exposed by publication")
    tar_suffix = r"\.tar\.(?:gz|xz|bz2|lzma)"
    mains = [name for name in expected if re.search(r"\.orig" + tar_suffix + "$", name)]
    debs = [name for name in expected if re.search(r"\.debian" + tar_suffix + "$", name)]
    components = {}
    for name in expected:
        match = re.search(r"\.orig-([A-Za-z0-9-]+)" + tar_suffix + "$", name)
        if match:
            if match.group(1) in components or match.group(1) == "debian":
                raise SourceReconstructionUnavailable("Ambiguous orig component")
            components[match.group(1)] = name
    signatures = {name for name in expected if name.endswith(".asc") and name[:-4] in expected}
    if fmt == "3.0 (native)":
        native = [name for name in expected if re.search(tar_suffix + "$", name)]
        if len(native) != 1 or len(expected) != 1 or mains or debs or components:
            raise SourceReconstructionUnavailable("Unsupported native archive set")
        order = [("", native[0])]
    else:
        if (len(mains) != 1 or len(debs) != 1
                or set(expected) != set(mains + debs + list(components.values())) | signatures):
            raise SourceReconstructionUnavailable("Unsupported Quilt archive set")
        order = [("", mains[0]), *sorted(components.items()), ("debian overlay", debs[0])]
    wanted = tuple(dict.fromkeys(("debian/git-build-recipe.manifest", "debian/changelog",
                                 "debian/control", "debian/patches/series",
                                 "debian/patches/ubuntu.series", "debian/patches/debian.series",
                                 *paths)))[:16]
    from .source_patches import SourcePatchUnsupported, quilt_plan, quilt_targets, apply_quilt_plan
    tree = {}
    packaging_modes = {} if collect_packaging else None
    verified = []
    def fetch_verified(name):
        _source_check(cancelled)
        size, digest = expected[name]
        payload = _download_source_file(by_name[name], size + 1, deadline, cancelled)
        if not payload:
            raise SourceReconstructionUnavailable("Source file unavailable within read budget")
        if len(payload) != size or sha256(payload).hexdigest() != digest:
            raise SourceIntegrityError("DSC size or SHA-256 mismatch: " + name)
        verified.append(name)
        return payload

    # Inspect the Debian archive first to identify actual patch preimages,
    # then overlay it in the documented order. No second network download.
    plan = None
    patch_note = ""
    debian_payload = None
    read_paths = set(wanted)
    if fmt == "3.0 (quilt)":
        debian_payload = fetch_verified(debs[0])
        debian_entries = _source_archive_entries(debian_payload, read_paths, cancelled,
                                                strip_root=False, read_patch_files=True)
        series_link = str(getattr(record, "distro_series_link", "") or "")
        vendor = urlsplit(series_link).path.strip("/").split("/")[-2:-1]
        try:
            plan = quilt_plan(debian_entries, vendor[0] if vendor else "", cancelled)
            read_paths.update(quilt_targets(plan))
        except SourcePatchUnsupported as exc:
            patch_note = str(exc)
        del debian_entries

    for component, name in order + [(None, name) for name in sorted(signatures)]:
        payload = debian_payload if component == "debian overlay" else fetch_verified(name)
        if component is None:
            continue
        if component == "debian overlay":
            entries = _source_archive_entries(payload, read_paths, cancelled, strip_root=False, packaging_modes=packaging_modes)
            if not any(path.startswith("debian/") for path in entries):
                raise SourceReconstructionUnavailable("Debian archive has no debian directory")
            tree = {path: entry for path, entry in tree.items()
                    if path != "debian" and not path.startswith("debian/")}
        elif component:
            prefix = component + "/"
            entries = _source_archive_entries(payload,
                {path[len(prefix):] for path in read_paths if path.startswith(prefix)},
                cancelled, strip_root=True)
            tree = {path: entry for path, entry in tree.items()
                    if path != component and not path.startswith(prefix)}
            entries = {prefix + path: entry for path, entry in entries.items()}
            entries[component] = ("directory", None)
        else:
            entries = _source_archive_entries(payload, read_paths, cancelled, strip_root=True,
                                               packaging_modes=packaging_modes if fmt == "3.0 (native)" else None)
        _overlay_source_entries(tree, entries)
        if len(tree) > 40000:
            raise SourceReconstructionUnavailable("Combined archive entry limit")
    files, states = _selected_source_states(tree, wanted)
    if collect_packaging:
        from .packaging_draft import packaging_payload_valid
        packaging = []
        for path, mode in sorted(packaging_modes.items()):
            _, selected_states = _selected_source_states(tree, (path,))
            expected_kind = "link or special entry" if mode == "120000" else "file"
            if selected_states.get(path) != expected_kind:
                raise SourceReconstructionUnavailable("Unsupported packaging entry: " + path)
            value = tree[path][1]
            if not packaging_payload_valid(path, value, mode):
                raise SourceReconstructionUnavailable("Unsupported packaging payload: " + path)
            packaging.append((path, value, mode))
        return ReconstructedSource(fmt, tuple(verified), files, states, len(tree), packaging_files=tuple(packaging))
    if fmt == "3.0 (native)":
        return ReconstructedSource(fmt, tuple(verified), files, states, len(tree),
                                   "native", "No Quilt replay required.")
    if plan is not None:
        try:
            if plan and any(path == ".pc" or path.startswith(".pc/") for path in tree):
                raise SourcePatchUnsupported("Existing Quilt state metadata is not reconstructed")
            patched = apply_quilt_plan(tree, plan, cancelled)
            patched_files, patched_states = _selected_source_states(patched, wanted)
            return ReconstructedSource(fmt, tuple(verified), files, states, len(tree),
                                       "exact", "Exact text replay; not a build or dpkg-source execution.",
                                       tuple(name for name, _ in plan), patched_files, patched_states)
        except SourcePatchUnsupported as exc:
            patch_note = str(exc)
    return ReconstructedSource(fmt, tuple(verified), files, states, len(tree),
                               "partial", patch_note or "Quilt series not verified.")


def _read_manifest(record, aliases, cancelled, *, component=()):
    key = (record.self_link, tuple(sorted(aliases)), component) if component else (record.self_link, tuple(sorted(aliases)))
    with _manifest_lock:
        cached = _manifest_cache.get(key)
        if cached:
            _manifest_cache.move_to_end(key)
            return cached
    data = _read_source_archive(record, cancelled)
    sha = (_archive_manifest(data, aliases, cancelled, component=component) if component else
           _archive_manifest(data, aliases, cancelled)) if data else ""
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


def published_source_evidence(archive, series, source_name, aliases, head, cancelled, *, verify_commit=True, component=()):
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
        sha = (_read_manifest(record, aliases, cancelled, component=component) if component else
               _read_manifest(record, aliases, cancelled))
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
        observed_builds = []
        if len(builds) <= 50:
            for build in builds:
                _source_check(cancelled)
                arch = _text(getattr(build, "arch_tag", ""))
                status = _text(getattr(build, "buildstate", ""))
                build_link = _text(getattr(build, "self_link", ""))
                if (arch and status and build_link and
                        getattr(build, "source_package_name", source_name) == source_name and
                        str(getattr(build, "source_package_version", version)) == version and
                        getattr(build, "distro_series_link", record.distro_series_link) == record.distro_series_link):
                    observed_builds.append((arch, status, build_link))
        return PublishedSourceEvidence(sha, version, state, "Quellpaket-Manifest und zugehörige Binär-Builds: " + ", ".join(sorted(states)), failures, link, source_name,
                                       publication_state, publication_note, tuple(dict.fromkeys(observed_builds)))
    except Cancelled:
        raise
    except Exception as exc:
        _source_check(cancelled)
        status = getattr(exc, "code", getattr(getattr(exc, "response", None), "status", None))
        from .repository_links import report_package_progress
        report_package_progress("Quellpaketprüfung fehlgeschlagen · " + ("HTTP " + str(status) if str(status).isdigit() else type(exc).__name__))
        reason = "HTTP " + str(status) if str(status).isdigit() else type(exc).__name__
        if isinstance(exc, ModuleNotFoundError):
            module = exc.name or ""
            if re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_.]{0,100}", module):
                reason += " (" + module + ")"
        return PublishedSourceEvidence(sha=sha, version=version, note="Quellpaket nicht vollständig lesbar: " + reason, source_link=link, source_name=source_name if link else "")
