# GlassOS 2.2.1

GlassOS 2.2.1 adds Disc Burner and puts discs and USB drives on the desktop. It comes in two
versions: amd64 for 64-bit Intel and AMD PCs, and arm64 for ARM computers with UEFI firmware, such
as virtual machines on Apple Silicon Macs.

## What's new since 2.2.0

- **Disc Burner:** a new app for CDs, DVDs and Blu-rays. Burn files and folders, make a music CD
  that plays in any CD player (from MP3, FLAC, Ogg or WAV), write a disc image such as an .iso,
  save a data disc as an .iso, and erase rewritable discs. A meter shows whether everything fits
  before anything is written. Opening an .iso from Files goes straight to burning it.
- **Discs and USB drives on the desktop:** each one shows as an icon in the top-right corner while
  it's in the computer. Double-click opens it; right-click has **Eject**. A USB stick says when
  it's safe to unplug.
- **The Eject key** on keyboards that have one opens the disc drive.

## Install

1. Write the ISO to a USB stick (4 GB or larger), turn off Secure Boot, and start from the stick.
2. Choose **Install GlassOS**.
3. Pick a disk, then choose **Erase the whole disk** or **Keep what's on it** (dual boot).

Computers already running GlassOS get these changes from Settings > Software Update. No reinstall
is needed.

## Files

| File | For |
|---|---|
| `GlassOS-2.2.1-amd64.iso` | 64-bit Intel and AMD PCs (UEFI and older BIOS) |
| `GlassOS-2.2.1-arm64.iso` | ARM computers and virtual machines with UEFI |

Check a download against its `.sha256` file: `shasum -a 256 -c GlassOS-2.2.1-amd64.iso.sha256`.
