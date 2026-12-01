# n-POP

Quick-access popup for your favorite sidebar (N-panel) tabs in Blender.

If you have many add-ons, the sidebar tab strip gets crowded. n-POP lets you pin the tabs you use most and jump to them with one key press and one click.

## Features

- **Popup on a key** (F5 by default): shows only your favorite tabs.
- **One click to open a tab**: switches the sidebar to that tab, and opens the sidebar if it was closed.
- **Adapts to the current editor**: the popup lists the tabs of the editor under the mouse, and favorites are stored separately for each editor. The editor name is shown at the top of the popup.
- **Automatic tab detection**: the list of tabs is read live. If an add-on is disabled or removed, its tab disappears from the list; its favorite is kept and comes back when the add-on is enabled again.
- **Tab icons**: if an add-on gives its tab an icon, it is shown next to the favorite.
- **Sorting**: by order of addition (oldest first) or alphabetically.

## Supported editors

3D Viewport (including Texture Paint and other modes), Image Editor (including UV Editing), Node Editor, Video Sequencer, Movie Clip Editor, Graph Editor and Dope Sheet.

## Usage

1. Hover the editor you are working in and press **F5**.
2. Open **Manage favorites** and click the tabs you want to pin (star filled = favorite).
3. From now on, F5 shows your favorites. Click one to display it in the sidebar.
4. Click outside the popup (or press Esc) to close it.

## Preferences

- **Popup shortcut**: click the field and press the new key (Shift, Ctrl and Alt combinations are supported).
- A **Preferences** button at the bottom of the popup opens the add-on preferences directly.

Favorites are saved in the Blender preferences. If auto-save of preferences is disabled, remember to save them.

## Requirements

Blender 5.0 or newer.

## Permissions

None. n-POP does not access the network, the file system or the clipboard.

## License

GPL-3.0-or-later