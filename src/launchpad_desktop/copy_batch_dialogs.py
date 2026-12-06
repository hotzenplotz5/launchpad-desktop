"""Native dialogs for the explicit copy selection and its per-item report."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel,
    QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton, QVBoxLayout,
)

from .copy_workflow import batch_requests
from .i18n import tr


def choose_batch(parent, source, publications, selected, choices):
    dialog = QDialog(parent)
    dialog.setWindowTitle(tr("Mehrere Pakete kopieren"))
    dialog.resize(850, 620)
    layout = QVBoxLayout(dialog)
    label = QLabel(tr("Quelle: {source} · Pakete der aktuell geladenen Seite").format(source=source))
    label.setTextFormat(Qt.TextFormat.PlainText)
    layout.addWidget(label)
    listing = QListWidget()
    for i, publication in enumerate(publications):
        item = QListWidgetItem(f"{publication.name} · {publication.version} · {publication.series} / {publication.pocket}")
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        item.setCheckState(Qt.CheckState.Checked if i == selected else Qt.CheckState.Unchecked)
        listing.addItem(item)
    layout.addWidget(listing, 1)
    actions = QHBoxLayout()
    for caption, state in (("Alle auswählen", Qt.CheckState.Checked), ("Auswahl aufheben", Qt.CheckState.Unchecked)):
        button = QPushButton(tr(caption))
        def select_all(checked=False, state=state):
            for i in range(listing.count()):
                listing.item(i).setCheckState(state)
        button.clicked.connect(select_all)
        actions.addWidget(button)
    layout.addLayout(actions)
    target = QComboBox()
    target.addItems([a for a in choices.archives if a != source])
    layout.addWidget(QLabel(tr("Ziel-PPA")))
    layout.addWidget(target)
    series = QComboBox()
    preferred = publications[selected].series if 0 <= selected < len(publications) else publications[0].series
    series.addItems(list(dict.fromkeys((preferred, *(p.series for p in publications), *choices.series))))
    layout.addWidget(QLabel(tr("Gemeinsame Zielserie (Release)")))
    layout.addWidget(series)
    binaries = QCheckBox(tr("Bereits gebaute Binärpakete mitkopieren"))
    binaries.setToolTip(tr("Nur für kompatible Zielserien und Architekturen verwenden."))
    layout.addWidget(binaries)
    notice = QLabel(tr("Die Aufträge werden einzeln verarbeitet; sie sind keine atomare Transaktion. "
                       "Die Quelle bleibt unverändert. Veröffentlichung und Binärstatus werden separat geprüft."))
    notice.setWordWrap(True)
    layout.addWidget(notice)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
    submit = buttons.addButton(tr("Kopieraufträge senden"), QDialogButtonBox.ButtonRole.AcceptRole)
    def update(*_):
        count = sum(listing.item(i).checkState() == Qt.CheckState.Checked for i in range(listing.count()))
        submit.setText(tr("{count} Kopieraufträge senden").format(count=count))
        submit.setEnabled(bool(count and target.currentText() and series.currentText()))
    listing.itemChanged.connect(update)
    target.currentTextChanged.connect(update)
    series.currentTextChanged.connect(update)
    series.currentTextChanged.connect(lambda _: binaries.setChecked(False))
    update()
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return ()
    selected_rows = tuple(p for i, p in enumerate(publications)
                          if listing.item(i).checkState() == Qt.CheckState.Checked)
    return batch_requests(source, selected_rows, target.currentText(), series.currentText(), binaries.isChecked())


def show_batch_report(parent, outcomes):
    labels = {
        "accepted": "Auftrag angenommen, Veröffentlichung offen",
        "unconfirmed": "Unbestätigt – Status prüfen",
        "published": "Veröffentlichung bestätigt",
        "source_published": "Quelle veröffentlicht, Binärstatus offen",
        "not_published": "Veröffentlichung nicht bestätigt",
        "error": "Vorgang fehlgeschlagen oder unbestätigt – Status prüfen",
    }
    dialog = QDialog(parent)
    dialog.setWindowTitle(tr("Ergebnis der Paket-Kopieraufträge"))
    dialog.resize(850, 500)
    layout = QVBoxLayout(dialog)
    layout.addWidget(QLabel(tr("{count} ausgewertete Aufträge · keine pauschale Veröffentlichungsbestätigung").format(count=len(outcomes))))
    report = QPlainTextEdit()
    report.setReadOnly(True)
    lines = []
    for item in outcomes:
        r = item.request
        lines.append(f"{r.name} · {r.version}\n{r.source}/{r.from_series}/{r.from_pocket} → {r.target}/{r.to_series}/Release\n"
                     + (tr(labels[item.state]) if item.state in labels else item.state) + (f" · {item.note}" if item.note else ""))
    report.setPlainText("\n\n".join(lines))
    layout.addWidget(report, 1)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    dialog.exec()
