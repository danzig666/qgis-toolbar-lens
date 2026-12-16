"""Run with python-qgis -B test_lens.py and QT_QPA_PLATFORM=offscreen."""
import os
import tempfile
import unittest
from unittest.mock import Mock, patch

from qgis.core import Qgis
from qgis.PyQt.QtCore import Qt, QEvent, QPoint, QPointF
from qgis.PyQt.QtGui import QDragEnterEvent, QDropEvent, QMouseEvent
from qgis.PyQt.QtTest import QTest
from qgis.PyQt.QtWidgets import QApplication, QMainWindow, QMenu, QMessageBox, QToolButton
from layout import Layout
import __init__ as plugin


class LensTests(unittest.TestCase):
    def setUp(self):
        settings = patch("layout.QSettings")
        self.addCleanup(settings.stop)
        self.settings = settings.start().return_value
        self.settings.value.return_value = "{}"
        self.win = QMainWindow()
        self.bar = self.win.addToolBar("Navigation")
        self.button = self.bar.widgetForAction(self.bar.addAction("Zoom"))
        self.win.show()
        iface = Mock()
        iface.mainWindow.return_value = self.win
        self.lens = plugin.classFactory(iface)
        self.lens.initGui()
        self.addCleanup(self.win.close)
        self.addCleanup(self.lens.unload)
        self.controller = self.lens.controller
        self.model = self.controller.model
        self.ui = self.enter_mock("QApplication")
        self.cursor = self.enter_mock("QCursor")
        self.ui.activePopupWidget.return_value = None
        self.ui.widgetAt.return_value = None

    def enter_mock(self, name):
        mock = patch.object(plugin, name)
        self.addCleanup(mock.stop)
        return mock.start()

    def test_rename(self):
        self.lens.open()
        self.bar.setWindowTitle("Map tools")
        self.lens.tick()
        self.assertEqual(self.lens.names.item(0).text(), "Map tools")

    def test_reopen_empty(self):
        self.lens.open()
        self.lens.dialog.close()
        self.bar.hide()
        self.lens.open()
        self.assertEqual(self.lens.names.count(), 0)

    def test_hover(self):
        self.lens.action.trigger()
        self.ui.widgetAt.return_value = self.button
        self.lens.tick()
        names = self.lens.names
        self.assertEqual(names.currentItem().text(), "Navigation")
        self.assertEqual(self.lens.frame.parentWidget(), self.bar)
        self.ui.widgetAt.return_value = None
        self.lens.tick()
        self.assertIsNone(self.lens.frame)
        self.ui.widgetAt.return_value = names.viewport()
        point = names.visualItemRect(names.item(0)).center()
        self.cursor.pos.return_value = names.viewport().mapToGlobal(point)
        self.lens.tick()
        self.assertEqual(self.lens.frame.parentWidget(), self.bar)
        self.lens.dialog.close()
        self.assertIsNone(self.lens.frame)

    def test_unrelated_menu(self):
        menu = QMenu(self.win)
        action = menu.addAction("Navigation")
        action.setCheckable(True)
        menu.show()
        self.addCleanup(menu.close)
        self.ui.activePopupWidget.return_value = menu
        self.cursor.pos.return_value = menu.mapToGlobal(menu.actionGeometry(action).center())
        self.lens.tick()
        self.assertIsNone(self.lens.frame)

    def test_menu(self):
        menu = QMenu(self.win)
        action = self.bar.toggleViewAction()
        menu.addAction(action)
        menu.show()
        self.addCleanup(menu.close)
        self.ui.activePopupWidget.return_value = menu
        self.cursor.pos.return_value = menu.mapToGlobal(menu.actionGeometry(action).center())
        self.lens.tick()
        self.assertEqual(self.lens.frame.parentWidget(), self.bar)
        self.bar.hide()
        self.lens.tick()
        self.assertIsNone(self.lens.frame)

    def test_edit_shortcuts(self):
        action = self.bar.actions()[0]
        triggered = Mock()
        action.triggered.connect(triggered)
        self.lens.manage.trigger()
        editor = self.controller.editor
        editor.edit.setChecked(True)
        QTest.mouseClick(self.button, Qt.MouseButton.LeftButton)
        triggered.assert_not_called()
        self.assertEqual(self.bar.actions(), [])
        item = editor.groups["Navigation"].child(0)
        self.assertEqual(item.checkState(0), Qt.CheckState.Unchecked)
        item.setCheckState(0, Qt.CheckState.Checked)
        self.assertEqual(self.bar.actions(), [action])
        editor.close()
        self.assertFalse(editor.edit.isChecked())
        QApplication.processEvents()
        button = self.bar.widgetForAction(action)
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        triggered.assert_called_once()
        QTest.mouseClick(button, Qt.MouseButton.RightButton, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(self.bar.actions(), [])

    def test_context_menu(self):
        menu = self.win.createPopupMenu()
        menu.show()
        self.addCleanup(menu.close)
        self.assertIn(self.lens.manage, menu.actions())
        self.assertIn(self.lens.edit, menu.actions())
        self.assertIn(self.lens.restore, menu.actions())
        menu.hide()
        menu.show()
        self.assertEqual(menu.actions().count(self.lens.manage), 1)
        unrelated = QMenu(self.win)
        unrelated.addAction("Navigation")
        unrelated.show()
        self.addCleanup(unrelated.close)
        self.assertNotIn(self.lens.manage, unrelated.actions())

    def test_temporary_restore_expires_without_saving(self):
        zoom = self.bar.actions()[0]
        pan = self.bar.addAction("Pan")
        other = self.win.addToolBar("Other")
        select = other.addAction("Select")
        self.model.scan()
        key = ("Navigation", "Zoom")
        self.model.move(key, "Other", 0)
        self.model.toggle(key)
        self.model.toggle(("Navigation", "Pan"))
        self.settings.setValue.reset_mock()
        timer = self.controller.restore_timer
        self.assertEqual(timer.interval(), 180_000)
        self.assertTrue(timer.isSingleShot())
        timer.setInterval(50)
        self.lens.restore.trigger()
        self.assertTrue(timer.isActive())
        self.controller.sync()
        self.assertEqual(self.bar.actions(), [pan])
        self.assertEqual(other.actions(), [zoom, select])
        QTest.qWait(120)
        self.assertFalse(self.lens.restore.isChecked())
        self.assertEqual(self.bar.actions(), [])
        self.assertEqual(other.actions(), [select])
        self.settings.setValue.assert_not_called()

    def test_temporary_restore_can_end_early(self):
        self.model.scan()
        self.model.toggle(("Navigation", "Zoom"))
        self.lens.edit.trigger()
        self.lens.restore.trigger()
        self.assertFalse(self.lens.edit.isChecked())
        self.lens.restore.trigger()
        self.assertFalse(self.controller.restore_timer.isActive())
        self.assertEqual(self.bar.actions(), [])
        self.lens.restore.trigger()
        self.lens.edit.trigger()
        self.assertFalse(self.lens.restore.isChecked())
        self.assertEqual(self.bar.actions(), [])

    def test_edit_appearance_and_cleanup(self):
        self.win.resize(800, 400)
        self.button.setCursor(Qt.CursorShape.CrossCursor)
        before = self.button.geometry()
        self.lens.edit.trigger()
        c = self.controller
        self.assertTrue(c.banner.isVisible())
        self.assertTrue(c.overlays[self.bar].isVisible())
        self.assertTrue(c.overlays[self.bar].testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents))
        self.assertEqual(self.button.geometry(), before)
        self.assertEqual(self.button.cursor().shape(), Qt.CursorShape.OpenHandCursor)
        other = self.win.addToolBar("Late")
        other.addAction("Print")
        c.sync()
        self.assertIn(other, c.overlays)
        self.win.resize(700, 350)
        QApplication.processEvents()
        self.assertEqual(c.overlays[self.bar].geometry(), self.bar.rect())
        self.assertTrue(self.win.rect().contains(c.banner.geometry()))
        c.finish.click()
        self.assertFalse(c.banner.isVisible())
        self.assertFalse(c.overlays)
        self.assertEqual(self.button.cursor().shape(), Qt.CursorShape.CrossCursor)

    def test_drag_on_live_toolbars(self):
        first = self.bar.actions()[0]
        second = self.bar.addAction("Pan")
        other = self.win.addToolBar("Other")
        target = other.addAction("Select")
        other.setAcceptDrops(False)
        self.win.resize(700, 300)
        self.lens.edit.trigger()
        self.assertFalse(self.controller.editor.isVisible())
        left = Qt.MouseButton.LeftButton
        none = Qt.KeyboardModifier.NoModifier

        def drag_to(bar, action, after):
            QApplication.processEvents()
            button = self.bar.widgetForAction(first)
            QTest.mousePress(button, left)
            point = button.rect().center() + QPoint(QApplication.startDragDistance() + 1, 0)
            move = QMouseEvent(QEvent.Type.MouseMove, QPointF(point), QPointF(button.mapToGlobal(point)),
                               Qt.MouseButton.NoButton, left, none)
            with patch("editor.QDrag") as drag:
                QApplication.sendEvent(button, move)
                drag.return_value.exec.assert_called_once()
                self.assertGreater(drag.return_value.setPixmap.call_args.args[0].width(), button.width())
                self.assertIsNone(self.controller.overlays[self.bar].source)
            self.assertFalse(other.acceptDrops())
            self.assertEqual(self.bar.actions(), [first, second])
            # Deliver native enter/drop events at the requested side of the button.
            self.controller.drag_key = ("Navigation", "Zoom")
            data = drag.return_value.setMimeData.call_args.args[0]
            rect = bar.actionGeometry(action)
            pos = QPoint(rect.right() - 2 if after else rect.left() + 2, rect.center().y())
            args = (Qt.DropAction.MoveAction, data, left, none)
            enter = QDragEnterEvent(pos, *args)
            self.controller.eventFilter(bar, enter)
            self.assertTrue(enter.isAccepted())
            self.assertTrue(self.controller.marker.isVisible())
            self.assertTrue(self.controller.overlays[bar].target)
            drop = QDropEvent(QPointF(pos), *args)
            self.controller.eventFilter(bar, drop)
            self.assertTrue(drop.isAccepted())
            self.assertIsNone(self.controller.marker)
            self.assertFalse(self.controller.overlays[bar].target)
            self.controller.drag_key = None

        drag_to(self.bar, second, True)
        self.assertEqual(self.bar.actions(), [second, first])
        self.model.reset("Navigation")
        drag_to(other, target, False)
        self.assertEqual(other.actions(), [first, target])
        self.assertEqual(self.bar.actions(), [second])
        QTest.keyClick(self.win, Qt.Key.Key_Escape)
        self.assertFalse(self.lens.edit.isChecked())

    def test_shared_action(self):
        action = self.bar.actions()[0]
        other = self.win.addToolBar("Other")
        other.addAction(action)
        menu = QMenu(self.win)
        menu.addAction(action)
        self.model.scan()
        key = ("Navigation", "Zoom")
        self.assertFalse(self.model.move(key, "Other", 0))
        self.model.toggle(key)
        self.assertEqual(self.bar.actions(), [])
        self.assertEqual(other.actions(), [action])
        self.assertTrue(action.isVisible())
        self.assertIn(action, menu.actions())

    def test_move_reload_reset(self):
        first = self.bar.actions()[0]
        pan = self.bar.addAction("Pan")
        third = self.bar.addAction("Identify")
        other = self.win.addToolBar("Third party")
        target = other.addAction("Select")
        self.model.scan()
        key = ("Navigation", "Pan")
        self.model.move(key, "Third party", 0)
        self.assertEqual(other.actions(), [pan, target])
        self.model.toggle(key)
        self.assertEqual(other.actions(), [target])
        self.settings.value.return_value = self.settings.setValue.call_args.args[1]
        self.model.render(self.model.original, set())
        restored = Layout(self.lens.toolbars)
        restored.scan()
        self.assertEqual(self.bar.actions(), [first, third])
        self.assertIn(key, restored.hidden)
        restored.toggle(key)
        self.assertEqual(other.actions(), [pan, target])
        restored.reset("Navigation")
        self.assertEqual(self.bar.actions(), [first, pan, third])
        self.assertEqual(other.actions(), [target])
        self.assertEqual(restored.saved, {})

    def test_reorder_and_separator_cleanup(self):
        first = self.bar.actions()[0]
        sep = self.bar.addSeparator()
        pan = self.bar.addAction("Pan")
        self.model.scan()
        key = ("Navigation", "Pan")
        self.model.toggle(key)
        self.assertEqual(self.bar.actions(), [first])
        self.model.toggle(key)
        self.assertEqual(self.bar.actions(), [first, sep, pan])
        self.model.move(key, "Navigation", 0)
        self.assertEqual(self.bar.actions(), [pan, first])
        self.model.save({})
        self.assertEqual(self.bar.actions(), [first, sep, pan])

    def test_widget_action_and_late_toolbar(self):
        button = QToolButton()
        button.setObjectName("Tools")
        action = self.bar.addWidget(button)
        self.model.scan()
        self.model.save({"Late": [["Navigation", "Tools", False]]})
        self.assertIn(action, self.bar.actions())
        other = self.win.addToolBar("Late")
        self.model.scan()
        self.assertEqual(other.widgetForAction(action), button)
        self.model.reset("Late")
        self.assertEqual(self.bar.widgetForAction(action), button)

    def test_invalid_layout(self):
        for data in ('null', '{"bar": [true]}', '{"bar": [["a", "b", 1]]}',
                     '{"x":[["a","b",true]], "y":[["a","b",false]]}'):
            with self.assertRaises(ValueError):
                Layout.decode(data)

    def test_share_layout(self):
        self.controller.open()
        editor = self.controller.editor
        self.model.toggle(("Navigation", "Zoom"))
        with tempfile.TemporaryDirectory() as folder, patch("editor.QFileDialog") as files:
            path = os.path.join(folder, "buttons.json")
            files.getSaveFileName.return_value = path, ""
            editor.export_file()
            self.model.save({})
            self.assertEqual(len(self.bar.actions()), 1)
            files.getOpenFileName.return_value = path, ""
            with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
                editor.import_file()
            self.assertEqual(self.bar.actions(), [])
            self.assertEqual(editor.groups["Navigation"].child(0).checkState(0), Qt.CheckState.Unchecked)


if __name__ == "__main__":
    print(Qgis.QGIS_VERSION)
    app = QApplication([])
    unittest.main()
