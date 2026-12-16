"""Run with python-qgis -B test_lens.py and QT_QPA_PLATFORM=offscreen."""
import unittest
from unittest.mock import Mock, patch

from qgis.core import Qgis
from qgis.PyQt.QtWidgets import QApplication, QMainWindow, QMenu
import __init__ as plugin


class LensTests(unittest.TestCase):
    def setUp(self):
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


if __name__ == "__main__":
    print(Qgis.QGIS_VERSION)
    app = QApplication([])
    unittest.main()
