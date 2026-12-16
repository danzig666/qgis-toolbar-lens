# SPDX-License-Identifier: GPL-2.0-or-later
import json

from qgis.PyQt.QtCore import Qt, QEvent, QObject, QTimer, QSize, QMimeData, QPoint
from qgis.PyQt import sip
from qgis.PyQt.QtGui import QColor, QDrag, QFont, QPainter, QPen
from qgis.PyQt.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QDialog,
                                 QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu,
                                 QMessageBox, QPushButton, QToolBar, QToolButton, QWidget,
                                 QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidgetAction)
if __package__:
    from .layout import Layout, label, title
else:
    from layout import Layout, label, title


class ButtonTree(QTreeWidget):
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor
        self.setHeaderHidden(True)
        self.setIconSize(QSize(22, 22))
        self.setIndentation(18)
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setStyleSheet("QTreeView::item { padding: 5px 3px; }")

    def startDrag(self, actions):
        item = self.currentItem()
        if item and item.parent():
            drag = QDrag(self)
            drag.setMimeData(self.mimeData([item]))
            drag.setPixmap(self.viewport().grab(self.visualItemRect(item)))
            drag.exec(Qt.DropAction.MoveAction)
            drag.deleteLater()

    def dropEvent(self, event):
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        target = self.itemAt(pos)
        if event.source() != self or not target:
            event.ignore()
            return
        group = target.parent() or target
        index = group.childCount()
        if target.parent():
            index = group.indexOfChild(target)
            if pos.y() > self.visualItemRect(target).center().y():
                index += 1
        self.editor.move(group.key, index)
        event.acceptProposedAction()


class Editor(QDialog):
    def __init__(self, controller):
        super().__init__(controller.lens.win)
        self.model = controller.model
        self.setWindowTitle("Toolbar Lens · Manage buttons")
        self.setWindowIcon(controller.manage.icon())
        self.resize(580, 650)
        box = QVBoxLayout(self)
        box.setContentsMargins(16, 16, 16, 16)
        box.setSpacing(10)
        heading = QLabel("Toolbar buttons")
        font = QFont(heading.font())
        font.setPointSizeF(max(13, font.pointSizeF() + 4))
        font.setBold(True)
        heading.setFont(font)
        box.addWidget(heading)
        box.addWidget(QLabel("Uncheck to hide. Drag to reorder or drop on a toolbar to move there."))
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText("Find a toolbar or button…")
        self.search.textChanged.connect(self.filter)
        box.addWidget(self.search)
        self.tree = ButtonTree(self)
        self.tree.itemChanged.connect(self.toggle)
        self.tree.currentItemChanged.connect(self.selection)
        box.addWidget(self.tree, 1)

        def row():
            line = QHBoxLayout()
            box.addLayout(line)
            return line

        def button(line, text, slot=None):
            btn = QPushButton(text)
            btn.setAutoDefault(False)
            if slot:
                btn.clicked.connect(slot)
            line.addWidget(btn)
            return btn

        line = row()
        self.up = button(line, "↑ Up", lambda: self.step(-1))
        self.down = button(line, "↓ Down", lambda: self.step(1))
        self.transfer = button(line, "Move to")
        self.destinations = QMenu(self.transfer)
        self.destinations.aboutToShow.connect(self.populate)
        self.transfer.setMenu(self.destinations)
        line.addStretch()
        self.reset = button(line, "Reset toolbar", self.reset_bar)
        self.edit = QCheckBox("Edit mode · Drag buttons on QGIS toolbars or click to hide")
        self.edit.setStyleSheet("QCheckBox:checked { font-weight: bold; }")
        self.edit.toggled.connect(self.instructions)
        box.addWidget(self.edit)
        self.hint = QLabel()
        self.instructions(False)
        box.addWidget(self.hint)
        line = row()
        options = button(line, "Layout")
        menu = QMenu(options)
        menu.addAction("Export layout…").triggered.connect(self.export_file)
        menu.addAction("Import layout…").triggered.connect(self.import_file)
        menu.addSeparator()
        menu.addAction("Reset all toolbars…").triggered.connect(self.reset_all)
        options.setMenu(menu)
        line.addStretch()
        button(line, "Done", self.accept)
        self.finished.connect(lambda: self.edit.setChecked(False))

    def instructions(self, editing):
        if self.model.show_all:
            self.hint.setText("All buttons are temporarily visible. Checkboxes show saved visibility.")
            return
        self.hint.setText("Drop at the amber line. Press Esc to finish editing." if editing
                          else "Changes save automatically. Ctrl + right-click also hides a button.")

    def refresh(self, focus=None):
        current = self.tree.currentItem()
        if focus is None and current:
            focus = current.key
        expanded = {name for name, group in getattr(self, "groups", {}).items() if group.isExpanded()}
        self.tree.blockSignals(True)
        self.tree.clear()
        self.groups = {}
        selected = None
        for name in sorted(self.model.bars, key=lambda n: title(self.model.bars[n]).casefold()):
            bar = self.model.bars[name]
            group = QTreeWidgetItem(self.tree, [title(bar)])
            group.key = name
            group.setToolTip(0, name)
            self.groups[name] = group
            font = group.font(0)
            font.setBold(True)
            group.setFont(0, font)
            group.setBackground(0, self.palette().alternateBase())
            group.setFlags(group.flags() & ~Qt.ItemFlag.ItemIsDragEnabled)
            group.setExpanded(name in expanded or focus == name)
            if focus == name:
                selected = group
            for key in self.model.rows[name]:
                action = self.model.actions[key]
                item = QTreeWidgetItem(group, [label(action)])
                item.key = key
                icon = action.icon()
                if icon.isNull() and isinstance(action, QWidgetAction):
                    widget = action.defaultWidget()
                    if isinstance(widget, QToolButton):
                        icon = widget.icon()
                item.setIcon(0, icon)
                item.setToolTip(0, action.toolTip() or label(action))
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsDropEnabled)
                item.setCheckState(0, Qt.CheckState.Unchecked if key in self.model.hidden else Qt.CheckState.Checked)
                if key == focus:
                    selected = item
                    group.setExpanded(True)
        self.filter(self.search.text())
        if selected:
            self.tree.setCurrentItem(selected)
            self.tree.scrollToItem(selected)
        self.tree.blockSignals(False)
        self.selection()

    def filter(self, text):
        text = text.strip().casefold()
        for group in self.groups.values():
            match = text in group.text(0).casefold()
            found = match
            for i in range(group.childCount()):
                child = group.child(i)
                show = match or text in child.text(0).casefold()
                child.setHidden(not show)
                found |= show
            group.setHidden(not found)
            if text and found:
                group.setExpanded(True)
        self.selection()

    def selection(self):
        item = self.tree.currentItem()
        group = item and (item.parent() or item)
        active = bool(group and not group.isHidden() and not item.isHidden())
        button = active and bool(item.parent())
        self.transfer.setEnabled(button)
        self.up.setEnabled(button and group.indexOfChild(item) > 0)
        self.down.setEnabled(button and group.indexOfChild(item) < group.childCount()-1)
        self.reset.setEnabled(active)

    def toggle(self, item):
        if item.parent():
            self.model.toggle(item.key)

    def step(self, direction):
        item = self.tree.currentItem()
        group = item.parent()
        self.move(group.key, group.indexOfChild(item) + (-1 if direction < 0 else 2))

    def populate(self):
        self.destinations.clear()
        current = self.tree.currentItem().parent()
        for name, group in self.groups.items():
            if group != current:
                self.destinations.addAction(group.text(0)).triggered.connect(
                    lambda checked=False, n=name: self.move(n, len(self.model.rows[n])))

    def move(self, dest, index):
        key = self.tree.currentItem().key
        if not self.model.move(key, dest, index):
            QMessageBox.information(self, "Toolbar Lens", "That command is already on this toolbar.")
            return
        self.search.clear()
        self.refresh(key)

    def reset_bar(self):
        item = self.tree.currentItem()
        name = (item.parent() or item).key
        self.model.reset(name)
        self.refresh(name)

    def reset_all(self):
        if QMessageBox.question(self, "Toolbar Lens", "Restore all buttons to their original toolbars and positions?") == QMessageBox.StandardButton.Yes:
            self.model.save({})
            self.refresh()

    def export_file(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export layout", "toolbar-lens.json", "JSON (*.json)")
        if path:
            try:
                with open(path, "w", encoding="utf-8") as file:
                    json.dump({"toolbarLens": 2, "layout": self.model.saved}, file, indent=2)
            except OSError as error:
                QMessageBox.warning(self, "Export failed", str(error))

    def import_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import layout", "", "JSON (*.json)")
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as file:
                data = json.load(file)
            if not isinstance(data, dict) or data.get("toolbarLens") != 2:
                raise ValueError
            layout = Layout.decode(json.dumps(data["layout"]))
        except (OSError, ValueError, KeyError):
            QMessageBox.warning(self, "Import failed", "Choose a valid Toolbar Lens 2 layout file.")
            return
        if QMessageBox.question(self, "Toolbar Lens", "Replace the current layout with the imported one?") == QMessageBox.StandardButton.Yes:
            self.model.save(layout)
            self.refresh()


class EditOverlay(QWidget):
    """Paint above the toolbar without changing its style or button geometry."""
    def __init__(self, bar):
        super().__init__(bar)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.cursors = {}
        self.source = None
        self.target = False
        self.refresh()

    def release_moved_buttons(self):
        for button in list(self.cursors):
            if sip.isdeleted(button) or button.parentWidget() != self.parentWidget():
                self.restore_cursor(button)

    def refresh(self):
        bar = self.parentWidget()
        buttons = {bar.widgetForAction(a) for a in bar.actions()}
        buttons = {b for b in buttons if isinstance(b, QToolButton)}
        for button in self.cursors.keys() - buttons:
            self.restore_cursor(button)
        for button in buttons - self.cursors.keys():
            self.cursors[button] = button.cursor() if button.testAttribute(Qt.WidgetAttribute.WA_SetCursor) else None
            button.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setGeometry(bar.rect())
        self.raise_()
        self.show()
        self.update()

    def restore_cursor(self, button):
        cursor = self.cursors.pop(button)
        if not sip.isdeleted(button) and button.cursor().shape() == Qt.CursorShape.OpenHandCursor:
            if cursor is None:
                button.unsetCursor()
            else:
                button.setCursor(cursor)

    def dispose(self):
        for button in list(self.cursors):
            self.restore_cursor(button)
        self.hide()
        self.deleteLater()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QColor(225, 181, 100, 80 if self.target else 25))
        painter.setPen(QPen(QColor("#ce953e"), 3 if self.target else 2))
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 4, 4)
        for button in self.cursors:
            if sip.isdeleted(button) or not button.isVisible() or button.parentWidget() != self.parentWidget():
                continue
            rect = button.geometry().adjusted(1, 1, -1, -1)
            if button == self.source:
                painter.setBrush(QColor(30, 36, 44, 125))
                painter.setPen(QPen(QColor("#e5b769"), 2, Qt.PenStyle.DashLine))
            elif button.underMouse():
                painter.setBrush(QColor(225, 181, 100, 75))
                painter.setPen(QPen(QColor("#ce953e"), 2))
            else:
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(QPen(QColor(172, 125, 53, 160), 1))
            painter.drawRoundedRect(rect, 4, 4)
        painter.end()


class Controller(QObject):
    mime = "application/x-toolbar-lens-button"

    def __init__(self, lens, manage):
        super().__init__(manage)
        self.lens = lens
        self.manage = manage
        self.model = Layout(lens.toolbars)
        self.editor = Editor(self)
        self.context = None
        self.pressed = None
        self.start = None
        self.drag_key = None
        self.marker = None
        self.overlays = {}
        self.banner = QFrame(lens.win)
        self.banner.setObjectName("ToolbarLensEdit")
        self.banner.setStyleSheet("""
            QFrame#ToolbarLensEdit { background: #222b36; border: 2px solid #dba85a; border-radius: 9px; }
            QLabel { color: white; background: transparent; border: none; }
            QLabel#mode { color: #f2ca89; font-size: 15px; font-weight: bold; }
            QPushButton { background: #e8b96d; color: #1b222c; border: none;
                          border-radius: 5px; padding: 9px 14px; font-weight: bold; }
            QPushButton:hover { background: #f5d399; }
        """)
        row = QHBoxLayout(self.banner)
        row.setContentsMargins(16, 11, 12, 11)
        row.setSpacing(18)
        message = QVBoxLayout()
        message.setSpacing(3)
        heading = QLabel("TOOLBAR EDIT MODE")
        heading.setObjectName("mode")
        message.addWidget(heading)
        self.instructions = QLabel("Drag to move  ·  Click to hide")
        message.addWidget(self.instructions)
        row.addLayout(message)
        self.finish = QPushButton("Done  (Esc)")
        row.addWidget(self.finish)
        self.banner.hide()
        self.finish.clicked.connect(lambda: lens.edit.setChecked(False))
        lens.edit.toggled.connect(self.editor.edit.setChecked)
        self.editor.edit.toggled.connect(lens.edit.setChecked)
        self.editor.edit.toggled.connect(self.editing)
        self.pending = QTimer(self)
        self.pending.setSingleShot(True)
        self.pending.timeout.connect(self.sync)
        self.restore_timer = QTimer(self)
        self.restore_timer.setSingleShot(True)
        self.restore_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.restore_timer.setInterval(180_000)
        self.restore_timer.timeout.connect(lambda: lens.restore.setChecked(False))
        lens.restore.toggled.connect(self.restore_buttons)
        self.manage.triggered.connect(self.open)
        QApplication.instance().installEventFilter(self)
        self.pending.start(0)

    def restore_buttons(self, enabled):
        if enabled:
            self.lens.edit.setChecked(False)
            self.restore_timer.start()
        else:
            self.restore_timer.stop()
        self.lens.restore.setText("End temporary restore" if enabled else "Restore all buttons for 3 minutes")
        self.model.show_all = enabled
        self.editor.instructions(self.editor.edit.isChecked())
        self.sync()

    def sync(self):
        self.model.scan()
        if self.lens.edit.isChecked():
            self.refresh_overlays()
        if self.editor.isVisible():
            self.editor.refresh()

    def open(self):
        self.pending.stop()
        self.model.scan()
        bar = self.context
        name = next((n for n, b in self.model.bars.items() if b == bar), None)
        self.editor.search.clear()
        self.editor.refresh(name)
        self.editor.show()
        self.editor.raise_()

    def editing(self, enabled):
        if enabled:
            self.lens.restore.setChecked(False)
            self.refresh_overlays()
            self.position_banner()
            self.banner.show()
            self.banner.raise_()
        else:
            self.start = None
            self.banner.hide()
            self.refresh_overlays()

    def position_banner(self):
        win = self.lens.win
        self.instructions.setWordWrap(False)
        if self.banner.sizeHint().width() > win.width() - 32:
            self.instructions.setWordWrap(True)
        self.banner.adjustSize()
        self.banner.move(max(0, win.width() - self.banner.width() - 16),
                         max(0, win.height() - win.statusBar().height() - self.banner.height() - 12))

    def refresh_overlays(self):
        bars = set(self.lens.toolbars()) if self.lens.edit.isChecked() else set()
        for bar in self.overlays.keys() - bars:
            overlay = self.overlays.pop(bar)
            if not sip.isdeleted(overlay):
                overlay.dispose()
        # A QWidgetAction can reuse its button on a different toolbar.
        for overlay in self.overlays.values():
            overlay.release_moved_buttons()
        for bar in bars:
            if bar in self.overlays:
                self.overlays[bar].refresh()
            else:
                self.overlays[bar] = EditOverlay(bar)
        if self.marker and not sip.isdeleted(self.marker):
            self.marker.raise_()

    def drag(self, key, button):
        self.drag_key = key
        self.pressed = None
        drag = QDrag(self.lens.win)
        data = QMimeData()
        data.setData(self.mime, b"move")
        drag.setMimeData(data)
        preview = QFrame()
        preview.setStyleSheet("QFrame {background: #222b36; border: 2px solid #dba85a; border-radius: 7px;}"
                              "QLabel {color: white; border: none; font-weight: bold;}")
        row = QHBoxLayout(preview)
        row.setContentsMargins(7, 6, 12, 6)
        icon = QLabel()
        icon.setPixmap(button.grab())
        row.addWidget(icon)
        caption = QLabel()
        caption.setTextFormat(Qt.TextFormat.PlainText)
        caption.setText(caption.fontMetrics().elidedText(label(self.model.actions[key]), Qt.TextElideMode.ElideRight, 200))
        row.addWidget(caption)
        preview.adjustSize()
        drag.setPixmap(preview.grab())
        drag.setHotSpot(QPoint(-12, -14))
        overlay = self.overlays.get(button.parentWidget())
        if overlay:
            overlay.source = button
            overlay.update()
        changed = [b for b in self.model.bars.values() if not b.acceptDrops()]
        for bar in changed:
            bar.setAcceptDrops(True)
        try:
            drag.exec(Qt.DropAction.MoveAction)
        finally:
            if overlay and not sip.isdeleted(overlay):
                overlay.source = None
                overlay.update()
            self.clear_marker()
            self.drag_key = None
            for bar in changed:
                if not sip.isdeleted(bar):
                    bar.setAcceptDrops(False)
            drag.deleteLater()

    def clear_marker(self):
        if self.marker and not sip.isdeleted(self.marker):
            overlay = self.overlays.get(self.marker.parentWidget())
            if overlay:
                overlay.target = False
                overlay.update()
            self.marker.hide()
            self.marker.deleteLater()
        self.marker = None

    def insertion(self, bar, name, pos):
        horizontal = bar.orientation() == Qt.Orientation.Horizontal
        rtl = horizontal and bar.layoutDirection() == Qt.LayoutDirection.RightToLeft
        point = pos.x() if horizontal else pos.y()
        keys = self.model.rows[name]
        edge = bar.width() - 4 if rtl else 4
        index = len(keys)
        for i, key in enumerate(keys):
            action = self.model.actions[key]
            widget = bar.widgetForAction(action)
            if not widget or not widget.isVisible():
                continue
            rect = bar.actionGeometry(action)
            low, high = (rect.left(), rect.right()) if horizontal else (rect.top(), rect.bottom())
            if (point < (low + high) / 2) != rtl:
                edge = high if rtl else low
                index = i
                break
            edge = low if rtl else high
            index = i + 1
        if self.marker is None or self.marker.parentWidget() != bar:
            self.clear_marker()
            self.marker = QWidget(bar)
            self.marker.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            self.marker.setStyleSheet("background: #ce953e; border: 2px solid #222b36; border-radius: 4px;")
            if bar in self.overlays:
                self.overlays[bar].target = True
                self.overlays[bar].update()
        if horizontal:
            self.marker.setGeometry(edge - 4, 0, 8, bar.height())
        else:
            self.marker.setGeometry(0, edge - 4, bar.width(), 8)
        self.marker.raise_()
        self.marker.show()
        return index

    def drop_event(self, bar, event):
        if event.type() == QEvent.Type.DragLeave:
            self.clear_marker()
            return True
        if not event.mimeData().hasFormat(self.mime):
            return False
        name = next((n for n, b in self.model.bars.items() if b == bar), None)
        key = self.drag_key
        if (name is None or key not in self.model.actions or
                any(k != key and self.model.actions[k] == self.model.actions[key] for k in self.model.rows[name])):
            self.clear_marker()
            event.ignore()
            return True
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        index = self.insertion(bar, name, pos)
        event.setDropAction(Qt.DropAction.MoveAction)
        event.accept()
        if event.type() == QEvent.Type.Drop:
            self.clear_marker()
            self.model.move(key, name, index)
            if self.editor.isVisible():
                self.editor.refresh(key)
        return True

    def eventFilter(self, obj, event):
        kind = event.type()
        types = QEvent.Type
        if self.lens.edit.isChecked():
            if kind == types.Resize and obj == self.lens.win:
                self.position_banner()
            elif kind == types.Resize and obj in self.overlays:
                self.overlays[obj].setGeometry(obj.rect())
            elif kind in (types.Enter, types.Leave) and isinstance(obj, QToolButton):
                overlay = self.overlays.get(obj.parentWidget())
                if overlay:
                    overlay.update()
        if self.drag_key and isinstance(obj, QToolBar) and kind in (
                types.DragEnter, types.DragMove, types.DragLeave, types.Drop):
            return self.drop_event(obj, event)
        if kind == types.KeyPress and event.key() == Qt.Key.Key_Escape and self.lens.edit.isChecked():
            self.lens.edit.setChecked(False)
            return True
        if kind in (types.MouseMove, types.MouseButtonRelease) and not isinstance(obj, QWidget):
            return False
        if kind == types.MouseMove and self.start and event.buttons() & Qt.MouseButton.LeftButton:
            key, button, origin = self.start
            point = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            if (point - origin).manhattanLength() >= QApplication.startDragDistance():
                self.start = None
                if not sip.isdeleted(button):
                    self.drag(key, button)
            return True
        if kind == types.ChildRemoved and obj == self.lens.win:
            if any(b == event.child() for b in self.model.bars.values()):
                self.pending.start(80)
            return False
        if kind in (types.ActionAdded, types.ActionRemoved, types.Show, types.ParentChange):
            if isinstance(obj, QToolBar) and (obj.parentWidget() == self.lens.win or obj in self.model.bars.values()):
                self.pending.start(80)
            elif kind == types.Show and isinstance(obj, QMenu):
                actions = obj.actions()
                if self.manage not in actions and any(b.toggleViewAction() in actions for b in self.lens.toolbars()):
                    obj.insertAction(actions[0], self.manage)
                    obj.insertAction(actions[0], self.lens.edit)
                    obj.insertAction(actions[0], self.lens.restore)
                    obj.insertAction(actions[0], self.lens.separator)
            return False
        if kind == types.MouseButtonRelease and event.button() == self.pressed:
            self.pressed = None
            if self.start:
                key, _, _ = self.start
                self.start = None
                if key in self.model.actions:
                    self.model.toggle(key)
                    if self.editor.isVisible():
                        self.editor.refresh(key)
            return True
        if kind not in (types.ContextMenu, types.MouseButtonPress, types.MouseButtonDblClick):
            return False
        if kind != types.ContextMenu:
            quick = event.button() == Qt.MouseButton.RightButton and event.modifiers() & Qt.KeyboardModifier.ControlModifier
            editing = event.button() == Qt.MouseButton.LeftButton and self.editor.edit.isChecked()
            if not (quick or editing):
                return False
        if not isinstance(obj, (QToolButton, QToolBar)):
            return False
        bar = obj if isinstance(obj, QToolBar) else obj.parentWidget()
        if not isinstance(bar, QToolBar) or bar.parentWidget() != self.lens.win:
            return False
        if kind == types.ContextMenu:
            self.context = bar
            return bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        action = bar.actionAt(obj.mapTo(bar, event.pos()))
        if not action or action.isSeparator():
            return False
        self.pressed = event.button()
        if kind == types.MouseButtonPress:
            self.model.scan()
            key = next((k for k, a in self.model.actions.items()
                        if a == action and self.model.bars[self.model.location[k]] == bar), None)
            if key and editing:
                point = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
                self.start = key, bar.widgetForAction(action), point
            elif key:
                self.lens.restore.setChecked(False)
                if key not in self.model.hidden:
                    self.model.toggle(key)
                if self.editor.isVisible():
                    self.editor.refresh(key)
        return True

    def stop(self):
        QApplication.instance().removeEventFilter(self)
        self.restore_timer.stop()
        self.lens.edit.setChecked(False)
        self.banner.deleteLater()
        self.pending.stop()
        self.editor.close()
        self.editor.deleteLater()
        self.model.scan()
        self.model.render(self.model.original, set())
