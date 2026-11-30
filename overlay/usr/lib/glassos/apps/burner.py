#!/usr/bin/python3
"""Disc Burner - put files, music or a disc image on a CD, DVD or Blu-ray, save a disc as an
image file, and erase rewritable discs.

Writing goes through xorriso (files, disc images, erasing) and cdrskin (music CDs), both from
libburn. Music files are turned into CD audio with ffmpeg first. The person at the computer can use
the drive without a password: systemd gives the active session access to optical drives (its
"uaccess" rule). What's in the drive comes from udev (cdrom_id), which reads it without spinning
the disc up again.
"""
import datetime
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading

sys.path.insert(0, "/usr/lib/glassos")
import glassui as ui  # noqa: E402
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

APP_ID = "os.glass.Burner"
CACHE = os.path.join(GLib.get_user_cache_dir(), "glass-burner")
AUDIO_EXT = (".mp3", ".flac", ".m4a", ".f4a", ".aac", ".alac", ".mp4", ".ogg", ".oga", ".opus", ".wav",
             ".aiff", ".aif", ".wma", ".ape", ".wv")
CD_SECONDS = 79 * 60 + 57                  # an 80-minute CD-R, less the gaps cdrskin leaves

# udev's names for disc types, most specific first, with a plain name and a nominal size
MEDIA = [
    ("BD_RE", "BD-RE", 25025314816), ("BD_R", "BD-R", 25025314816), ("BD", "Blu-ray", 0),
    ("DVD_PLUS_RW_DL", "DVD+RW DL", 8547991552), ("DVD_PLUS_R_DL", "DVD+R DL", 8547991552),
    ("DVD_PLUS_RW", "DVD+RW", 4700372992), ("DVD_PLUS_R", "DVD+R", 4700372992),
    ("DVD_RW", "DVD-RW", 4700372992), ("DVD_RAM", "DVD-RAM", 4700372992),
    ("DVD_R", "DVD-R", 4700372992), ("DVD", "DVD", 0),
    ("CD_RW", "CD-RW", 734003200), ("CD_R", "CD-R", 734003200), ("CD", "CD", 0),
]
REWRITABLE = {"BD_RE", "DVD_PLUS_RW_DL", "DVD_PLUS_RW", "DVD_RW", "DVD_RAM", "CD_RW"}
WRITER_CAPS = ("ID_CDROM_CD_R", "ID_CDROM_CD_RW", "ID_CDROM_DVD_R", "ID_CDROM_DVD_RW", "ID_CDROM_DVD_PLUS_R",
               "ID_CDROM_DVD_PLUS_RW", "ID_CDROM_BD_R", "ID_CDROM_BD_RE")

CSS = """
.drive-card { padding: 14px 16px; }
.drive-name { font-weight: 700; }
.item-row { padding: 7px 4px; }
list.items { background: transparent; }
list.items row { border-radius: 11px; }
list.items row:hover { background: alpha(#ffffff, 0.05); }
.drop-hint { color: alpha(#ffffff, 0.86); padding: 28px 10px; border: 1.5px dashed alpha(#ffffff, 0.28);
             border-radius: 16px; }
.meter-text { font-feature-settings: "tnum"; font-size: 13px; color: alpha(#ffffff, 0.86); }
.meter-text.over { color: #ff9b9b; }
.num { font-feature-settings: "tnum"; }
progressbar trough { min-height: 8px; border-radius: 99px; background: alpha(#ffffff, 0.12); }
progressbar progress { min-height: 8px; border-radius: 99px; background: #6aa8ff; }
.burn-title { font-size: 20px; font-weight: 800; }
button.danger { background: alpha(#e5484d, 0.78); color: #fff; border-color: alpha(#ffffff, 0.25); }
button.danger:hover { background: alpha(#f05a5f, 0.9); }
"""


# --------------------------------------------------------------------------- helpers
def size_text(b):
    for unit, n in (("GB", 1e9), ("MB", 1e6), ("KB", 1e3)):
        if b >= n:
            v = b / n
            return f"{v:.1f} {unit}" if v < 100 else f"{v:.0f} {unit}"
    return f"{int(b)} bytes"


def time_text(sec):
    sec = int(round(sec))
    return f"{sec // 60}:{sec % 60:02d}"


def drives():
    try:
        return sorted(f"/dev/{n}" for n in os.listdir("/sys/block") if n.startswith("sr"))
    except OSError:
        return []


def udev_props(dev):
    out = subprocess.run(["udevadm", "info", "--query=property", f"--name={dev}"],
                         capture_output=True, text=True).stdout
    return dict(line.split("=", 1) for line in out.splitlines() if "=" in line)


def mounted(dev):
    try:
        with open("/proc/mounts") as f:
            return any(line.split()[0] == dev for line in f)
    except OSError:
        return False


class Disc:
    """What's in a drive, read from udev."""

    def __init__(self, dev):
        self.dev = dev
        p = udev_props(dev) if dev else {}
        vendor, model = p.get("ID_VENDOR", "").replace("_", " "), p.get("ID_MODEL", "").replace("_", " ")
        if vendor and model.lower().startswith(vendor.lower()):
            vendor = ""                                      # "QEMU QEMU CD-ROM"
        self.drive_name = " ".join(x for x in (vendor, model) if x).strip() or (os.path.basename(dev) if dev else "")
        self.can_write = any(k in p for k in WRITER_CAPS)
        self.present = p.get("ID_CDROM_MEDIA") == "1"
        self.state = p.get("ID_CDROM_MEDIA_STATE", "")          # blank, appendable, complete
        self.audio_tracks = int(p.get("ID_CDROM_MEDIA_TRACK_COUNT_AUDIO", "0") or 0)
        self.label = p.get("ID_FS_LABEL_ENC", p.get("ID_FS_LABEL", "")).replace("\\x20", " ")
        self.key, self.kind, self.nominal = "", "Disc", 0
        media = [k[len("ID_CDROM_MEDIA_"):] for k in p if k.startswith("ID_CDROM_MEDIA_")]
        for key, kind, size in MEDIA:
            if any(m in (key, key + "_RO", key + "_SEQ") for m in media):    # DVD-RW shows as DVD_RW_RO/_SEQ
                self.key, self.kind, self.nominal = key, kind, size
                break
        self.rewritable = self.key in REWRITABLE
        self.writable = self.present and self.nominal > 0
        self.free = None                                        # measured for appendable discs
        self.sig = tuple(sorted((k, v) for k, v in p.items() if k.startswith("ID_CDROM_MEDIA") or k == "ID_FS_LABEL"))

    @property
    def is_cd(self):
        return self.key.startswith("CD")

    def capacity(self):
        """Bytes a new burn can use: all of it on a blank or rewritable disc (it's erased first)."""
        if not self.writable:
            return 0
        if self.state == "blank" or self.rewritable:
            return self.nominal
        if self.state == "appendable":
            return self.free if self.free is not None else 0
        return 0

    def status(self):
        if not self.dev:
            return "No disc drive found. Plug in a USB disc drive."
        if not self.present:
            return "No disc in the drive."
        if self.audio_tracks and not self.writable:
            return f"Music CD, {self.audio_tracks} tracks."
        if not self.writable:
            what = self.label or "a disc"
            return f"{self.kind} with {what} on it. It can be read and copied, not written."
        if self.state == "blank":
            return f"Blank {self.kind}, {size_text(self.nominal)}."
        if self.rewritable:
            return f"{self.kind} with files on it. Burning erases it first."
        if self.state == "appendable":
            free = f"{size_text(self.free)} free" if self.free else "room left"
            return f"{self.kind} with files on it, {free}. New files are added next to them."
        return f"{self.kind}, finished. Nothing more can be written to it."


def measure_free(dev):
    """Free space on a write-once disc that can take more, from xorriso's table of contents."""
    out = subprocess.run(["xorriso", "-outdev", dev, "-toc"], capture_output=True, text=True, timeout=60)
    m = re.search(r"Media summary:.*?([\d.]+)([kmg]) free", out.stdout + out.stderr)
    if not m:
        return None
    return int(float(m.group(1)) * 1024 ** "kmg".index(m.group(2)) * 1024)


def tree_size(path):
    if os.path.isfile(path) or os.path.islink(path):
        return os.lstat(path).st_size
    total = 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            try:
                total += os.lstat(os.path.join(root, f)).st_size
            except OSError:
                pass
    return total


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True).stdout.strip()
    try:
        return float(out)
    except ValueError:
        return None


def iso_info(path_or_dev):
    """(size in bytes, volume name) of an ISO 9660 filesystem, or None for anything else."""
    with open(path_or_dev, "rb") as f:
        f.seek(16 * 2048)
        pvd = f.read(2048)
    if pvd[1:6] != b"CD001":
        return None
    blocks = struct.unpack("<I", pvd[80:84])[0]
    block = struct.unpack("<H", pvd[128:130])[0] or 2048
    return blocks * block, pvd[40:72].decode("ascii", "replace").strip()


# --------------------------------------------------------------------------- the meter
class Meter(Gtk.Box):
    """How much of the disc the chosen things fill."""

    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.bar = Gtk.LevelBar(min_value=0, max_value=1)
        self.bar.add_offset_value("low", 0.85)
        self.bar.add_offset_value("high", 1.0)
        self.text = ui.label("", "meter-text")
        self.append(self.bar)
        self.append(self.text)

    def show(self, used, room, unit_text):
        if room:
            self.bar.set_value(min(1.0, used / room))
            self.text.set_text(f"{unit_text(used)} of {unit_text(room)}")
        else:
            self.bar.set_value(0)
            self.text.set_text(unit_text(used) if used else "")
        over = bool(room) and used > room
        if over:
            self.text.set_text(self.text.get_text() + ". That's more than fits on this disc.")
        for w in (self.text,):
            (w.add_css_class if over else w.remove_css_class)("over")
        return not over


# --------------------------------------------------------------------------- pages
class Page(Gtk.Box):
    title = ""
    icon = ""
    sub = ""

    def __init__(self, win):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.win = win
        self.append(ui.label(self.title, "page-title"))
        self.append(ui.label(self.sub, "page-sub", wrap=True))

    def disc_changed(self, disc):
        pass

    def item_list(self, hint, on_drop):
        """A list that also takes files dragged in from Files."""
        self.list = Gtk.ListBox()
        self.list.add_css_class("items")
        self.list.set_selection_mode(Gtk.SelectionMode.NONE)
        self.hint = ui.label(hint, "drop-hint", xalign=0.5, wrap=True)   # shown while the list is empty
        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sc.set_vexpand(True)
        sc.set_child(self.list)
        area = ui.vbox(0)
        area.set_vexpand(True)
        area.append(self.hint)
        area.append(sc)
        drop = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY)
        drop.connect("drop", lambda _t, value, _x, _y: (on_drop([f.get_path() for f in value.get_files()
                                                                  if f.get_path()]), True)[1])
        area.add_controller(drop)
        return area

    def footer(self, button_text, on_burn):
        self.meter = Meter()
        self.meter.set_hexpand(True)
        self.burn_btn = ui.button(button_text, on_burn, "pill accent")
        self.burn_btn.set_valign(Gtk.Align.CENTER)
        row = ui.hbox(16)
        row.append(self.meter)
        row.append(self.burn_btn)
        return row


class FilesPage(Page):
    title = "Files and folders"
    icon = "folder"
    sub = "A disc that opens on any computer, like a USB stick you can't change. Drag files and folders here."

    def __init__(self, win):
        super().__init__(win)
        self.items = []                       # [path, size or None while counting]
        name_row = ui.hbox(10)
        name_row.append(ui.label("Disc name"))
        self.name = Gtk.Entry(max_length=32, hexpand=True)
        self.name.set_text(datetime.date.today().strftime("Files %b %d %Y"))
        name_row.append(self.name)
        name_row.append(ui.button("Add files…", self.add_files, "pill"))
        name_row.append(ui.button("Add folder…", self.add_folder, "pill"))
        self.append(name_row)
        self.append(self.item_list("Drag files and folders here, or use Add files.", self.add_paths))
        self.append(self.footer("Burn", self.burn))
        self.refresh()

    def add_files(self):
        Gtk.FileDialog(title="Add files").open_multiple(self.win, None, self.picked)

    def add_folder(self):
        Gtk.FileDialog(title="Add folders").select_multiple_folders(self.win, None, self.picked_folders)

    def picked(self, dlg, res):
        try:
            files = dlg.open_multiple_finish(res)
        except GLib.Error:
            return
        self.add_paths([files.get_item(i).get_path() for i in range(files.get_n_items())])

    def picked_folders(self, dlg, res):
        try:
            files = dlg.select_multiple_folders_finish(res)
        except GLib.Error:
            return
        self.add_paths([files.get_item(i).get_path() for i in range(files.get_n_items())])

    def add_paths(self, paths):
        known = {i[0] for i in self.items}
        for p in paths:
            if p and os.path.exists(p) and p not in known:
                item = [p, None]
                self.items.append(item)
                threading.Thread(target=self.count, args=(item,), daemon=True).start()
        if not self.name.get_text().strip() or self.name.get_text().startswith("Files "):
            if len(self.items) == 1 and os.path.isdir(self.items[0][0]):
                self.name.set_text(os.path.basename(self.items[0][0])[:32])
        self.refresh()

    def count(self, item):
        item[1] = tree_size(item[0])
        GLib.idle_add(self.refresh)

    def remove(self, item):
        self.items.remove(item)
        self.refresh()

    def refresh(self):
        self.list.remove_all()
        self.hint.set_visible(not self.items)
        for item in self.items:
            path, size = item
            r = ui.hbox(10, "item-row")
            r.append(Gtk.Image.new_from_icon_name("folder" if os.path.isdir(path) else "text-x-generic"))
            t = ui.vbox(0)
            t.set_hexpand(True)
            t.append(ui.label(os.path.basename(path) or path, ellipsize=True))
            t.append(ui.label(os.path.dirname(path), "dim small", ellipsize=True))
            r.append(t)
            r.append(ui.label("Counting…" if size is None else size_text(size), "num dim"))
            r.append(ui.icon_button("list-remove-symbolic", lambda i=item: self.remove(i), "Take it off the list"))
            self.list.append(r)
        self.update()
        return False

    def total(self):
        used = sum(s or 0 for _p, s in self.items)
        return int(used * 1.01) + (1 << 20) if used else 0      # room for the disc's own index

    def update(self):
        disc = self.win.disc
        fits = self.meter.show(self.total(), disc.capacity(), size_text)
        ready = all(s is not None for _p, s in self.items)
        self.burn_btn.set_sensitive(bool(self.items) and ready and fits and self.win.can_burn())

    def disc_changed(self, disc):
        self.update()

    def burn(self):
        disc = self.win.disc
        name = self.name.get_text().strip() or "Files"
        mapped, taken = [], set()
        for path, _s in self.items:
            base = os.path.basename(path.rstrip("/")) or "disc"
            target, n = base, 2
            while target.lower() in taken:
                target, n = f"{base} ({n})", n + 1
            taken.add(target.lower())
            mapped += ["-map", path, "/" + target]
        keep = disc.state == "appendable" and not disc.rewritable
        cmd = ["xorriso", "-dev" if keep else "-outdev", disc.dev]
        if disc.rewritable and disc.state != "blank":
            cmd += ["-blank", "as_needed"]
        cmd += ["-volid", name, "-joliet", "on", *mapped, "-commit", "-eject", "all"]

        def go():
            self.win.run_job(f"Burning “{name}”", [("cmd", cmd, f"Writing {size_text(self.total())}…")],
                             done=f"“{name}” is ready. The disc has come out of the drive.",
                             after=lambda: (self.items.clear(), self.refresh()))
        if disc.rewritable and disc.state != "blank":
            self.win.confirm("Erase and burn?", f"This {disc.kind} has files on it. They're erased, then the new "
                             "files are written.", "Erase and burn", go)
        else:
            go()


class MusicPage(Page):
    title = "Music CD"
    icon = "audio-x-generic"
    sub = "A CD that plays in any CD player and car stereo, up to 80 minutes. Drag music files here."

    def __init__(self, win):
        super().__init__(win)
        self.tracks = []                       # [path, seconds or None]
        row = ui.hbox(10)
        row.append(ui.spacer())
        row.append(ui.button("Add music…", self.add, "pill"))
        self.append(row)
        self.append(self.item_list("Drag music files here (MP3, M4A, FLAC, Ogg, WAV), or use Add music.", self.add_paths))
        self.append(self.footer("Burn", self.burn))
        self.refresh()

    def add(self):
        f = Gtk.FileFilter(name="Music")
        for ext in AUDIO_EXT:
            f.add_suffix(ext[1:])
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(f)
        Gtk.FileDialog(title="Add music", filters=filters).open_multiple(self.win, None, self.picked)

    def picked(self, dlg, res):
        try:
            files = dlg.open_multiple_finish(res)
        except GLib.Error:
            return
        self.add_paths([files.get_item(i).get_path() for i in range(files.get_n_items())])

    def add_paths(self, paths):
        found = []
        for p in paths:
            if os.path.isdir(p):
                for root, _d, files in os.walk(p):
                    found += [os.path.join(root, f) for f in sorted(files) if f.lower().endswith(AUDIO_EXT)]
            elif p.lower().endswith(AUDIO_EXT):
                found.append(p)
        for p in found:
            t = [p, None]
            self.tracks.append(t)
            threading.Thread(target=self.measure, args=(t,), daemon=True).start()
        self.refresh()

    def measure(self, t):
        t[1] = duration(t[0]) or 0
        GLib.idle_add(self.refresh)

    def move(self, t, step):
        i = self.tracks.index(t)
        j = i + step
        if 0 <= j < len(self.tracks):
            self.tracks[i], self.tracks[j] = self.tracks[j], self.tracks[i]
            self.refresh()

    def remove(self, t):
        self.tracks.remove(t)
        self.refresh()

    def refresh(self):
        self.list.remove_all()
        self.hint.set_visible(not self.tracks)
        for n, t in enumerate(self.tracks, 1):
            path, sec = t
            r = ui.hbox(8, "item-row")
            r.append(ui.label(f"{n}", "num dim"))
            name = ui.label(os.path.splitext(os.path.basename(path))[0], ellipsize=True)
            name.set_hexpand(True)
            r.append(name)
            r.append(ui.label("…" if sec is None else ("can't read" if not sec else time_text(sec)), "num dim"))
            r.append(ui.icon_button("go-up-symbolic", lambda t=t: self.move(t, -1), "Earlier"))
            r.append(ui.icon_button("go-down-symbolic", lambda t=t: self.move(t, 1), "Later"))
            r.append(ui.icon_button("list-remove-symbolic", lambda t=t: self.remove(t), "Take it off the list"))
            self.list.append(r)
        self.update()
        return False

    def update(self):
        disc = self.win.disc
        used = sum(s or 0 for _p, s in self.tracks)
        room = CD_SECONDS if disc.writable and disc.is_cd and (disc.state == "blank" or disc.rewritable) else 0
        fits = self.meter.show(used, room, time_text)
        if disc.writable and not disc.is_cd:
            self.meter.text.set_text("Music discs need a blank CD-R or CD-RW.")
        ready = all(s for _p, s in self.tracks)
        self.burn_btn.set_sensitive(bool(self.tracks) and ready and fits and bool(room) and self.win.can_burn())

    def disc_changed(self, disc):
        self.update()

    def burn(self):
        disc = self.win.disc
        work = tempfile.mkdtemp(prefix="music-", dir=self.win.cache_dir())
        wavs, steps = [], []
        for n, (path, _s) in enumerate(self.tracks, 1):
            wav = os.path.join(work, f"{n:02d}.wav")
            wavs.append(wav)
            steps.append(("cmd", ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", path, "-vn", "-map_metadata", "-1", "-fflags", "+bitexact",
                                   "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", "-flags:a", "+bitexact", wav],
                          f"Getting track {n} of {len(self.tracks)} ready…"))
        burn = ["cdrskin", "-v", f"dev={disc.dev}", "-dao", "-eject"]
        if disc.rewritable:
            burn.append("blank=as_needed")
        steps.append(("cmd", burn + ["-audio", "-pad", *wavs], "Writing the music…"))

        def go():
            self.win.run_job("Burning a music CD", steps, done="The music CD is ready. It has come out of the drive.",
                             cleanup=lambda: shutil.rmtree(work, ignore_errors=True),
                             after=lambda: (self.tracks.clear(), self.refresh()))
        if disc.rewritable and disc.state != "blank":
            self.win.confirm("Erase and burn?", f"This {disc.kind} has something on it. It's erased first.",
                             "Erase and burn", go)
        else:
            go()


class ImagePage(Page):
    title = "Disc image"
    icon = "media-optical"
    sub = "Write an .iso file to a disc exactly as it is, for example a GlassOS or Windows installer."

    def __init__(self, win):
        super().__init__(win)
        self.path, self.size = None, 0
        card = ui.card()
        self.file_label = ui.label("No image chosen.", wrap=True)
        card.append(self.file_label)
        b = ui.button("Choose an image…", self.choose, "pill")
        b.set_halign(Gtk.Align.START)
        card.append(b)
        self.append(card)
        self.append(ui.spacer())
        self.append(self.footer("Burn", self.burn))
        self.update()

    def choose(self):
        f = Gtk.FileFilter(name="Disc images")
        for ext in ("iso", "img"):
            f.add_suffix(ext)
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(f)
        Gtk.FileDialog(title="Choose a disc image", filters=filters).open(self.win, None, self.picked)

    def picked(self, dlg, res):
        try:
            self.set_file(dlg.open_finish(res).get_path())
        except GLib.Error:
            pass

    def set_file(self, path):
        if not path or not os.path.isfile(path):
            return
        self.path, self.size = path, os.path.getsize(path)
        self.file_label.set_text(f"{os.path.basename(path)}, {size_text(self.size)}")
        self.update()

    def update(self):
        disc = self.win.disc
        room = disc.nominal if disc.writable and (disc.state == "blank" or disc.rewritable) else 0
        fits = self.meter.show(self.size, room, size_text)
        self.burn_btn.set_sensitive(bool(self.path) and fits and bool(room) and self.win.can_burn())

    def disc_changed(self, disc):
        self.update()

    def burn(self):
        disc = self.win.disc
        cmd = ["xorriso", "-as", "cdrecord", "-v", f"dev={disc.dev}", "blank=as_needed", "-eject", "padsize=300k",
               self.path]
        name = os.path.basename(self.path)

        def go():
            self.win.run_job(f"Burning {name}", [("cmd", cmd, f"Writing {size_text(self.size)}…")],
                             done=f"{name} is on the disc. It has come out of the drive.")
        if disc.rewritable and disc.state != "blank":
            self.win.confirm("Erase and burn?", f"This {disc.kind} has files on it. They're erased first.",
                             "Erase and burn", go)
        else:
            go()


class CopyPage(Page):
    title = "Save a disc"
    icon = "document-save"
    sub = "Save a data CD, DVD or Blu-ray as an .iso file, to keep it or burn copies later."

    def __init__(self, win):
        super().__init__(win)
        self.info = ui.label("", wrap=True)
        self.append(self.info)
        self.save_btn = ui.button("Save as image…", self.save, "pill accent")
        self.save_btn.set_halign(Gtk.Align.START)
        self.append(self.save_btn)

    def disc_changed(self, disc):
        self.iso = None
        if disc.present and disc.state != "blank" and not self.win.busy:
            try:
                self.iso = iso_info(disc.dev)
            except OSError:
                self.iso = None
        if not disc.present:
            text = "Put in the disc you want to save."
        elif disc.state == "blank":
            text = "This disc is blank."
        elif self.iso:
            text = f"{self.iso[1] or 'This disc'}: {size_text(self.iso[0])}."
        elif disc.audio_tracks:
            text = "This is a music CD. Disc Burner saves data discs only."
        else:
            text = "This disc couldn't be read as a data disc."
        self.info.set_text(text)
        self.save_btn.set_sensitive(bool(self.iso) and not self.win.busy)

    def save(self):
        name = (self.iso[1] or "disc").replace("/", "-") + ".iso"
        dlg = Gtk.FileDialog(title="Save disc as", initial_name=name)
        dlg.save(self.win, None, self.picked)

    def picked(self, dlg, res):
        try:
            out = dlg.save_finish(res).get_path()
        except GLib.Error:
            return
        dev, total = self.win.disc.dev, self.iso[0]

        def copy(progress):
            with open(dev, "rb") as src, open(out, "wb") as dst:
                done = 0
                while done < total:
                    chunk = src.read(min(4 << 20, total - done))
                    if not chunk:
                        raise OSError("The disc ended early.")
                    dst.write(chunk)
                    done += len(chunk)
                    progress(done / total)
        self.win.run_job("Saving the disc", [("py", copy, f"Copying {size_text(total)}…")],
                         done=f"Saved {os.path.basename(out)}.")


class ErasePage(Page):
    title = "Erase a disc"
    icon = "edit-clear"
    sub = "Empty a rewritable disc (CD-RW, DVD-RW, DVD+RW, BD-RE) so it can be used again."

    def __init__(self, win):
        super().__init__(win)
        self.info = ui.label("", wrap=True)
        self.append(self.info)
        self.erase_btn = ui.button("Erase…", self.erase, "pill danger")
        self.erase_btn.set_halign(Gtk.Align.START)
        self.append(self.erase_btn)

    def disc_changed(self, disc):
        ok = disc.present and disc.rewritable and disc.state != "blank"
        if not disc.present:
            self.info.set_text("Put in the disc you want to erase.")
        elif not disc.rewritable:
            self.info.set_text(f"This {disc.kind} can only be written once, so it can't be erased.")
        elif disc.state == "blank":
            self.info.set_text(f"This {disc.kind} is already empty.")
        else:
            self.info.set_text(f"{disc.kind}{', ' + disc.label if disc.label else ''}. Everything on it is erased.")
        self.erase_btn.set_sensitive(ok and self.win.can_burn())

    def erase(self):
        disc = self.win.disc
        self.win.confirm("Erase this disc?", f"Everything on this {disc.kind} is erased.", "Erase",
                         lambda: self.win.run_job("Erasing the disc", [
                             ("cmd", ["xorriso", "-outdev", disc.dev, "-blank", "as_needed", "-eject", "all"],
                              "Erasing…")], done="The disc is empty. It has come out of the drive."))


PAGES = [FilesPage, MusicPage, ImagePage, CopyPage, ErasePage]


# --------------------------------------------------------------------------- the window
class BurnerWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Disc Burner")
        self.add_css_class("glass")
        ui.fit_size(self, 940, 640)
        hb = Gtk.HeaderBar()
        hb.set_title_widget(ui.label("Disc Burner", "card-title"))
        self.set_titlebar(hb)
        ui.drag_by_titlebar(self, hb)
        self.busy, self.proc, self.dev = False, None, None
        self.disc = Disc(None)

        root = ui.hbox(0)
        side = ui.vbox(0, "sidebar-pane")
        side.set_size_request(220, -1)
        self.side = Gtk.ListBox()
        self.side.set_selection_mode(Gtk.SelectionMode.SINGLE)
        side.append(self.side)
        root.append(side)

        main = ui.vbox(14)
        for m in ("start", "end", "top", "bottom"):
            getattr(main, f"set_margin_{m}")(22 if m in ("start", "end") else 18)
        main.set_hexpand(True)

        drive = ui.hbox(12, "card drive-card")
        drive.append(Gtk.Image.new_from_icon_name("media-optical"))
        dt = ui.vbox(2)
        dt.set_hexpand(True)
        self.drive_name = ui.label("", "drive-name", ellipsize=True)
        self.disc_text = ui.label("", "dim small", wrap=True)
        dt.append(self.drive_name)
        dt.append(self.disc_text)
        drive.append(dt)
        self.picker = Gtk.DropDown.new_from_strings([])
        self.picker.set_valign(Gtk.Align.CENTER)
        self.picker.connect("notify::selected", self.picked_drive)
        drive.append(self.picker)
        self.eject_btn = ui.button("Eject", self.eject, "pill")
        self.eject_btn.set_valign(Gtk.Align.CENTER)
        drive.append(self.eject_btn)
        main.append(drive)

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, vexpand=True)
        self.pages = {}
        for cls in PAGES:
            page = cls(self)
            self.pages[cls.__name__] = page
            self.stack.add_named(page, cls.__name__)
            r = Gtk.ListBoxRow()
            rb = ui.hbox(10)
            rb.append(Gtk.Image.new_from_icon_name(cls.icon))
            rb.append(ui.label(cls.title))
            r.set_child(rb)
            r.page = cls.__name__
            self.side.append(r)
        self.side.connect("row-selected", lambda _l, r: r and self.stack.set_visible_child_name(r.page))
        self.side.select_row(self.side.get_row_at_index(0))

        # the burning view: replaces the page while a job runs
        self.work = ui.vbox(12)
        self.work.set_valign(Gtk.Align.CENTER)
        self.work_title = ui.label("", "burn-title", xalign=0.5)
        self.work_step = ui.label("", "dim", xalign=0.5, wrap=True)
        self.work_bar = Gtk.ProgressBar()
        self.work_note = ui.label("", "dim small", xalign=0.5, wrap=True)
        self.work_done = ui.button("Done", self.end_job_view, "pill accent")
        self.work_done.set_halign(Gtk.Align.CENTER)
        for w in (self.work_title, self.work_step, self.work_bar, self.work_note, self.work_done):
            self.work.append(w)
        self.outer = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, vexpand=True)
        self.outer.add_named(self.stack, "pages")
        self.outer.add_named(self.work, "work")
        main.append(self.outer)
        root.append(main)
        self.set_child(root)

        self.connect("close-request", self.on_close)
        self.drives = []
        self.poll()
        GLib.timeout_add_seconds(2, self.poll)

    # ---------------------------------------------------------------- the drive
    def poll(self):
        if self.busy:
            return True
        found = drives()
        if found != self.drives:
            self.drives = found
            self.picker.set_model(Gtk.StringList.new([os.path.basename(d) for d in found]))
            self.picker.set_visible(len(found) > 1)
            self.dev = self.dev if self.dev in found else (found[0] if found else None)
            if self.dev:
                self.picker.set_selected(found.index(self.dev))
        disc = Disc(self.dev)
        if disc.sig != getattr(self.disc, "sig", None) or disc.dev != self.disc.dev:
            if disc.writable and disc.state == "appendable" and not disc.rewritable:
                threading.Thread(target=self.measure, args=(disc,), daemon=True).start()
            self.set_disc(disc)
        return True

    def measure(self, disc):
        try:
            disc.free = measure_free(disc.dev)
        except (OSError, subprocess.SubprocessError):
            disc.free = None
        GLib.idle_add(lambda: self.disc is disc and self.set_disc(disc))

    def picked_drive(self, *_a):
        i = self.picker.get_selected()
        if 0 <= i < len(self.drives) and self.drives[i] != self.dev:
            self.dev = self.drives[i]
            self.disc = Disc(None)
            self.poll()

    def set_disc(self, disc):
        self.disc = disc
        self.drive_name.set_text(disc.drive_name or "Disc drive")
        text = disc.status()
        if disc.dev and not disc.can_write:
            text += " This drive reads discs but can't write them."
        self.disc_text.set_text(text)
        self.eject_btn.set_sensitive(bool(disc.dev) and not self.busy)
        for page in self.pages.values():
            page.disc_changed(disc)
        return False

    def can_burn(self):
        return bool(self.disc.dev) and self.disc.can_write and not self.busy

    def eject(self):
        subprocess.Popen(["eject", self.disc.dev])

    def cache_dir(self):
        os.makedirs(CACHE, exist_ok=True)
        return CACHE

    # ---------------------------------------------------------------- jobs
    def confirm(self, title, body, ok_text, on_ok):
        d = Gtk.Window(transient_for=self, modal=True, title=title, resizable=False)
        d.add_css_class("glass")
        d.set_default_size(420, -1)
        hb = Gtk.HeaderBar(show_title_buttons=False)
        hb.set_title_widget(ui.label(title, "card-title"))
        d.set_titlebar(hb)
        box = ui.vbox(14)
        for m in ("start", "end", "bottom"):
            getattr(box, f"set_margin_{m}")(20)
        box.append(ui.label(body, wrap=True))
        row = ui.hbox(10)
        row.append(ui.spacer())
        cancel = ui.button("Cancel", d.close, "pill")
        row.append(cancel)
        row.append(ui.button(ok_text, lambda: (d.close(), on_ok()), "pill danger"))
        box.append(row)
        d.set_child(box)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", lambda _c, kv, *_a: (d.close(), True)[1] if kv == Gdk.KEY_Escape else False)
        d.add_controller(keys)
        d.present()
        cancel.grab_focus()

    def run_job(self, title, steps, done, cleanup=None, after=None):
        """Run steps one after another: ("cmd", argv, text) or ("py", fn(progress), text)."""
        self.busy = True
        self.set_disc(self.disc)
        self.work_title.set_text(title)
        self.work_bar.set_fraction(0)
        self.work_note.set_text("Keep the disc in the drive. It comes out by itself when it's done.")
        self.work_done.set_visible(False)
        self.outer.set_visible_child_name("work")
        if self.disc.dev and mounted(self.disc.dev):
            subprocess.run(["udisksctl", "unmount", "-b", self.disc.dev], capture_output=True)
        self.job = {"steps": list(steps), "n": len(steps), "i": 0, "done": done, "cleanup": cleanup, "after": after}
        self.next_step()

    def next_step(self):
        job = self.job
        if not job["steps"]:
            self.finish(True, job["done"])
            return
        kind, what, text = job["steps"].pop(0)
        job["i"] += 1
        self.work_step.set_text(text)
        base, span = (job["i"] - 1) / job["n"], 1 / job["n"]
        if job["n"] > 1 and kind == "cmd" and what[0] == "ffmpeg":
            span = 0.4 / (job["n"] - 1)            # getting tracks ready is quick next to writing them
            base = span * (job["i"] - 1)
        elif job["n"] > 1 and kind == "cmd" and what[0] == "cdrskin":
            base, span = 0.4, 0.6

        def progress(frac):
            GLib.idle_add(self.work_bar.set_fraction, base + span * max(0.0, min(1.0, frac)))

        if kind == "py":
            def run():
                try:
                    what(progress)
                    GLib.idle_add(self.next_step)
                except OSError as e:
                    GLib.idle_add(self.finish, False, str(e))
            threading.Thread(target=run, daemon=True).start()
            return
        self.work_bar.set_fraction(base)
        try:
            self.proc = subprocess.Popen(what, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0)
        except OSError as e:
            self.finish(False, f"{what[0]} isn't installed ({e.strerror}).")
            return
        tracks = sum(1 for a in what if a.endswith(".wav")) if what[0] == "cdrskin" else 1
        threading.Thread(target=self.watch, args=(self.proc, progress, tracks), daemon=True).start()

    def watch(self, proc, progress, tracks):
        tail, buf = [], b""
        while True:
            chunk = proc.stdout.read(512)
            if not chunk:
                break
            buf += chunk
            parts = re.split(rb"[\r\n]", buf)
            buf = parts.pop()
            for raw in parts:
                line = raw.decode("utf-8", "replace").strip()
                if not line:
                    continue
                tail = (tail + [line])[-40:]
                frac = parse_progress(line, tracks)
                if frac is not None:
                    progress(frac)
                if re.search(r"[Ff]ixating|[Cc]losing|[Ss]ync", line):
                    GLib.idle_add(self.work_step.set_text, "Finishing the disc…")
        code = proc.wait()
        if code == 0:
            progress(1.0)
            GLib.idle_add(self.next_step)
        else:
            GLib.idle_add(self.finish, False, explain(tail, code))

    def finish(self, ok, text):
        job, self.proc = self.job, None
        if job.get("cleanup"):
            job["cleanup"]()
        self.busy = False
        self.work_title.set_text("Done" if ok else "That didn't work")
        self.work_step.set_text(text)
        self.work_note.set_text("" if ok else "If it was a write-once disc, it may not be usable now.")
        if ok:
            self.work_bar.set_fraction(1)
            if job.get("after"):
                job["after"]()
            if not self.is_active():
                subprocess.Popen(["notify-send", "-a", "Disc Burner", "-i", "media-optical", "Disc Burner", text])
        self.work_done.set_visible(True)
        self.disc = Disc(None)
        self.poll()
        return False

    def end_job_view(self):
        self.outer.set_visible_child_name("pages")

    def on_close(self, *_a):
        if not self.busy:
            return False
        self.confirm("Stop burning?", "The disc may not be usable afterwards.", "Stop",
                     lambda: (self.proc and self.proc.terminate(), self.destroy()))
        return True


def parse_progress(line, tracks=1):
    """How far along, 0 to 1, from xorriso's or cdrskin's progress lines, or None."""
    m = re.search(r"Track (\d+): +(\d+) of +(\d+) MB", line)        # cdrskin counts each track
    if m:
        if not int(m.group(3)):
            return None
        return (int(m.group(1)) - 1 + int(m.group(2)) / int(m.group(3))) / max(1, tracks)
    m = re.search(r"(\d+) of +(\d+) MB written", line)               # xorriso -as cdrecord
    if m and int(m.group(2)):
        return int(m.group(1)) / int(m.group(2))
    m = re.search(r"Writing: +\S+ +([\d.]+)%", line)                # xorriso
    if m:
        return float(m.group(1)) / 100
    m = re.search(r"([\d.]+)% done", line)                          # xorriso blanking
    if m:
        return float(m.group(1)) / 100
    return None


def explain(tail, code):
    """Plain words for the usual failures, else xorriso's or cdrskin's own last complaint."""
    text = "\n".join(tail)
    if re.search(r"[Pp]ermission denied|[Oo]peration not permitted", text):
        return "Disc Burner isn't allowed to use the drive. Log out and back in, then try again."
    if re.search(r"[Nn]o media|[Nn]o disc|not present", text):
        return "There's no disc in the drive."
    if re.search(r"not enough|[Ii]nsufficient|exceeds|too large", text):
        return "That's more than fits on this disc."
    bad = [ln for ln in tail if re.search(r"FAILURE|SORRY|FATAL|[Ee]rror", ln)]
    msg = (bad or tail or [f"It stopped with error {code}."])[-1]
    return re.sub(r"^(xorriso|cdrskin|libburn)\s*:\s*(FAILURE|SORRY|FATAL|NOTE)?\s*:?\s*", "", msg)


class BurnerApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_OPEN)

    def window(self):
        if not self.get_active_window():
            ui.apply_css(CSS)
            BurnerWindow(self)
        return self.get_active_window()

    def do_activate(self):
        self.window().present()

    def do_open(self, files, _n, _hint):
        """Opening an .iso from Files goes straight to burning it."""
        win = self.window()
        path = files[0].get_path() if files else None
        if path:
            win.side.select_row(win.side.get_row_at_index(PAGES.index(ImagePage)))
            win.pages["ImagePage"].set_file(path)
        win.present()


if __name__ == "__main__":
    GLib.set_prgname(APP_ID)
    sys.exit(BurnerApp().run(sys.argv))
