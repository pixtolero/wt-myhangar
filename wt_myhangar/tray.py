"""Icône dans la zone de notification (StatusNotifierItem) avec un petit menu (dbusmenu).

Aucune dépendance : le protocole est parlé directement avec Gio. Il est pris en charge par KDE Plasma,
et par GNOME avec l'extension « AppIndicator » ; sans hôte, l'icône n'apparaît simplement pas.
"""
import os

from gi.repository import Gio, GLib

ITEM_PATH, MENU_PATH = "/StatusNotifierItem", "/MenuBar"
WATCHER = "org.kde.StatusNotifierWatcher"

ITEM_XML = """<node><interface name="org.kde.StatusNotifierItem">
  <property name="Category" type="s" access="read"/><property name="Id" type="s" access="read"/>
  <property name="Title" type="s" access="read"/><property name="Status" type="s" access="read"/>
  <property name="WindowId" type="i" access="read"/><property name="IconName" type="s" access="read"/>
  <property name="IconThemePath" type="s" access="read"/><property name="ItemIsMenu" type="b" access="read"/>
  <property name="Menu" type="o" access="read"/><property name="ToolTip" type="(sa(iiay)ss)" access="read"/>
  <method name="Activate"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
  <method name="SecondaryActivate"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
  <method name="ContextMenu"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
  <method name="Scroll"><arg type="i" direction="in"/><arg type="s" direction="in"/></method>
  <signal name="NewIcon"/><signal name="NewStatus"><arg type="s"/></signal>
</interface></node>"""

MENU_XML = """<node><interface name="com.canonical.dbusmenu">
  <property name="Version" type="u" access="read"/><property name="TextDirection" type="s" access="read"/>
  <property name="Status" type="s" access="read"/><property name="IconThemePath" type="as" access="read"/>
  <method name="GetLayout"><arg type="i" direction="in"/><arg type="i" direction="in"/><arg type="as" direction="in"/>
    <arg type="u" direction="out"/><arg type="(ia{sv}av)" direction="out"/></method>
  <method name="GetGroupProperties"><arg type="ai" direction="in"/><arg type="as" direction="in"/>
    <arg type="a(ia{sv})" direction="out"/></method>
  <method name="GetProperty"><arg type="i" direction="in"/><arg type="s" direction="in"/><arg type="v" direction="out"/></method>
  <method name="Event"><arg type="i" direction="in"/><arg type="s" direction="in"/><arg type="v" direction="in"/>
    <arg type="u" direction="in"/></method>
  <method name="EventGroup"><arg type="a(isvu)" direction="in"/><arg type="ai" direction="out"/></method>
  <method name="AboutToShow"><arg type="i" direction="in"/><arg type="b" direction="out"/></method>
  <method name="AboutToShowGroup"><arg type="ai" direction="in"/><arg type="ai" direction="out"/>
    <arg type="ai" direction="out"/></method>
  <signal name="LayoutUpdated"><arg type="u"/><arg type="i"/></signal>
</interface></node>"""


def item_properties(app_id, title, icon_name, icon_dir) -> dict:
    return {"Category": GLib.Variant("s", "ApplicationStatus"), "Id": GLib.Variant("s", app_id),
            "Title": GLib.Variant("s", title), "Status": GLib.Variant("s", "Active"),
            "WindowId": GLib.Variant("i", 0), "IconName": GLib.Variant("s", icon_name),
            "IconThemePath": GLib.Variant("s", icon_dir), "ItemIsMenu": GLib.Variant("b", False),
            "Menu": GLib.Variant("o", MENU_PATH),
            "ToolTip": GLib.Variant("(sa(iiay)ss)", ("", [], title, ""))}


def entry_properties(label: str) -> dict:
    return {"label": GLib.Variant("s", label), "enabled": GLib.Variant("b", True),
            "visible": GLib.Variant("b", True)}


def layout(items: list, depth: int = -1):
    """Racine (id 0) et une entrée par élément : `items` = [(libellé, action), …], identifiants 1, 2…"""
    children = [GLib.Variant("(ia{sv}av)", (index, entry_properties(label), []))
                for index, (label, _action) in enumerate(items, 1)] if depth != 0 else []
    return (0, {"children-display": GLib.Variant("s", "submenu")}, children)


class Tray:
    count = 0

    def __init__(self, app_id, title, icon_name, icon_dir, items, on_activate):
        """`items` : [(libellé, action)] ; `on_activate` : clic gauche sur l'icône."""
        self.app_id, self.title, self.icon_name, self.icon_dir = app_id, title, icon_name, icon_dir
        self.items, self.on_activate = items, on_activate
        self.owner = self.watcher = 0
        self.connection = None
        self.registered = False

    def start(self):
        Tray.count += 1               # un nouveau nom à chaque démarrage : l'ancien peut être encore en cours de libération
        name = f"org.kde.StatusNotifierItem-{os.getpid()}-{Tray.count}"
        self.name = name
        self.owner = Gio.bus_own_name(Gio.BusType.SESSION, name, Gio.BusNameOwnerFlags.NONE,
                                      self.bus_acquired, None, None)

    def stop(self):
        if self.watcher:
            Gio.bus_unwatch_name(self.watcher)
        if self.owner:
            Gio.bus_unown_name(self.owner)
        self.owner = self.watcher = 0
        self.connection = None
        self.registered = False

    # --- D-Bus
    def bus_acquired(self, connection, _name):
        self.connection = connection
        props = item_properties(self.app_id, self.title, self.icon_name, self.icon_dir)
        menu_props = {"Version": GLib.Variant("u", 3), "TextDirection": GLib.Variant("s", "ltr"),
                      "Status": GLib.Variant("s", "normal"), "IconThemePath": GLib.Variant("as", [self.icon_dir])}
        connection.register_object(ITEM_PATH, Gio.DBusNodeInfo.new_for_xml(ITEM_XML).interfaces[0],
                                   self.item_call, lambda *a: props.get(a[4]), None)
        connection.register_object(MENU_PATH, Gio.DBusNodeInfo.new_for_xml(MENU_XML).interfaces[0],
                                   self.menu_call, lambda *a: menu_props.get(a[4]), None)
        # L'hôte (Plasma, extension AppIndicator…) peut démarrer après nous, ou redémarrer.
        self.watcher = Gio.bus_watch_name_on_connection(connection, WATCHER, Gio.BusNameWatcherFlags.NONE,
                                                        self.watcher_appeared, self.watcher_vanished)

    def watcher_appeared(self, connection, _name, _owner):
        connection.call(WATCHER, "/StatusNotifierWatcher", WATCHER, "RegisterStatusNotifierItem",
                        GLib.Variant("(s)", (self.name,)), None, Gio.DBusCallFlags.NONE, -1, None, self.registered_cb)

    def registered_cb(self, connection, result):
        try:
            connection.call_finish(result)
            self.registered = True
        except GLib.Error:
            self.registered = False

    def watcher_vanished(self, *_):
        self.registered = False

    def item_call(self, _conn, _sender, _path, _iface, method, params, invocation):
        if method in ("Activate", "SecondaryActivate"):
            GLib.idle_add(lambda: self.on_activate() and False)
        invocation.return_value(None)           # ContextMenu et Scroll : le menu est affiché par l'hôte

    def menu_call(self, _conn, _sender, _path, _iface, method, params, invocation):
        if method == "GetLayout":
            _parent, depth, _names = params.unpack()
            invocation.return_value(GLib.Variant("(u(ia{sv}av))", (1, layout(self.items, depth))))
        elif method == "GetGroupProperties":
            ids = params.unpack()[0] or [0, *range(1, len(self.items) + 1)]
            found = [(i, entry_properties(self.items[i - 1][0])) for i in ids if 1 <= i <= len(self.items)]
            invocation.return_value(GLib.Variant("(a(ia{sv}))", (found,)))
        elif method == "GetProperty":
            index, name = params.unpack()
            value = entry_properties(self.items[index - 1][0]).get(name) if 1 <= index <= len(self.items) else None
            if value is None:
                invocation.return_dbus_error("org.freedesktop.DBus.Error.InvalidArgs", "unknown property")
            else:
                invocation.return_value(GLib.Variant("(v)", (value,)))
        elif method == "Event":
            index, event, _data, _time = params.unpack()
            if event == "clicked" and 1 <= index <= len(self.items):
                GLib.idle_add(lambda a=self.items[index - 1][1]: a() and False)
            invocation.return_value(None)
        elif method == "EventGroup":
            for index, event, _data, _time in params.unpack()[0]:
                if event == "clicked" and 1 <= index <= len(self.items):
                    GLib.idle_add(lambda a=self.items[index - 1][1]: a() and False)
            invocation.return_value(GLib.Variant("(ai)", ([],)))
        elif method == "AboutToShow":
            invocation.return_value(GLib.Variant("(b)", (False,)))
        elif method == "AboutToShowGroup":
            invocation.return_value(GLib.Variant("(aiai)", ([], [])))
        else:
            invocation.return_dbus_error("org.freedesktop.DBus.Error.UnknownMethod", method)
