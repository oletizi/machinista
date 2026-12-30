# Machinista Beta — Pi 4 / Pi 5

## First installation

Download the Pi 4/Pi 5 image and its SHA-256 checksum. Verify the checksum,
then write the compressed image with Raspberry Pi
Imager (Use custom). Use a spare SD card of 8 GB or larger and complete write
verification. Writing an image erases the selected card. Retain the image's
prepared user/network configuration rather than applying Imager customizations.

On first boot allow a few minutes for storage preparation.
With no router connection, join `Machinista-XXXX` (last four Wi-Fi MAC hex digits),
password `machinista`, then open http://10.42.0.1:8080. Set up your router in Wi-Fi;
rejoin that network and open http://machinista.local:8080. Ethernet also works.

The system account is `machinista`, initial password `machinista`. SSH is initially
disabled and can be enabled in System/WebUI. Shut down through System > Power
or the WebUI before unplugging power. The WebUI has no login; use a trusted LAN.

## Access the SD card on a computer

The Pi 4/Pi 5 image creates an exFAT volume named **MACHINISTA** in the free
space after the Linux system partition on its first boot. Start the Pi once,
wait for Machinista to become available, and shut down before removing the SD
card. macOS and Windows can then open **MACHINISTA** alongside the boot volume.

- **Samples** contains the SD library. Copy audio files into `Samples/Library`.
- **Sample Kits** contains complete Machinista kits and expansion folders,
  including their samples, previews and artwork. Copy the whole kit or expansion
  folder to keep its metadata and assets together. Use the WebUI to convert
  native Maschine or MPC expansions before copying them as Machinista kits.
- **Projects** contains the project files and their associated assets. Back up
  the whole folder, along with **Samples** for projects that use the library.
- **Exports** contains the folders written with **SD CARD** as the export destination.

To move from an older image, back up your projects, sample library and sample
kits before flashing, then restore them into the corresponding folders on
**MACHINISTA**. On the old Linux partition the kits are in
`/home/machinista/Machinista/presets/Groups`.

## Included

- Current engine and workflows for Mikro MK1/MK2, MK1/MK2, MK3 and Maschine+
  in controller mode, with per-device display/pad settings.
- Built-in Machinista Synth, 264 original sounds in 13 category banks plus Init.
- 32 newly programmed Oberheim-style OB-Xd patches in four original CC0 banks.
  OB-Xd itself is installed separately; these banks become playable after that.
- WebUI sample/project transfers, Sounds/patch-bank management and synth editor.
- Twelve built-in studio effects, plus Machinista Ducktor, with parameter automation.
- Individual effect/synth machine graphics on monochrome and color controllers.
- 128/256-frame hardware audio queues where supported; internal DSP blocks remain 256 frames.
- Signed Beta/Release updater available to everyone.
- Eight English/German controller manuals.

The sample library and initial project are empty. No external LV2 binaries,
manufacturer ROMs, downloaded commercial banks or personal data are included.
Optional ARM64 plug-ins and matching sources are in the linked add-on repositories.
The separate OB-Xd patch ZIP permits manual import on an existing installation.

## Beta qualification

ARM64 build, native tests, Python regressions, image service/WebUI smoke tests,
file readback and checksum reports accompany this build. Hardware cold boot,
controller/audio operation, reconnect, Wi-Fi and first-install tests on your
actual Pi remain necessary. A QEMU ARM VM does not emulate Raspberry Pi hardware.
This is a test beta, not a guarantee of completed Pi 4/Pi 5 hardware qualification.
