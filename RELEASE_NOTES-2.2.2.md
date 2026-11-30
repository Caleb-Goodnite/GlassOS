# GlassOS 2.2.2

GlassOS 2.2.2 adds the Music app, burns M4A and F4A music to CDs, and keeps you signed in to
websites. It comes in two versions: amd64 for 64-bit Intel and AMD PCs, and arm64 for ARM computers
with UEFI firmware, such as virtual machines on Apple Silicon Macs.

## What's new since 2.2.1

- **Music:** a new app that plays music from the computer, USB sticks and other drives, and audio
  CDs. Right-click a music CD on the desktop and choose **Play**.
- **Disc Burner takes M4A and F4A music:** music CDs can now be made from .m4a, .f4a, .aac and
  ALAC files, as well as WMA, APE and WavPack, on top of MP3, FLAC, Ogg and WAV.
- **ffmpeg is installed:** Disc Burner uses it to turn music into CD audio. Software Update adds it
  by itself.
- **Glass Browser keeps you signed in:** cookies are now saved, so signing in to a site such as
  Apple Music lasts after the browser closes or the computer restarts. Private windows still keep
  nothing, and Clear Browsing Data still removes everything.

## Install

1. Write the ISO to a USB stick (4 GB or larger), turn off Secure Boot, and start from the stick.
2. Choose **Install GlassOS**.
3. Pick a disk, then choose **Erase the whole disk** or **Keep what's on it** (dual boot).

Computers already running GlassOS get these changes from Settings > Software Update. No reinstall
is needed.

## Files

| File | For |
|---|---|
| `GlassOS-2.2.2-amd64.iso` | 64-bit Intel and AMD PCs (UEFI and older BIOS) |
| `GlassOS-2.2.2-arm64.iso` | ARM computers and virtual machines with UEFI |

Check a download against its `.sha256` file: `shasum -a 256 -c GlassOS-2.2.2-amd64.iso.sha256`.
