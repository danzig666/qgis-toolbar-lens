# <img src="icon.png" width="64" alt=""> Toolbar Lens for QGIS

Find a toolbar by name, or find out which toolbar an icon belongs to. Toolbar Lens draws a temporary orange outline around the matching toolbar without changing your layout.

## Install

1. Download **[toolbar_lens.zip](https://github.com/danzig666/qgis-toolbar-lens/releases/latest/download/toolbar_lens.zip)** from the latest release. Leave it zipped. The automatic GitHub source archives are for development.
2. In QGIS, open **Plugins → Manage and Install Plugins → Install from ZIP**.
3. Choose the downloaded file and click **Install Plugin**. Enable **Toolbar Lens** under **Installed** if needed.

Requires QGIS 3.40 or later in the 3.x or 4.x series. No extra Python packages are needed.

## Identify a toolbar

- **From the menu** — Open **View → Toolbars** and hover over a checked toolbar name. You can also right-click an empty area of the toolbar strip and hover over a toolbar entry.
- **From an icon** — Open **Plugins → Toolbar Lens → Identify toolbars…** and move the pointer over an icon in the main window. The dialog selects the toolbar’s name.
- **From the list** — Hover over a name in the dialog to outline that toolbar. The list updates as you show, hide or rename toolbars.

Only visible main-window toolbars can be outlined. Move the dialog aside if it covers the toolbar. Closing the dialog leaves menu highlighting available while the plugin is enabled.

## Tests

Run `python -B test_lens.py` with the Python environment bundled with QGIS. Set `QT_QPA_PLATFORM=offscreen` for headless runs. Tests use Qt widgets with simulated pointer positions and a stand-in for the QGIS interface.

## License

[GNU GPL version 2](LICENSE) or later.
