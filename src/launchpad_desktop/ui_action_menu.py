"""Keep the existing operation owners while reducing visible toolbars."""
from PySide6.QtWidgets import QMenu, QPushButton, QWidget

from .i18n import tr
from .ui_help import set_help


def fill_menu(menu, buttons):
    menu.clear()
    for button in buttons:
        action = menu.addAction(button.text())
        action.setEnabled(button.isEnabled())
        action.setToolTip(button.toolTip())
        action.triggered.connect(button.click)


def button_menu(label, buttons, parent):
    # Hidden real buttons preserve existing signal connections and permissions.
    storage = QWidget(parent)
    storage.hide()
    for button in buttons:
        button.setParent(storage)
    trigger = QPushButton(label, parent)
    menu = QMenu(trigger)
    trigger.setMenu(menu)
    menu.aboutToShow.connect(lambda: fill_menu(menu, buttons))
    return trigger


class ContextActionMenu:
    def __init__(self, primary_layout, secondary_layout, reset_columns, parent):
        self.row = primary_layout
        self.storage = QWidget(parent)
        self.storage.hide()
        self.buttons = []
        for layout in (primary_layout, secondary_layout):
            while layout.count():
                item = layout.takeAt(0)
                button = item.widget()
                if button is not None:
                    self.buttons.append(button)
                    button.setParent(self.storage)
        self.reset = reset_columns
        self.reset.setParent(self.storage)
        self.button = QPushButton(tr("Weitere Aktionen …"), parent)
        self.menu = QMenu(self.button)
        self.button.setMenu(self.menu)
        set_help(self.button, tr("Weitere Funktionen der aktuellen Ansicht, einschließlich Tabellenoptionen."))
        self.overflow = ()
        self.primary = ()
        self.menu.aboutToShow.connect(self.populate)

    def configure(self, primary):
        # set_view explicitly sets visibility of every managed action first.
        eligible = tuple(button for button in self.buttons if not button.isHidden())
        self.primary = tuple(button for button in primary if button in eligible)
        self.overflow = tuple(button for button in eligible if button not in self.primary)
        for button in self.buttons:
            self.row.removeWidget(button)
            if button in self.primary:
                self.row.insertWidget(self.primary.index(button), button)
                button.show()
            else:
                button.setParent(self.storage)
                button.hide()
        self.button.setEnabled(bool(self.overflow) or self.reset.isEnabled())

    def populate(self):
        fill_menu(self.menu, self.overflow)
        if self.overflow:
            self.menu.addSeparator()
        action = self.menu.addAction(self.reset.text())
        action.setEnabled(self.reset.isEnabled())
        action.triggered.connect(self.reset.click)
