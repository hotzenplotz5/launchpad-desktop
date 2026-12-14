"""Read-only, bounded inspection of a user-selected Debian binary package."""
from contextlib import contextmanager, ExitStack
from dataclasses import dataclass
import bz2
import gzip
import io
import lzma
import os
from pathlib import Path
import stat
import tarfile

from .launchpad import Cancelled


class DebInspectionError(ValueError):
    """Static, user-facing diagnostics; no archive contents or local paths."""


class _Limit(DebInspectionError):
    pass


@dataclass(frozen=True)
class DebMember:
    name: str
    kind: str
    mode: int
    size: int
    link: str = ""


@dataclass(frozen=True)
class DebInspection:
    filename: str
    size: int
    control: str
    control_members: tuple[DebMember, ...]
    data_members: tuple[DebMember, ...]
    complete: bool
    provenance: str = ""


def _check(cancelled):
    if cancelled.is_set():
        raise Cancelled()


def _members(file, size, cancelled):
    if file.read(8) != b"!<arch>\n":
        raise DebInspectionError("Keine Debian-ar-Datei.")
    members = []
    position = 8
    while position < size:
        _check(cancelled)
        if len(members) >= 128:
            raise DebInspectionError("Zu viele ar-Archiveinträge.")
        file.seek(position)
        header = file.read(60)
        if len(header) != 60 or header[58:] != b"\x60\n":
            raise DebInspectionError("Ungültiger ar-Archiveintrag.")
        try:
            name = header[:16].decode("ascii").strip().removesuffix("/")
            raw_size = header[48:58].decode("ascii").strip()
            if not raw_size.isdecimal():
                raise ValueError()
            length = int(raw_size)
        except (UnicodeError, ValueError):
            raise DebInspectionError("Ungültige ar-Metadaten.") from None
        offset = position + 60
        position = offset + length + (length % 2)
        if not name or position > size:
            raise DebInspectionError("Abgeschnittenes ar-Archiv.")
        members.append((name, offset, length))
    names = [name for name, _, _ in members]
    if not names or names[0] != "debian-binary" or names.count("debian-binary") != 1:
        raise DebInspectionError("Debian-Paketkennung fehlt oder ist mehrdeutig.")
    _, offset, length = members[0]
    file.seek(offset)
    if length != 4 or file.read(4) != b"2.0\n":
        raise DebInspectionError("Debian-Paketformat wird nicht unterstützt.")
    control = [m for m in members if m[0] == "control.tar" or m[0].startswith("control.tar.")]
    data = [m for m in members if m[0] == "data.tar" or m[0].startswith("data.tar.")]
    if len(control) != 1 or len(data) != 1 or control[0][1] >= data[0][1]:
        raise DebInspectionError("Control- oder Datenarchiv fehlt oder ist mehrdeutig.")
    return control[0], data[0]


class _Slice(io.RawIOBase):
    def __init__(self, file, offset, length):
        super().__init__()
        self.file, self.remaining = file, length
        file.seek(offset)

    def readable(self):
        return True

    def readinto(self, buffer):
        count = self.file.readinto(memoryview(buffer)[:min(len(buffer), self.remaining)])
        self.remaining -= count
        return count


class _Bounded:
    def __init__(self, stream, limit, cancelled):
        self.stream, self.remaining, self.cancelled = stream, limit, cancelled

    def read(self, size=-1):
        _check(self.cancelled)
        requested = self.remaining + 1 if size < 0 else min(size, self.remaining + 1)
        result = self.stream.read(requested)
        self.remaining -= len(result)
        if self.remaining < 0:
            raise _Limit("Entpacktes Archiv überschreitet das Leselimit.")
        return result


@contextmanager
def _tar(file, member, limit, cancelled):
    name, offset, length = member
    with ExitStack() as stack:
        source = stack.enter_context(io.BufferedReader(_Slice(file, offset, length)))
        stream = source
        if name.endswith(".gz"):
            stream = stack.enter_context(gzip.GzipFile(fileobj=source))
        elif name.endswith(".xz") or name.endswith(".lzma"):
            stream = stack.enter_context(lzma.LZMAFile(source))
        elif name.endswith(".bz2"):
            stream = stack.enter_context(bz2.BZ2File(source))
        elif name.endswith(".zst"):
            try:
                from compression import zstd
            except ImportError:
                raise DebInspectionError("Zstandard ist in dieser Python-Laufzeit nicht verfügbar.") from None
            stream = stack.enter_context(zstd.ZstdFile(source))
        elif not name.endswith(".tar"):
            raise DebInspectionError("Archivkompression wird nicht unterstützt.")
        bounded = _Bounded(stream, limit, cancelled)
        try:
            with tarfile.open(fileobj=bounded, mode="r|", bufsize=32768) as archive:
                yield archive
        except (Cancelled, DebInspectionError):
            raise
        except (tarfile.TarError, OSError, EOFError, ValueError, lzma.LZMAError):
            raise DebInspectionError("Beschädigtes oder nicht lesbares tar-Archiv.") from None


def _entry(member):
    kind = ("file" if member.isfile() else "directory" if member.isdir()
            else "symlink" if member.issym() else "hardlink" if member.islnk() else "special")
    # Keep path text literal and bounded. No filesystem extraction.
    def display(value):
        return "".join(char if char.isprintable() else ascii(char)[1:-1]
                       for char in value[:2048]) + ("…" if len(value) > 2048 else "")
    return DebMember(display(member.name), kind, member.mode, member.size, display(member.linkname))


def inspect_deb(path, cancelled):
    """Read archive headers and control text only, never extract or run anything."""
    _check(cancelled)
    path = Path(path)
    if not path.is_file():
        raise DebInspectionError("Lokale Paketdatei nicht gefunden oder keine reguläre Datei.")
    with path.open("rb") as file:
        info = os.fstat(file.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise DebInspectionError("Keine reguläre Paketdatei.")
        result = _inspect_stream(file, info.st_size, path.name, cancelled)
        after = os.fstat(file.fileno())
        if (info.st_size, info.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise DebInspectionError("Paketdatei wurde während der Inspektion geändert.")
        return result


def inspect_deb_bytes(data, filename, cancelled):
    """Same read-only parser for a verified in-memory remote artifact."""
    _check(cancelled)
    with io.BytesIO(data) as file:
        return _inspect_stream(file, len(data), filename, cancelled)


def _inspect_stream(file, size, filename, cancelled):
    control_member, data_member = _members(file, size, cancelled)
    control = None
    controls = []
    with _tar(file, control_member, 8 * 1024**2, cancelled) as archive:
        for member in archive:
            _check(cancelled)
            if len(controls) >= 256:
                raise DebInspectionError("Zu viele Steuerdateien.")
            controls.append(_entry(member))
            if member.name.removeprefix("./") == "control":
                if control is not None or not member.isfile() or not 0 < member.size <= 65536:
                    raise DebInspectionError("Control-Datei ist nicht eindeutig lesbar.")
                raw = archive.extractfile(member).read()
                try:
                    control = raw.decode("utf-8")
                except UnicodeError:
                    raise DebInspectionError("Control-Datei ist kein UTF-8-Text.") from None
                if "\x00" in control:
                    raise DebInspectionError("Control-Datei enthält Binärdaten.")
    if control is None:
        raise DebInspectionError("Control-Datei fehlt.")
    entries, complete = [], True
    try:
        with _tar(file, data_member, 256 * 1024**2, cancelled) as archive:
            for member in archive:
                _check(cancelled)
                if len(entries) >= 10000:
                    complete = False
                    break
                entries.append(_entry(member))
    except _Limit:
        complete = False
    return DebInspection(filename, size, control, tuple(controls), tuple(entries), complete)
