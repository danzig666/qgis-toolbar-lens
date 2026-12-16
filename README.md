# <img src="icon.png" width="48" alt=""> Toolbar Lens for QGIS

Put the buttons you use most within reach. **Right-click a toolbar → Edit buttons on toolbars**, then drag a button to move it or click to hide it. Toolbar Lens saves your layout in the current QGIS profile.

[**Download the plugin ZIP**](https://github.com/danzig666/qgis-toolbar-lens/releases/latest/download/toolbar_lens.zip) · [**Watch the 23-second demo**](https://raw.githubusercontent.com/danzig666/qgis-toolbar-lens/v2.0.0/docs/toolbar-editing.mp4) · [Release notes](https://github.com/danzig666/qgis-toolbar-lens/releases/latest)

![Moving Refresh to the Project toolbar, reordering it, hiding New Project and temporarily restoring all buttons](docs/toolbar-editing.gif)

## Install

1. Download [toolbar_lens.zip](https://github.com/danzig666/qgis-toolbar-lens/releases/latest/download/toolbar_lens.zip) from the release assets. Leave it zipped. The GitHub source archives are for development.
2. In QGIS, choose **Plugins → Manage and Install Plugins → Install from ZIP**.
3. Select the ZIP and click **Install Plugin**. If needed, enable **Toolbar Lens** under **Installed**.

The plugin targets QGIS 3.40 and later in the 3.x and 4.x series. It uses the Python and Qt libraries bundled with QGIS.

## Customize a toolbar

Right-click a toolbar in the main QGIS window. The three Toolbar Lens commands appear at the top of the menu.

![Toolbar menu with Manage toolbar buttons, Edit buttons on toolbars and Restore all buttons for 3 minutes](docs/toolbar-menu.png)

Choose **Edit buttons on toolbars**. Amber outlines and a grab cursor indicate that you can move buttons. During editing, clicking a button hides it instead of running its command.

| To do this | In edit mode |
| --- | --- |
| Reorder a button | Drag it along its toolbar. Release at the amber line. |
| Move it to another toolbar | Drag it over the destination toolbar. The toolbar lights up and the line marks the new position. |
| Cancel a move | Release the button outside the toolbars. |
| Hide a button | Click it once. The command stays available in menus and other toolbars. |
| Finish editing | Press **Esc** or click **Done** in the bottom-right panel. |

**Quick hide** works outside edit mode. Hold **Ctrl** and right-click a button to hide it immediately.

## Bring buttons back

**For one task**, right-click a toolbar and choose **Restore all buttons for 3 minutes**. Buttons hidden by Toolbar Lens reappear in their saved positions. After three minutes the previous visibility settings return automatically. Choose **End temporary restore** to finish early. Entering edit mode or using quick hide also ends the temporary restore.

**To keep a button visible**, choose **Manage toolbar buttons…** from the toolbar menu or **Plugins → Toolbar Lens**. Search by toolbar or command name, then check the button. In the example below, checking **Pan Map to Selection** puts it back between **Pan Map** and **Zoom In**.

<img src="docs/manage-buttons.png" width="520" alt="Button manager showing Pan Map to Selection unchecked in the Map Navigation Toolbar">

The manager lists visible and hidden main-window toolbars, including those added by other plugins. Drag a row to a new position, drop it on a toolbar name to append it, or use **Up**, **Down** and **Move to**. Use this list for embedded controls that you cannot drag directly. Toolbar Lens removes redundant separators on edited toolbars.

## Reset or share a layout

- **Reset toolbar** restores the selected toolbar and returns buttons moved into or out of it to their original toolbars.
- **Layout → Reset all toolbars…** clears all Toolbar Lens changes after confirmation.
- **Layout → Export layout…** saves the current customizations as JSON. On another computer or profile, choose **Layout → Import layout…** and confirm that you want to replace the current layout.

Disabling Toolbar Lens restores the original arrangement until you enable it again. A missing destination toolbar leaves its buttons on the original toolbar until the destination loads. Matching unnamed plugin buttons depends on their labels and order, which can vary across languages and plugin versions.

## Identify an unfamiliar toolbar

- **Start with a name.** Open **View → Toolbars** or right-click the toolbar area. Hover over a checked toolbar name to outline it.
- **Start with an icon.** Choose **Plugins → Toolbar Lens → Identify toolbars…** and point to an icon. The dialog selects the matching toolbar name. Hover over a name in the list to outline that toolbar.

Only visible main-window toolbars can be outlined. Closing the dialog leaves menu highlighting available.

## Development

Run `python -B test_lens.py` with the Python environment bundled with QGIS. Set `QT_QPA_PLATFORM=offscreen` for headless runs. Tests exercise Qt widgets with a stand-in for the QGIS interface.

## License

[GNU GPL version 2](LICENSE) or later.
