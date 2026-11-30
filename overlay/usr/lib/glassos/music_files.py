"""Small audio-file checks shared by Glass Music and its tests."""
from pathlib import Path


AUDIO_EXTENSIONS = frozenset({
    ".aac", ".aif", ".aiff", ".ape", ".flac", ".m4a", ".m4b", ".m4p",
    ".mp3", ".mp4", ".oga", ".ogg", ".opus", ".wav", ".webm", ".wma",
})


def is_audio_name(name, content_type=""):
    """Return whether GIO or the filename says this file can contain audio."""
    return content_type.startswith("audio/") or Path(name).suffix.lower() in AUDIO_EXTENSIONS


def display_title(name):
    """Use a readable title without pretending the filename contains artist metadata."""
    return Path(name).stem or name
