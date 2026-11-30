#!/usr/bin/python3
"""Discs, USB sticks and memory cards on the desktop.

Each one shows as an icon in the top-right corner of the desktop, behind your windows, while it's
in the computer. Double-click opens it in Files (a blank disc opens Disc Burner). Right-click has
Open and Eject, so nobody needs a terminal or an Eject key to get a disc out. New drives are
opened (mounted) by themselves, the way a Mac does it.

What's plugged in comes from GIO's volume monitor (gvfs and udisks underneath). Internal disks are
left out: only drives that can be removed, or whose media can be removed, show up.
"""
import os
import shutil
import subprocess
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402
from gi.repository import Gtk4LayerShell as Layer  # noqa: E402

ICON = 56
CSS = b"""
window.desk-drives, window.desk-drives.background { background: none; background-color: transparent;
                                                  box-shadow: none; border: none; }
.drive-icon { padding: 8px 6px 6px 6px; border-radius: 14px; }
.drive-icon:hover { background: alpha(#ffffff, 0.08); }
.drive-icon.picked { background: alpha(#ffffff, 0.18); }
.drive-icon label { color: #ffffff; font-size: 13px; font-weight: 600;
                    text-shadow: 0 1px 3px alpha(#000000, 0.85), 0 0 8px alpha(#000000, 0.5); }
.drive-icon image { -gtk-icon-shadow: 0 3px 8px alpha(#000000, 0.45); }
"""


def udev(dev):
    out = subprocess.run(["udevadm", "info", "--query=property", f"--name={dev}"],
                         capture_output=True, text=True).stdout
    return dict(line.split("=", 1) for line in out.splitlines() if "=" in line)


def notify(title, body):
    subprocess.Popen(["notify-send", "-a", "GlassOS", "-i", "media-eject", title, body])


class Item:
    """One icon: a volume (something with files on it), or a drive whose disc has no volume
    (a blank disc, or a music CD)."""

    def __init__(self, drive, volume=None):
        self.drive, self.volume = drive, volume
        self.mount = volume.get_mount() if volume else None
        self.dev = (volume.get_identifier("unix-device") if volume else None) or \
            (drive.get_identifier("unix-device") if drive else None)
        self.kind = "files"
        self.name = volume.get_name() if volume else (drive.get_name() if drive else "Disc")
        self.icon = (volume.get_icon() if volume else drive.get_icon()) if (volume or drive) else None
        if not volume and self.dev:
            p = udev(self.dev)
            if int(p.get("ID_CDROM_MEDIA_TRACK_COUNT_AUDIO", "0") or 0):
                self.kind, self.name = "music", "Music CD"
                self.icon = Gio.ThemedIcon.new_from_names(["media-optical-audio", "media-optical"])
            elif p.get("ID_CDROM_MEDIA_STATE") == "blank":
                self.kind, self.name = "blank", "Blank disc"
                self.icon = Gio.ThemedIcon.new_from_names(["media-optical-recordable", "media-optical"])
            else:                                              # a disc GIO won't open (the live USB's own disc)
                self.name = p.get("ID_FS_LABEL_ENC", "").replace("\\x20", " ") or "Disc"

    @property
    def key(self):
        return (self.dev, self.name, self.kind)


class DrivesWindow(Gtk.Window):
    def __init__(self, app):
        super().__init__(application=app, title="Desktop drives")
        self.add_css_class("desk-drives")
        Layer.init_for_window(self)
        Layer.set_namespace(self, "glass-desktop")
        Layer.set_layer(self, Layer.Layer.BOTTOM)            # on the wallpaper, under every window
        Layer.set_anchor(self, Layer.Edge.TOP, True)
        Layer.set_anchor(self, Layer.Edge.RIGHT, True)
        Layer.set_margin(self, Layer.Edge.TOP, 18)           # below the top bar: it reserves its own space
        Layer.set_margin(self, Layer.Edge.RIGHT, 18)
        Layer.set_keyboard_mode(self, Layer.KeyboardMode.ON_DEMAND)
        self.column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.set_child(self.column)
        self.items, self.picked = [], None

        self.mon = Gio.VolumeMonitor.get()
        for sig in ("drive-connected", "drive-disconnected", "drive-changed", "volume-added", "volume-removed",
                    "volume-changed", "mount-added", "mount-removed", "mount-changed"):
            self.mon.connect(sig, lambda *_a: self.soon())
        self.mon.connect("volume-added", lambda _m, v: self.automount(v))
        self.pending = None
        self.refresh()
        # a disc going from blank to burned changes nothing GIO watches; look again now and then
        GLib.timeout_add_seconds(4, lambda: (self.refresh(), True)[1])

    # ---------------------------------------------------------------- what's plugged in
    def gather(self):
        found = []
        for drive in self.mon.get_connected_drives():
            if not (drive.is_removable() or drive.is_media_removable()):
                continue
            vols = drive.get_volumes()
            if vols:
                found += [Item(drive, v) for v in vols]
            elif drive.has_media():
                found.append(Item(drive))
        return found

    def soon(self):
        if not self.pending:
            self.pending = GLib.timeout_add(250, self.refresh)

    def refresh(self):
        self.pending = None
        items = self.gather()
        if [i.key for i in items] == [i.key for i in self.items] and \
                [bool(i.mount) for i in items] == [bool(i.mount) for i in self.items]:
            self.items = items                                 # same icons, newer objects
            return False
        self.items = items
        child = self.column.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            self.column.remove(child)
            child = nxt
        for item in items:
            self.column.append(self.icon_for(item))
        self.set_visible(bool(items))                          # nothing on screen to catch clicks
        return False

    def automount(self, volume):
        drive = volume.get_drive()
        if drive and (drive.is_removable() or drive.is_media_removable()) and volume.can_mount() \
                and not volume.get_mount() and volume.should_automount():
            volume.mount(Gio.MountMountFlags.NONE, None, None, lambda v, r: self.finish_mount(v, r, None))

    # ---------------------------------------------------------------- the icons
    def icon_for(self, item):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.add_css_class("drive-icon")
        box.set_size_request(104, -1)
        img = Gtk.Image.new_from_gicon(item.icon) if item.icon else Gtk.Image.new_from_icon_name("drive-removable-media")
        img.set_pixel_size(ICON)
        box.append(img)
        lab = Gtk.Label(label=item.name, wrap=True, max_width_chars=12, justify=Gtk.Justification.CENTER, lines=2)
        lab.set_ellipsize(3)                                   # Pango.EllipsizeMode.END
        box.append(lab)
        box.set_tooltip_text(item.name)
        left = Gtk.GestureClick(button=1)
        left.connect("pressed", lambda _g, n, _x, _y: self.pick(box) if n == 1 else self.open(item))
        box.add_controller(left)
        right = Gtk.GestureClick(button=3)
        right.connect("pressed", lambda _g, _n, x, y: (self.pick(box), self.menu(box, item, x, y)))
        box.add_controller(right)
        return box

    def pick(self, box):
        if self.picked:
            self.picked.remove_css_class("picked")
        self.picked = box
        box.add_css_class("picked")

    def menu(self, box, item, x, y):
        pop = Gtk.Popover()
        pop.set_parent(box)
        pop.set_has_arrow(False)
        rect = Gdk.Rectangle()
        rect.x, rect.y, rect.width, rect.height = int(x), int(y), 1, 1
        pop.set_pointing_to(rect)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        entries = [("Open", lambda: self.open(item))]
        if item.kind == "blank":
            entries = [("Burn a disc…", lambda: self.launch("glass-burner"))]
        elif item.kind == "music":
            entries = [("Play", lambda: self.open(item))]
        entries.append(("Eject", lambda: self.eject(item)))
        for text, fn in entries:
            b = Gtk.Button(label=text)
            b.add_css_class("flat")
            b.get_child().set_xalign(0)
            b.connect("clicked", lambda _b, fn=fn: (pop.popdown(), fn()))
            col.append(b)
        pop.set_child(col)
        pop.connect("closed", lambda p: GLib.idle_add(p.unparent))
        pop.popup()

    # ---------------------------------------------------------------- actions
    def launch(self, *argv):
        subprocess.Popen(["glass-launch", *argv] if shutil.which("glass-launch") else list(argv))

    def open(self, item):
        if item.kind == "blank":
            self.launch("glass-burner")
        elif item.kind == "music":
            self.launch(*(["glass-music", "--cd"] if shutil.which("glass-music") else ["glass-burner"]))
        elif item.mount:
            Gio.AppInfo.launch_default_for_uri(item.mount.get_root().get_uri(), None)
        elif item.volume and item.volume.can_mount():
            op = Gtk.MountOperation.new(self)
            item.volume.mount(Gio.MountMountFlags.NONE, op, None, lambda v, r: self.finish_mount(v, r, item))

    def finish_mount(self, volume, res, item):
        try:
            volume.mount_finish(res)
        except GLib.Error as e:
            if item and not e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.FAILED_HANDLED):
                notify(f"{volume.get_name()} couldn't be opened", e.message)
            return
        mount = volume.get_mount()
        if item and mount:
            Gio.AppInfo.launch_default_for_uri(mount.get_root().get_uri(), None)

    def eject(self, item):
        op = Gtk.MountOperation.new(self)
        flags = Gio.MountUnmountFlags.NONE
        usb = bool(item.drive and item.drive.can_stop() and not item.drive.is_media_removable())
        name = item.name

        def done(obj, res, finish):
            try:
                finish(res)
            except GLib.Error as e:
                if e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.FAILED_HANDLED):
                    return
                busy = e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.BUSY) or "busy" in e.message.lower()
                notify(f"{name} can't be ejected yet" if busy else f"{name} couldn't be ejected",
                       "Close the windows and apps that are using it, then try again." if busy else e.message)
                return
            if usb:
                notify(f"You can unplug {name} now", "It's safe to take it out.")
            self.soon()

        if item.mount and item.mount.can_eject():
            item.mount.eject_with_operation(flags, op, None, lambda o, r: done(o, r, o.eject_with_operation_finish))
        elif item.volume and item.volume.can_eject():
            item.volume.eject_with_operation(flags, op, None, lambda o, r: done(o, r, o.eject_with_operation_finish))
        elif item.drive and item.drive.can_eject():
            item.drive.eject_with_operation(flags, op, None, lambda o, r: done(o, r, o.eject_with_operation_finish))
        elif item.drive and item.drive.can_stop():
            item.drive.stop(flags, op, None, lambda o, r: done(o, r, o.stop_finish))
        elif item.mount and item.mount.can_unmount():
            item.mount.unmount_with_operation(flags, op, None, lambda o, r: done(o, r, o.unmount_with_operation_finish))
        elif item.dev:
            subprocess.Popen(["eject", item.dev])


class DrivesApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="os.glass.DesktopDrives", flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.win = None

    def do_activate(self):
        if self.win is None:
            prov = Gtk.CssProvider()
            prov.load_from_data(CSS)
            Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), prov,
                                                      Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)   # above ~/.config/gtk-4.0
            self.win = DrivesWindow(self)
            self.hold()                                        # stays running while nothing is plugged in


if __name__ == "__main__":
    GLib.set_prgname("glass-desktop-drives")
    sys.exit(DrivesApp().run(sys.argv))
