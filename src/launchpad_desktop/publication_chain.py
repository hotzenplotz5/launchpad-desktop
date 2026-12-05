"""Read exact source publication relationships, never infer recipe provenance."""
from dataclasses import replace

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
