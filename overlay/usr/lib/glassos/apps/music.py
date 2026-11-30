#!/usr/bin/env python3
"""Glass Music: play audio files from the computer or any mounted media."""
import sys

sys.path.insert(0, "/usr/lib/glassos")
import gi  # noqa: E402

gi.require_version("Gst", "1.0")
gi.require_version("Gtk", "4.0")
from gi.repository import Gio, GLib, Gst, Gtk  # noqa: E402

import glassui as ui  # noqa: E402
from music_files import display_title, is_audio_name  # noqa: E402


CSS = """
.music-sidebar { min-width: 214px; padding: 18px 12px; background: alpha(#ffffff, 0.035); }
.music-brand { padding: 4px 10px 22px; }
.music-brand-icon { min-width: 38px; min-height: 38px; padding: 0; border-radius: 12px;
                    background: alpha(#6aa8ff, 0.75); color: #fff; }
.music-brand-title { font-size: 18px; font-weight: 800; }
.music-brand-sub { color: alpha(#ffffff, 0.66); font-size: 11px; }
.music-sidebar-title { margin: 4px 10px 7px; color: alpha(#ffffff, 0.55); font-size: 11px; }
.music-nav button { min-height: 38px; padding: 0 11px; border-radius: 10px; color: alpha(#ffffff, 0.78);
                   background: transparent; border: none; }
.music-nav button:hover { background: alpha(#ffffff, 0.08); color: #fff; }
.music-nav button.active { color: #fff; background: alpha(#6aa8ff, 0.25); }
.music-nav button image { margin-right: 9px; }
.music-sidebar-note { padding: 14px 10px 4px; color: alpha(#ffffff, 0.64); font-size: 11px; line-height: 1.45; }
.music-content { padding: 20px 28px 0; }
.music-toolbar { min-height: 42px; }
.music-title { font-size: 28px; font-weight: 800; }
.music-count { color: alpha(#ffffff, 0.62); font-size: 12px; }
entry.music-search { min-width: 190px; min-height: 34px; padding: 0 12px; }
.music-hero { margin-top: 18px; padding: 18px 20px; border-radius: 18px;
              background: linear-gradient(135deg, alpha(#6aa8ff, 0.27), alpha(#ffffff, 0.055));
              border: 1px solid alpha(#ffffff, 0.12); border-top-color: alpha(#ffffff, 0.30); }
.music-hero-kicker { color: #c7dcff; font-size: 11px; }
.music-hero-title { margin-top: 3px; font-size: 21px; font-weight: 750; }
.music-hero-copy { color: alpha(#ffffff, 0.73); font-size: 12px; }
.track-header { padding: 16px 14px 7px; color: alpha(#ffffff, 0.52); font-size: 11px; }
.track-row { min-height: 54px; padding: 7px 12px; border-radius: 11px; }
.track-row:hover { background: alpha(#ffffff, 0.07); }
.track-row.active { background: alpha(#6aa8ff, 0.17); }
.track-number { min-width: 27px; color: alpha(#ffffff, 0.52); font-size: 11px; }
.track-icon { min-width: 32px; min-height: 32px; margin-right: 11px; padding: 0; border-radius: 9px;
              color: #c7dcff; background: alpha(#ffffff, 0.08); }
.track-title { font-size: 13px; font-weight: 650; }
.track-source { color: alpha(#ffffff, 0.58); font-size: 11px; }
.music-empty { padding: 48px 24px; }
.music-empty image { color: alpha(#ffffff, 0.48); }
.music-empty-title { margin-top: 10px; font-size: 18px; font-weight: 700; }
.music-empty-copy { color: alpha(#ffffff, 0.66); font-size: 12px; }
.music-status { min-height: 28px; padding: 6px 10px; color: #ffd479; font-size: 11px; }
.music-player { min-height: 88px; padding: 13px 18px; border-top: 1px solid alpha(#ffffff, 0.12);
                background: alpha(#10121c, 0.56); }
.now-cover { min-width: 48px; min-height: 48px; padding: 0; border-radius: 12px; color: #c7dcff;
             background: linear-gradient(145deg, alpha(#6aa8ff, 0.60), alpha(#ffffff, 0.10)); }
.now-title { font-size: 12px; font-weight: 700; }
.now-source { color: alpha(#ffffff, 0.60); font-size: 10px; }
.player-control { min-width: 34px; min-height: 34px; padding: 0; }
.player-main { min-width: 42px; min-height: 42px; padding: 0; }
.player-time { min-width: 39px; color: alpha(#ffffff, 0.62); font-size: 10px; font-feature-settings: "tnum"; }
.player-seek { min-width: 70px; }
.player-volume { min-width: 70px; }
.music-content scale trough { min-height: 5px; }
.music-content scale slider { min-width: 15px; min-height: 15px; }
"""


def format_time(nanoseconds):
    seconds = max(0, int(nanoseconds / Gst.SECOND))
    return f"{seconds // 60}:{seconds % 60:02d}"


def iter_audio_files(folder):
    """Yield audio files below a mounted folder, ignoring unreadable entries."""
    try:
        enum = folder.enumerate_children(
            "standard::name,standard::type,standard::content-type",
            Gio.FileQueryInfoFlags.NONE,
            None,
        )
    except GLib.Error:
        return
    while True:
        try:
            info = enum.next_file(None)
        except GLib.Error:
            break
        if info is None:
            break
        child = folder.get_child(info.get_name())
        if info.get_file_type() == Gio.FileType.DIRECTORY:
            yield from iter_audio_files(child)
        elif is_audio_name(info.get_name(), info.get_content_type() or ""):
            yield child
    enum.close(None)


class MusicWindow(Gtk.ApplicationWindow):
    def __init__(self, app, player):
        super().__init__(application=app, title="Music")
        self.add_css_class("glass")
        ui.fit_size(self, 980, 660)
        self.player = player
        self.tracks = []
        self.current = -1
        self.duration = 0
        self.updating_position = False

        header = Gtk.HeaderBar()
        header.set_title_widget(ui.label("Music", "card-title"))
        self.set_titlebar(header)
        ui.drag_by_titlebar(self, header)

        root = ui.hbox(0)
        root.set_vexpand(True)
        root.append(self.build_sidebar())

        right = ui.vbox(0)
        right.set_hexpand(True)
        right.set_vexpand(True)
        right.append(self.build_content())
        right.append(self.build_player())
        root.append(right)
        self.set_child(root)

        bus = self.player.get_bus()
        bus.add_signal_watch()
        bus.connect("message", self.on_message)
        GLib.timeout_add(250, self.update_position)

    def build_sidebar(self):
        sidebar = ui.vbox(0, "music-sidebar")
        brand = ui.hbox(10, "music-brand")
        icon = Gtk.Image.new_from_icon_name("audio-x-generic-symbolic")
        icon.set_pixel_size(22)
        icon.add_css_class("music-brand-icon")
        brand.append(icon)
        text = ui.vbox(2)
        text.append(ui.label("Music", "music-brand-title"))
        text.append(ui.label("GlassOS player", "music-brand-sub"))
        brand.append(text)
        sidebar.append(brand)

        sidebar.append(ui.label("Library", "music-sidebar-title"))
        nav = ui.vbox(3, "music-nav")
        library = Gtk.Button(label="Library")
        library.set_icon_name("audio-x-generic-symbolic")
        library.add_css_class("active")
        library.set_sensitive(False)
        nav.append(library)
        sidebar.append(nav)
        sidebar.append(ui.label(
            "Open songs from your computer, a USB drive, or a mounted DVD. Files stay where they are.",
            "music-sidebar-note", wrap=True,
        ))
        return sidebar

    def build_content(self):
        content = ui.vbox(0, "music-content")
        content.set_vexpand(True)

        toolbar = ui.hbox(10, "music-toolbar")
        title_box = ui.vbox(2)
        title_box.set_hexpand(True)
        title_box.append(ui.label("Library", "music-title"))
        self.count = ui.label("0 songs", "music-count")
        title_box.append(self.count)
        toolbar.append(title_box)
        self.search = Gtk.SearchEntry(placeholder_text="Search songs")
        self.search.add_css_class("music-search")
        self.search.set_tooltip_text("Search the songs in your library")
        self.search.connect("search-changed", self.filter_tracks)
        toolbar.append(self.search)
        toolbar.append(ui.button("Open files", self.choose_files, "pill accent"))
        toolbar.append(ui.button("Open folder", self.choose_folder, "pill"))
        content.append(toolbar)

        hero = ui.vbox(3, "music-hero")
        hero.append(ui.label("Your music", "music-hero-kicker"))
        hero.append(ui.label("A calmer place for your songs.", "music-hero-title"))
        hero.append(ui.label(
            "Add tracks from any mounted location. Music plays them directly without importing copies.",
            "music-hero-copy", wrap=True,
        ))
        content.append(hero)

        content.append(ui.label("Songs", "track-header"))
        self.list = Gtk.ListBox()
        self.list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.list.set_activate_on_single_click(True)
        self.list.add_css_class("plain")
        self.list.connect("row-activated", lambda _box, row: self.play_index(row.track_index))
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)
        scroll.set_child(self.list)
        content.append(scroll)

        self.empty = ui.vbox(4, "music-empty")
        self.empty.set_halign(Gtk.Align.CENTER)
        empty_icon = Gtk.Image.new_from_icon_name("folder-music-symbolic")
        empty_icon.set_pixel_size(48)
        self.empty.append(empty_icon)
        self.empty.append(ui.label("Your library is empty", "music-empty-title", xalign=0.5))
        self.empty.append(ui.label(
            "Open audio files or choose a folder to get started.", "music-empty-copy", xalign=0.5,
        ))
        self.empty.append(ui.button("Open files", self.choose_files, "pill accent"))
        content.append(self.empty)
        self.status = ui.label("", "music-status", wrap=True)
        content.append(self.status)
        return content

    def build_player(self):
        player = ui.hbox(12, "music-player")
        cover = Gtk.Image.new_from_icon_name("audio-x-generic-symbolic")
        cover.set_pixel_size(22)
        cover.add_css_class("now-cover")
        player.append(cover)

        now = ui.vbox(2)
        now.set_size_request(120, -1)
        now.set_valign(Gtk.Align.CENTER)
        self.now_title = ui.label("Nothing playing", "now-title", ellipsize=True)
        self.now_source = ui.label("Choose a song to begin", "now-source", ellipsize=True)
        now.append(self.now_title)
        now.append(self.now_source)
        player.append(now)

        controls = ui.hbox(4)
        controls.set_valign(Gtk.Align.CENTER)
        self.previous = ui.icon_button("media-skip-backward-symbolic", self.previous_track, "Previous song", "round player-control")
        self.play = ui.icon_button("media-playback-start-symbolic", self.toggle_play, "Play", "round accent player-main")
        self.next = ui.icon_button("media-skip-forward-symbolic", self.next_track, "Next song", "round player-control")
        for button in (self.previous, self.play, self.next):
            controls.append(button)
        player.append(controls)

        self.elapsed = ui.label("0:00", "player-time", xalign=1.0)
        player.append(self.elapsed)
        self.seek = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 1, 1)
        self.seek.set_draw_value(False)
        self.seek.set_hexpand(True)
        self.seek.add_css_class("player-seek")
        self.seek.connect("value-changed", self.seek_changed)
        player.append(self.seek)
        self.total = ui.label("0:00", "player-time")
        player.append(self.total)

        self.volume = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 1, 0.01)
        self.volume.set_value(0.85)
        self.volume.set_draw_value(False)
        self.volume.add_css_class("player-volume")
        self.volume.set_tooltip_text("Volume")
        self.volume.connect("value-changed", lambda scale: self.player.set_property("volume", scale.get_value()))
        player.append(self.volume)
        self.player.set_property("volume", self.volume.get_value())
        self.previous.set_sensitive(False)
        self.next.set_sensitive(False)
        self.set_player_buttons(False)
        return player

    def choose_files(self):
        dialog = Gtk.FileDialog()
        dialog.set_title("Open audio files")
        dialog.open_multiple(self, None, self.files_chosen, None)

    def choose_folder(self):
        dialog = Gtk.FileDialog()
        dialog.set_title("Open a music folder")
        dialog.select_folder(self, None, self.folder_chosen, None)

    def files_chosen(self, dialog, result, _data):
        try:
            files = dialog.open_multiple_finish(result)
        except GLib.Error:
            return
        self.add_files([files.get_item(i) for i in range(files.get_n_items())])

    def folder_chosen(self, dialog, result, _data):
        try:
            folder = dialog.select_folder_finish(result)
        except GLib.Error:
            return
        # shortcut: folder scans run on GTK's thread, use async enumeration when removable libraries grow large.
        self.add_files(list(iter_audio_files(folder)))

    def add_files(self, files):
        existing = {track["uri"] for track in self.tracks}
        added = 0
        for file in files:
            is_cd = file.get_uri().startswith("cdda://")
            if is_cd:
                candidates = (file,)
            else:
                try:
                    info = file.query_info(
                        "standard::type,standard::content-type",
                        Gio.FileQueryInfoFlags.NONE,
                        None,
                    )
                except GLib.Error:
                    continue
                if info.get_file_type() == Gio.FileType.DIRECTORY:
                    candidates = iter_audio_files(file)
                elif is_audio_name(file.get_basename() or "", info.get_content_type() or ""):
                    candidates = (file,)
                else:
                    continue
            for candidate in candidates:
                uri = candidate.get_uri()
                if uri in existing:
                    continue
                name = candidate.get_basename() or uri
                title = f"Track {name}" if uri.startswith("cdda://") else display_title(name)
                self.tracks.append({"file": candidate, "uri": uri, "title": title, "name": name})
                existing.add(uri)
                added += 1
        self.render_tracks()
        if added:
            self.show_status(f"Added {added} song{'s' if added != 1 else ''}.")
            if self.current < 0:
                self.play_index(0)
        elif not self.tracks:
            self.show_status("No audio files were found in that folder.")

    def add_cd(self):
        source = Gst.ElementFactory.make("cdiocddasrc", None)
        if not source:
            self.show_status("Audio CD playback is not available on this system.")
            return
        source.set_state(Gst.State.PAUSED)
        source.get_state(5 * Gst.SECOND)
        ok, count = source.query_duration(Gst.Format.get_by_nick("track"))
        source.set_state(Gst.State.NULL)
        if not ok or count < 1:
            self.show_status("No audio tracks were found on the CD.")
            return
        self.add_files([Gio.File.new_for_uri(f"cdda://{track}") for track in range(1, int(count) + 1)])

    def render_tracks(self):
        ui.clear(self.list)
        for index, track in enumerate(self.tracks):
            row = Gtk.ListBoxRow()
            row.track_index = index
            row.add_css_class("track-row")
            if index == self.current:
                row.add_css_class("active")
            line = ui.hbox(10)
            line.set_valign(Gtk.Align.CENTER)
            line.append(ui.label(str(index + 1), "track-number", xalign=1.0))
            icon = Gtk.Image.new_from_icon_name("audio-x-generic-symbolic")
            icon.set_pixel_size(17)
            icon.add_css_class("track-icon")
            line.append(icon)
            names = ui.vbox(2)
            names.set_hexpand(True)
            names.append(ui.label(track["title"], "track-title", ellipsize=True))
            names.append(ui.label(track["name"], "track-source", ellipsize=True))
            line.append(names)
            row.set_child(line)
            self.list.append(row)
        self.count.set_text(f"{len(self.tracks)} song{'s' if len(self.tracks) != 1 else ''}")
        self.empty.set_visible(not self.tracks)
        self.previous.set_sensitive(self.current > 0)
        self.next.set_sensitive(0 <= self.current < len(self.tracks) - 1)
        self.filter_tracks(self.search)

    def filter_tracks(self, entry):
        query = entry.get_text().strip().casefold()
        row = self.list.get_first_child()
        while row:
            track = self.tracks[row.track_index]
            row.set_visible(not query or query in track["title"].casefold() or query in track["name"].casefold())
            row = row.get_next_sibling()

    def play_index(self, index):
        if not 0 <= index < len(self.tracks):
            return
        self.current = index
        self.duration = 0
        self.player.set_state(Gst.State.NULL)
        self.player.set_property("uri", self.tracks[index]["uri"])
        self.player.set_state(Gst.State.PLAYING)
        self.update_now_playing()
        self.render_tracks()

    def toggle_play(self):
        if self.current < 0 and self.tracks:
            self.play_index(0)
            return
        state = self.player.get_state(0)[1]
        self.player.set_state(Gst.State.PAUSED if state == Gst.State.PLAYING else Gst.State.PLAYING)

    def previous_track(self):
        if self.current > 0:
            self.play_index(self.current - 1)

    def next_track(self):
        if self.current + 1 < len(self.tracks):
            self.play_index(self.current + 1)

    def seek_changed(self, scale):
        if self.updating_position or self.current < 0 or not self.duration:
            return
        self.player.seek_simple(Gst.Format.TIME, Gst.SeekFlags.FLUSH | Gst.SeekFlags.KEY_UNIT,
                                int(scale.get_value() * Gst.SECOND))

    def update_position(self):
        if self.current >= 0:
            ok, position = self.player.query_position(Gst.Format.TIME)
            if ok:
                self.updating_position = True
                self.seek.set_range(0, max(1, self.duration / Gst.SECOND))
                self.seek.set_value(position / Gst.SECOND)
                self.updating_position = False
                self.elapsed.set_text(format_time(position))
        return True

    def on_message(self, _bus, message):
        if message.type == Gst.MessageType.EOS:
            self.next_track()
        elif message.type == Gst.MessageType.ERROR:
            error, _debug = message.parse_error()
            self.player.set_state(Gst.State.NULL)
            self.set_player_buttons(False)
            self.show_status(f"Could not play {self.tracks[self.current]['name']}: {error.message}")
        elif message.type == Gst.MessageType.DURATION_CHANGED:
            ok, duration = self.player.query_duration(Gst.Format.TIME)
            if ok:
                self.duration = duration
                self.total.set_text(format_time(duration))
        elif message.type == Gst.MessageType.STATE_CHANGED and message.src == self.player:
            _old, new, _pending = message.parse_state_changed()
            self.set_player_buttons(new == Gst.State.PLAYING)

    def update_now_playing(self):
        track = self.tracks[self.current]
        self.now_title.set_text(track["title"])
        self.now_source.set_text(track["name"])
        self.elapsed.set_text("0:00")
        self.total.set_text("0:00")
        self.set_player_buttons(True)

    def set_player_buttons(self, playing):
        self.play.set_sensitive(self.current >= 0)
        self.play.set_icon_name("media-playback-pause-symbolic" if playing else "media-playback-start-symbolic")
        self.play.set_tooltip_text("Pause" if playing else "Play")

    def show_status(self, text):
        self.status.set_text(text)
        GLib.timeout_add_seconds(5, lambda: self.status.set_text("") or False)


class MusicApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="os.glass.Music", flags=Gio.ApplicationFlags.HANDLES_OPEN)
        self.add_main_option("cd", 0, GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
                             "Open the audio CD", None)
        Gst.init(None)
        self.player = Gst.ElementFactory.make("playbin", "player")

    def do_startup(self):
        Gtk.Application.do_startup(self)
        action = Gio.SimpleAction.new("open-cd", None)
        action.connect("activate", lambda *_: self.open_cd())
        self.add_action(action)

    def do_handle_local_options(self, options):
        if not options.contains("cd"):
            return -1
        self.register(None)
        if self.get_is_remote():
            self.activate_action("open-cd", None)
            return 0
        self.start_cd = True
        return -1

    def open_cd(self):
        win = self.window()
        win.present()
        win.add_cd()

    def window(self):
        if not self.get_active_window():
            ui.apply_css(CSS)
            MusicWindow(self, self.player)
        return self.get_active_window()

    def do_activate(self):
        if getattr(self, "start_cd", False):
            self.start_cd = False
            self.open_cd()
        else:
            self.window().present()

    def do_open(self, files, _n_files, _hint):
        win = self.window()
        win.present()
        win.add_files(files)


if __name__ == "__main__":
    GLib.set_prgname("os.glass.Music")
    sys.exit(MusicApp().run(sys.argv))
