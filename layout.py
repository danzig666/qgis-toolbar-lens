# SPDX-License-Identifier: GPL-2.0-or-later
"""Toolbar membership and ordering. Never change a shared QAction's visibility."""
import json

from qgis.PyQt import sip
from qgis.PyQt.QtCore import QSettings
from qgis.PyQt.QtWidgets import QToolButton, QWidgetAction


def title(bar):
    return (bar.windowTitle() or bar.objectName() or "Unnamed toolbar").replace("&", "")


def label(action):
    if action.isSeparator():
        return "Separator"
    widget = action.defaultWidget() if isinstance(action, QWidgetAction) else None
    if isinstance(widget, QToolButton) and widget.defaultAction():
        action = widget.defaultAction()
    return (action.text() or action.toolTip() or action.objectName()
            or (widget and (widget.toolTip() or widget.objectName() or widget.metaObject().className()))
            or "Unnamed button").replace("&", "").strip()


def unique(name, existing):
    key = name
    i = 1
    while key in existing:
        i += 1
        key = f"{name} #{i}"
    return key


class Layout:
    setting = "ToolbarLens/layoutV2"

    def __init__(self, toolbars):
        self.toolbars = toolbars
        self.bars = {}
        self.actions = {}
        self.original = {}
        self.location = {}
        self.detached = set()
        self.show_all = False
        self.menus = {}
        self.saved = {}
        try:
            self.saved = self.decode(QSettings().value(self.setting, "{}"))
        except (ValueError, TypeError):
            pass

    @staticmethod
    def decode(data):
        layout = json.loads(data)
        if not isinstance(layout, dict):
            raise ValueError
        seen = set()
        for rows in layout.values():
            if not isinstance(rows, list):
                raise ValueError
            for row in rows:
                if (not isinstance(row, list) or len(row) != 3
                        or not all(isinstance(s, str) and s for s in row[:2])
                        or type(row[2]) is not bool or tuple(row[:2]) in seen):
                    raise ValueError
                seen.add(tuple(row[:2]))
        return layout

    def scan(self):
        live = self.toolbars()
        for name, bar in list(self.bars.items()):
            if sip.isdeleted(bar) or bar not in live:
                del self.bars[name]
                del self.original[name]
        for bar in live:
            if bar not in self.bars.values():
                name = unique(bar.objectName() or title(bar), self.bars)
                self.bars[name] = bar
                self.original[name] = []
        current = {name: bar.actions() for name, bar in self.bars.items()}
        for key, action in list(self.actions.items()):
            dest = self.location.get(key, key[0])
            if (sip.isdeleted(action) or key not in self.original.get(key[0], [])
                    or (key not in self.detached and dest in current and action not in current[dest])):
                if key in self.original.get(key[0], []):
                    self.original[key[0]].remove(key)
                if dest != key[0] and action in current.get(dest, []):
                    self.bars[dest].removeAction(action)
                    current[dest].remove(action)
                self.detached.discard(key)
                self.menus.pop(key, None)
                self.location.pop(key, None)
                del self.actions[key]
            elif key in self.detached and action in current[key[0]]:
                self.location[key] = key[0]
        for name, items in current.items():
            known = {a: k for k, a in self.actions.items() if self.location.get(k, k[0]) == name}
            ids = {k[1] for k in self.original[name]}
            for i, action in enumerate(items):
                if action in known:
                    continue
                widget = action.defaultWidget() if isinstance(action, QWidgetAction) else None
                ident = unique(action.objectName() or (widget and widget.objectName()) or label(action), ids)
                ids.add(ident)
                key = (name, ident)
                self.actions[key] = action
                original = self.original[name]
                following = next((known[a] for a in items[i+1:] if known.get(a) in original), None)
                original.insert(original.index(following) if following else len(original), key)
        self.apply()

    def apply(self):
        self.rows = {name: [] for name in self.bars}
        self.hidden = set()
        placed = set()
        for name, rows in self.saved.items():
            if name not in self.bars:
                continue
            for source, ident, hidden in rows:
                key = (source, ident)
                if key in self.actions:
                    self.rows[name].append(key)
                    placed.add(key)
                    if hidden:
                        self.hidden.add(key)
        for name, original in self.original.items():
            self.rows[name].extend(k for k in original if k not in placed)
        self.render(self.rows, set() if self.show_all else self.hidden)
        self.location = {k: name for name, keys in self.rows.items() for k in keys}

    def render(self, rows, hidden):
        wanted = {}
        self.detached = set(self.actions)
        for name, keys in rows.items():
            visible = []
            tidy = keys != self.original[name] or any(k in hidden for k in keys)
            for key in keys:
                if key in hidden:
                    continue
                if tidy and self.actions[key].isSeparator() and (
                        not visible or self.actions[visible[-1]].isSeparator()):
                    continue
                visible.append(key)
            if tidy and visible and self.actions[visible[-1]].isSeparator():
                visible.pop()
            wanted[name] = visible
            self.detached.difference_update(visible)

        # Release widget actions at their old toolbar before inserting elsewhere.
        for name, bar in self.bars.items():
            keep = {self.actions[k] for k in wanted[name]}
            existing = {a: k for k, a in self.actions.items() if self.location.get(k, k[0]) == name}
            for action in bar.actions():
                if action not in keep and action in existing:
                    key = existing[action]
                    self.remember_menu(key, bar)
                    bar.removeAction(action)
        for name, keys in wanted.items():
            bar = self.bars[name]
            for i, key in enumerate(keys):
                action = self.actions[key]
                items = bar.actions()
                before = items[i] if i < len(items) else None
                if before == action:
                    continue
                self.remember_menu(key, bar)
                bar.insertAction(before, action)
                if key in self.menus:
                    menu, mode = self.menus[key]
                    button = bar.widgetForAction(action)
                    if not sip.isdeleted(menu) and isinstance(button, QToolButton):
                        button.setMenu(menu)
                        button.setPopupMode(mode)

    def remember_menu(self, key, bar):
        action = self.actions[key]
        button = bar.widgetForAction(action)
        if isinstance(button, QToolButton) and button.menu() and not isinstance(action, QWidgetAction):
            menu = button.menu()
            if menu.parent() == button:
                menu.setParent(self.bars[key[0]], menu.windowFlags())
            self.menus[key] = menu, button.popupMode()

    def save(self, layout):
        self.saved = layout
        QSettings().setValue(self.setting, json.dumps(layout))
        self.apply()

    def commit(self, *names):
        layout = self.saved.copy()
        # A missing destination leaves its buttons at home. Editing them here
        # must not write a second placement for the same button.
        edited = {k for name in names for k in self.rows[name]}
        for dest in layout.keys() - self.bars.keys():
            layout[dest] = [row for row in layout[dest] if tuple(row[:2]) not in edited]
        for name in names:
            keys = self.rows[name]
            rows = [[*k, k in self.hidden] for k in keys]
            for i, row in enumerate(self.saved.get(name, [])):
                if tuple(row[:2]) not in self.actions:
                    rows.insert(i, row)
            if rows == [[*k, False] for k in self.original[name]]:
                layout.pop(name, None)
            else:
                layout[name] = rows
        self.save(layout)

    def toggle(self, key):
        self.hidden.symmetric_difference_update([key])
        self.commit(self.location[key])

    def move(self, key, dest, index):
        source = self.location[key]
        if source != dest and any(self.actions[k] == self.actions[key] for k in self.rows[dest]):
            return False
        old = self.rows[source].index(key)
        self.rows[source].remove(key)
        if source == dest and old < index:
            index -= 1
        self.rows[dest].insert(index, key)
        self.commit(source, dest)
        return True

    def reset(self, name):
        # Return incoming buttons to their home slots and reclaim outgoing ones.
        affected = {name}
        for dest, keys in self.rows.items():
            if dest == name:
                continue
            for key in keys[:]:
                if key[0] == name:
                    keys.remove(key)
                    affected.add(dest)
        for key in self.rows[name]:
            home = key[0]
            if home != name:
                affected.add(home)
                original = self.original[home]
                following = next((k for k in original[original.index(key)+1:] if k in self.rows[home]), None)
                keys = self.rows[home]
                keys.insert(keys.index(following) if following else len(keys), key)
                self.hidden.discard(key)
        self.rows[name] = self.original[name][:]
        self.hidden.difference_update(self.original[name])
        self.commit(*affected)
