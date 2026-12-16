# SPDX-License-Identifier: GPL-2.0-or-later
from pathlib import Path

from qgis.PyQt.QtCore import Qt, QTimer
from qgis.PyQt.QtGui import QCursor, QIcon
from qgis.PyQt.QtWidgets import (QApplication, QDialog, QVBoxLayout, QLabel,
                                 QListWidget, QToolBar, QMenu, QWidget)
try:
    from qgis.PyQt.QtGui import QAction
except ImportError:
    from qgis.PyQt.QtWidgets import QAction

if __package__:
    from .editor import Controller
else:
    from editor import Controller


def classFactory(iface):
    return Lens(iface)


class Lens:
    def __init__(self, iface):
        self.iface = iface
        self.win = iface.mainWindow()
        self.frame = None
        self.entries = []

    def initGui(self):
        self.action = QAction("Identify toolbars…", self.win)
        self.action.triggered.connect(self.open)
        self.iface.addPluginToMenu("Toolbar Lens", self.action)
        self.manage = QAction(QIcon(str(Path(__file__).with_name("icon.png"))), "Manage toolbar buttons…", self.win)
        self.separator = QAction(self.manage)
        self.separator.setSeparator(True)
        self.edit = QAction("Edit buttons on toolbars", self.manage)
        self.edit.setCheckable(True)
        self.edit.setStatusTip("Drag to move buttons, click to hide, Esc to finish")
        self.restore = QAction("Restore all buttons for 3 minutes", self.manage)
        self.restore.setCheckable(True)
        self.iface.addPluginToMenu("Toolbar Lens", self.manage)
        self.iface.addPluginToMenu("Toolbar Lens", self.restore)
        self.controller = Controller(self, self.manage)
        self.dialog = QDialog(self.win)
        self.dialog.setWindowTitle("Toolbar Lens")
        self.dialog.resize(320, 420)
        layout = QVBoxLayout(self.dialog)
        layout.addWidget(QLabel("Point at a name or a toolbar icon.\nClose this window to finish."))
        self.names = QListWidget()
        self.names.setMouseTracking(True)
        layout.addWidget(self.names)
        self.dialog.finished.connect(lambda *_: self.mark(None))
        self.timer = QTimer(self.action)
        self.timer.timeout.connect(self.tick)
        self.timer.start(80)

    def toolbars(self):
        return [b for b in self.win.findChildren(QToolBar) if b.parentWidget() == self.win]

    def open(self):
        self.dialog.show()
        self.dialog.raise_()
        self.tick()

    def mark(self, bar):
        try:
            if self.frame and self.frame.parentWidget() != bar:
                self.frame.hide()
                self.frame.deleteLater()
                self.frame = None
        except RuntimeError:
            self.frame = None
        if bar is None:
            return
        if self.frame is None:
            self.frame = QWidget(bar)
            self.frame.setObjectName("ToolbarLensOutline")
            self.frame.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            self.frame.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
            self.frame.setStyleSheet("QWidget#ToolbarLensOutline {border: 3px solid #ce953e; background-color: rgba(225,181,100,38);}")
        self.frame.setGeometry(bar.rect())
        self.frame.raise_()
        self.frame.show()

    def tick(self):
        popup = QApplication.activePopupWidget()
        if not self.dialog.isVisible() and not isinstance(popup, QMenu):
            if self.frame is not None:
                self.mark(None)
            return
        pos = QCursor.pos()
        bars = self.toolbars()
        target = None
        if isinstance(popup, QMenu):
            action = popup.actionAt(popup.mapFromGlobal(pos))
            if action and action.isCheckable():
                target = next((b for b in bars if b.toggleViewAction() == action), None)
                # Only match labels in menus containing toolbar visibility actions.
                if target is None and any(b.toggleViewAction() in popup.actions() for b in bars):
                    label = action.text().replace('&', '').strip()
                    matches = [b for b in bars if b.windowTitle().replace('&', '').strip() == label]
                    if len(matches) == 1:
                        target = matches[0]
        if self.dialog.isVisible():
            entries = [(b, b.windowTitle() or b.objectName() or "(Unnamed)")
                       for b in bars if b.isVisible()]
            entries.sort(key=lambda entry: entry[1].casefold())
            if entries != self.entries:
                self.entries = entries
                self.names.clear()
                self.names.addItems([label for _, label in entries])
            visible = [bar for bar, _ in entries]
            if popup is None:
                widget = QApplication.widgetAt(pos)
                if widget == self.names.viewport():
                    item = self.names.itemAt(widget.mapFromGlobal(pos))
                    if item is not None:
                        target = visible[self.names.row(item)]
                else:
                    while widget is not None:
                        if widget in visible:
                            target = widget
                            break
                        widget = widget.parentWidget()
            if target in visible:
                row = visible.index(target)
                if row != self.names.currentRow():
                    self.names.setCurrentRow(row)
        self.mark(target if target is not None and target.isVisible() else None)

    def unload(self):
        self.timer.stop()
        self.controller.stop()
        self.iface.removePluginMenu("Toolbar Lens", self.restore)
        self.iface.removePluginMenu("Toolbar Lens", self.manage)
        self.manage.deleteLater()
        self.mark(None)
        self.dialog.close()
        self.dialog.deleteLater()
        self.iface.removePluginMenu("Toolbar Lens", self.action)
        self.action.deleteLater()
