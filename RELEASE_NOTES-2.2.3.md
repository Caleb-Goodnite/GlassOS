# GlassOS 2.2.3

GlassOS 2.2.3 adds printing. It comes in two versions: amd64 for 64-bit Intel and AMD PCs, and
arm64 for ARM computers with UEFI firmware, such as virtual machines on Apple Silicon Macs.

## What's new since 2.2.2

- **Print from any app:** apps with a Print button, such as MuseScore, the text editor and
  Firefox, can now print. **Print to File** saves a PDF.
- **Printers find themselves:** a printer or all-in-one on your Wi-Fi, or plugged in with USB,
  shows up by itself with no driver to install. Nearly every printer from the last ten years
  works this way.
- **Older printers:** drivers for older HP, Epson, Brother and Canon printers are included, and
  **Add a printer…** sets them up.
- **Settings > Printers:** see your printers and what's waiting to print, make one the default,
  print a test page, cancel printing, or remove a printer.
- **Glass Browser:** **Print…** in the menu, and **Ctrl+P**.

Finding network printers only looks for them: GlassOS never announces your computer on the
network.

## Install

1. Write the ISO to a USB stick (4 GB or larger), turn off Secure Boot, and start from the stick.
2. Choose **Install GlassOS**.
3. Pick a disk, then choose **Erase the whole disk** or **Keep what's on it** (dual boot).

Computers already running GlassOS get these changes from Settings > Software Update. No reinstall
is needed.

## Files

| File | For |
|---|---|
| `GlassOS-2.2.3-amd64.iso` | 64-bit Intel and AMD PCs (UEFI and older BIOS) |
| `GlassOS-2.2.3-arm64.iso` | ARM computers and virtual machines with UEFI |

Check a download against its `.sha256` file: `shasum -a 256 -c GlassOS-2.2.3-amd64.iso.sha256`.
