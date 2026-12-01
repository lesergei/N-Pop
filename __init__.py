# SPDX-License-Identifier: GPL-3.0-or-later

# n-POP: quick-access popup for the sidebar (N-panel) tabs of the current editor.
#
# - Configurable key (F5 by default) opens a popup with your favorite tabs.
# - It adapts to the editor under the mouse (3D Viewport, Image/UV Editor, Node Editor...).
#   Favorites are stored per editor type.
# - Clicking a favorite switches the sidebar to that tab (opening it if needed).
# - Sort buttons in the popup; collapsible "Manage favorites" section: star to pin tabs.

import bpy
from bpy.props import (
    CollectionProperty,
    EnumProperty,
    StringProperty,
)
from bpy.types import AddonPreferences, Operator, Panel, PropertyGroup


# Editors with a sidebar that n-POP supports: space type -> display name
SUPPORTED_SPACES = {
    'VIEW_3D': "3D Viewport",
    'IMAGE_EDITOR': "Image Editor",
    'NODE_EDITOR': "Node Editor",
    'SEQUENCE_EDITOR': "Video Sequencer",
    'CLIP_EDITOR': "Movie Clip Editor",
    'GRAPH_EDITOR': "Graph Editor",
    'DOPESHEET_EDITOR': "Dope Sheet",
}


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------

def get_prefs(context=None):
    context = context or bpy.context
    return context.preferences.addons[__package__].preferences


def _all_panel_classes():
    """Recursively walk all subclasses of bpy.types.Panel."""
    seen = set()
    stack = list(bpy.types.Panel.__subclasses__())
    while stack:
        cls = stack.pop()
        if cls in seen:
            continue
        seen.add(cls)
        stack.extend(cls.__subclasses__())
        yield cls


def _is_registered(cls):
    """Skip Python classes that were unregistered but not yet garbage-collected."""
    names = []
    idname = getattr(cls, "bl_idname", None)
    if idname:
        names.append(idname)
    names.append(cls.__name__)
    try:
        for name in names:
            if bpy.types.Panel.bl_rna_get_subclass_py(name) is cls:
                return True
        return False
    except Exception:
        return True


_VALID_ICONS = None


def _valid_icons():
    global _VALID_ICONS
    if _VALID_ICONS is None:
        params = bpy.types.UILayout.bl_rna.functions["operator"].parameters
        _VALID_ICONS = set(params["icon"].enum_items.keys())
    return _VALID_ICONS


def category_data(space_type):
    """Tabs currently present in the sidebar of the given editor type.

    Returns {category: (icon, icon_value)}, using the tab icon declared by the
    add-on's panels (bl_icon / bl_icon_value) when there is one.
    """
    data = {}
    for cls in _all_panel_classes():
        if getattr(cls, "bl_space_type", None) != space_type:
            continue
        if getattr(cls, "bl_region_type", None) != 'UI':
            continue
        category = getattr(cls, "bl_category", "")
        if not category or not _is_registered(cls):
            continue

        icon = getattr(cls, "bl_icon", 'NONE')
        if icon not in _valid_icons():
            icon = 'NONE'
        icon_value = getattr(cls, "bl_icon_value", 0)
        if not isinstance(icon_value, int):
            icon_value = 0

        current = data.get(category, ('NONE', 0))
        if current == ('NONE', 0):  # keep the first icon found in this tab
            current = (icon, icon_value)
        data[category] = current
    return data


def current_space_type(context):
    area = context.area
    if area and area.type in SUPPORTED_SPACES:
        return area.type
    return 'VIEW_3D'


def find_area(context, space_type):
    area = context.area
    if area and area.type == space_type:
        return area
    screen = context.window.screen if context.window else None
    if screen:
        for a in screen.areas:
            if a.type == space_type:
                return a
    return None


def _find_area_by_pointer(pointer):
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.as_pointer() == pointer:
                return area
    return None


def _ui_region(area):
    return next((r for r in area.regions if r.type == 'UI'), None)


def _apply_category_later(area_pointer, category):
    """Retry setting the tab until the freshly opened sidebar has been drawn.

    Blender only allows changing the active tab once the sidebar region has
    been drawn at least once (before that the attribute is read-only).
    """
    state = {"tries": 0}

    def tick():
        area = _find_area_by_pointer(area_pointer)
        if area is None:
            return None
        region = _ui_region(area)
        if region is not None:
            try:
                region.active_panel_category = category
                region.tag_redraw()
                area.tag_redraw()
                return None
            except AttributeError:
                region.tag_redraw()
            except TypeError:
                return None  # tab not available in the current context
        state["tries"] += 1
        return 0.05 if state["tries"] < 20 else None

    bpy.app.timers.register(tick, first_interval=0.05)


# ----------------------------------------------------------------------------
# Data
# ----------------------------------------------------------------------------

class NPOP_Favorite(PropertyGroup):
    # name = category (tab) name in the sidebar
    space_type: StringProperty(default='VIEW_3D')  # editor the favorite belongs to


class NPOP_Preferences(AddonPreferences):
    bl_idname = __package__

    favorites: CollectionProperty(type=NPOP_Favorite)

    sort_mode: EnumProperty(
        name="Sort",
        items=[
            ('ADDED', "Added", "Order of addition (oldest first)", 'SORTTIME', 0),
            ('ALPHA', "A-Z", "Alphabetical order", 'SORTALPHA', 1),
        ],
        default='ADDED',
    )

    def draw(self, context):
        layout = self.layout
        wm = context.window_manager
        kc = wm.keyconfigs.user
        km = kc.keymaps.get("Window") if kc else None
        if km:
            for kmi in km.keymap_items:
                if kmi.idname == NPOP_OT_open_popup.bl_idname:
                    row = layout.row()
                    row.label(text="Popup shortcut. Shift/Ctrl/Alt are supported.")
                    row.prop(kmi, "type", text="", full_event=True)


# ----------------------------------------------------------------------------
# Operators
# ----------------------------------------------------------------------------

class NPOP_OT_open_popup(Operator):
    bl_idname = "npop.open_popup"
    bl_label = "n-POP"
    bl_description = "Open the n-POP favorites popup"

    @classmethod
    def poll(cls, context):
        # In other editors the key press is passed through untouched.
        return context.area is not None and context.area.type in SUPPORTED_SPACES

    def execute(self, context):
        bpy.ops.wm.call_panel(
            'INVOKE_DEFAULT',
            name=NPOP_PT_popup.bl_idname,
            keep_open=True,
        )
        return {'FINISHED'}


class NPOP_OT_show_category(Operator):
    bl_idname = "npop.show_category"
    bl_label = "Open in sidebar"
    bl_description = "Show this tab in the sidebar"
    bl_options = {'INTERNAL'}

    category: StringProperty()
    space_type: StringProperty(default='VIEW_3D')

    def execute(self, context):
        area = find_area(context, self.space_type)
        if area is None:
            self.report({'WARNING'}, "Editor not found")
            return {'CANCELLED'}

        space = area.spaces.active
        if hasattr(space, "show_region_ui") and not space.show_region_ui:
            space.show_region_ui = True

        region = _ui_region(area)
        if region is None:
            return {'CANCELLED'}

        try:
            region.active_panel_category = self.category
            region.tag_redraw()
            area.tag_redraw()
        except TypeError:
            # The tab exists but is not shown in the current context
            # (e.g. it needs a mesh object, or another mode).
            self.report({'WARNING'}, f"Tab '{self.category}' is not available in the current context")
            return {'CANCELLED'}
        except AttributeError:
            # Sidebar was just opened and not drawn yet: retry shortly.
            region.tag_redraw()
            area.tag_redraw()
            _apply_category_later(area.as_pointer(), self.category)

        return {'FINISHED'}


class NPOP_OT_toggle_favorite(Operator):
    bl_idname = "npop.toggle_favorite"
    bl_label = "Favorite"
    bl_description = "Add or remove this tab from the n-POP popup"
    bl_options = {'INTERNAL'}

    category: StringProperty()
    space_type: StringProperty(default='VIEW_3D')

    def execute(self, context):
        favs = get_prefs(context).favorites
        index = next(
            (i for i, f in enumerate(favs)
             if f.name == self.category and f.space_type == self.space_type),
            -1,
        )
        if index >= 0:
            favs.remove(index)
        else:
            fav = favs.add()
            fav.name = self.category
            fav.space_type = self.space_type
        return {'FINISHED'}


class NPOP_OT_open_prefs(Operator):
    bl_idname = "npop.open_prefs"
    bl_label = "n-POP Preferences"
    bl_description = "Open the n-POP preferences"
    bl_options = {'INTERNAL'}

    def execute(self, context):
        bpy.ops.preferences.addon_show(module=__package__)
        return {'FINISHED'}


# ----------------------------------------------------------------------------
# Popup
# ----------------------------------------------------------------------------

class NPOP_PT_popup(Panel):
    bl_idname = "NPOP_PT_popup"
    bl_label = "n-POP"
    bl_space_type = 'TOPBAR'
    bl_region_type = 'HEADER'

    def draw(self, context):
        layout = self.layout
        layout.ui_units_x = 12

        prefs = get_prefs(context)
        space_type = current_space_type(context)
        data = category_data(space_type)
        active = sorted(data, key=str.lower)
        active_set = set(active)
        favorites = [f.name for f in prefs.favorites if f.space_type == space_type]
        fav_set = set(favorites)

        layout.label(text="n-POP")
        layout.label(text=SUPPORTED_SPACES[space_type])

        # Sorting
        layout.row(align=True).prop(prefs, "sort_mode", expand=True)

        # Favorites of disabled add-ons are hidden, not forgotten.
        shown = [n for n in favorites if n in active_set]
        if prefs.sort_mode == 'ALPHA':
            shown.sort(key=str.lower)

        col = layout.column(align=True)
        if shown:
            # If some tabs have an icon, give the others a blank one to keep text aligned.
            any_icon = any(data[n] != ('NONE', 0) for n in shown)
            for name in shown:
                icon, icon_value = data[name]
                if icon == 'NONE' and any_icon and not icon_value:
                    icon = 'BLANK1'
                if icon_value:
                    op = col.operator("npop.show_category", text=name, icon_value=icon_value)
                else:
                    op = col.operator("npop.show_category", text=name, icon=icon)
                op.category = name
                op.space_type = space_type
        else:
            col.label(text="No favorites yet", icon='INFO')

        layout.separator()

        # Collapsible section: active tabs, star to pin
        header, body = layout.panel("npop_manage", default_closed=True)
        header.label(text="Manage favorites")
        if body:
            col = body.column(align=True)
            for name in active:
                is_fav = name in fav_set
                op = col.operator(
                    "npop.toggle_favorite",
                    text=name,
                    icon='SOLO_ON' if is_fav else 'SOLO_OFF',
                    depress=is_fav,
                )
                op.category = name
                op.space_type = space_type

        layout.separator()
        layout.operator("npop.open_prefs", text="Preferences", icon='PREFERENCES')


# ----------------------------------------------------------------------------
# Registration
# ----------------------------------------------------------------------------

classes = (
    NPOP_Favorite,
    NPOP_Preferences,
    NPOP_OT_open_popup,
    NPOP_OT_show_category,
    NPOP_OT_toggle_favorite,
    NPOP_OT_open_prefs,
    NPOP_PT_popup,
)

addon_keymaps = []


def register():
    for cls in classes:
        bpy.utils.register_class(cls)

    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:
        # "Window" keymap = active in every editor; the operator's poll
        # restricts it to the supported editors.
        km = kc.keymaps.new(name="Window", space_type='EMPTY')
        kmi = km.keymap_items.new(NPOP_OT_open_popup.bl_idname, 'F5', 'PRESS')
        addon_keymaps.append((km, kmi))


def unregister():
    for km, kmi in addon_keymaps:
        km.keymap_items.remove(kmi)
    addon_keymaps.clear()

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)