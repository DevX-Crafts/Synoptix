# Synoptix vX.Y.Z

Release date: YYYY-MM-DD
Release type: Alpha / Beta / RC / Stable
Git tag: vX.Y.Z
Commit: <sha>

## Overview

A concise explanation of what this release delivers, based on verified changes.

## What's New

- List actual features introduced in this version.

## Improvements

- List real performance, usability, or architecture improvements.

## Bug Fixes

- List verified fixes.

## Breaking Changes

- None.
- If present: explain the incompatible change and migration steps.

## Downloads

Only include artifacts that were actually built and uploaded for this tag.

| Operating System | Architecture | Package | Download | SHA-256 (see SHA256SUMS.txt) |
|---|---|---|---|---|
| Windows | x86_64 | NSIS `.exe` | `https://github.com/DevX-Crafts/Synoptix/releases/download/vX.Y.Z/Synoptix-vX.Y.Z-windows-x86_64-setup.exe` | see checksum file |
| Windows | x86_64 | MSI `.msi` | `https://github.com/DevX-Crafts/Synoptix/releases/download/vX.Y.Z/Synoptix-vX.Y.Z-windows-x86_64.msi` | see checksum file |
| macOS | ARM64 | DMG | `https://github.com/DevX-Crafts/Synoptix/releases/download/vX.Y.Z/Synoptix-vX.Y.Z-macos-arm64.dmg` | see checksum file |
| macOS | x86_64 | DMG | `https://github.com/DevX-Crafts/Synoptix/releases/download/vX.Y.Z/Synoptix-vX.Y.Z-macos-x86_64.dmg` | see checksum file |
| Linux | x86_64 | AppImage | `https://github.com/DevX-Crafts/Synoptix/releases/download/vX.Y.Z/Synoptix-vX.Y.Z-linux-x86_64.AppImage` | see checksum file |
| Linux | x86_64 | DEB | `https://github.com/DevX-Crafts/Synoptix/releases/download/vX.Y.Z/Synoptix-vX.Y.Z-linux-amd64.deb` | see checksum file |
| Linux | x86_64 | RPM | `https://github.com/DevX-Crafts/Synoptix/releases/download/vX.Y.Z/Synoptix-vX.Y.Z-linux-x86_64.rpm` | see checksum file |
| Android | Universal / ABI-specific | APK | `https://github.com/DevX-Crafts/Synoptix/releases/download/vX.Y.Z/Synoptix-vX.Y.Z-android-<abi>.apk` | see checksum file |
| Android | Universal | AAB | `https://github.com/DevX-Crafts/Synoptix/releases/download/vX.Y.Z/Synoptix-vX.Y.Z-android.aab` | see checksum file |

## Installation

### Windows
- Download the `.exe` (NSIS) or `.msi` artifact for `x86_64`.
- If the build is unsigned, Windows SmartScreen may warn. Verify checksum before running.
- Install and launch Synoptix.

### macOS
- Download the DMG matching your CPU (Apple Silicon or Intel). Do not guess architecture.
- If unsigned/not notarized, Gatekeeper may block it; verify checksum and follow macOS open prompts only for trusted artifacts.
- Drag Synoptix to Applications.

### Linux
- AppImage: `chmod +x Synoptix-...AppImage && ./Synoptix-...AppImage`
- DEB: `sudo dpkg -i Synoptix-...linux-amd64.deb`
- RPM: `sudo rpm -i Synoptix-...linux-x86_64.rpm`

### Android
- APK: enable install from trusted source only after checksum verification.
- AAB: for Play distribution only (not directly installable).

### iOS
- iOS binaries are distributed via TestFlight/App Store when configured; no direct unsigned IPA install instructions.

## System Requirements

- List only verified requirements for this release.
- Desktop releases bundle the required local extraction engine/runtime when implemented.
- If OCR models are downloaded separately: name, size, consent, checksum, storage location, and offline behavior must be documented.

## Verification

Download `SHA256SUMS.txt` from the same release.

Windows PowerShell:
```powershell
Get-FileHash .\Synoptix-vX.Y.Z-windows-x86_64-setup.exe -Algorithm SHA256
Get-Content .\SHA256SUMS.txt
```

macOS:
```sh
shasum -a 256 ./Synoptix-vX.Y.Z-macos-arm64.dmg
cat SHA256SUMS.txt
```

Linux:
```sh
sha256sum -c SHA256SUMS.txt
```

## Known Issues

- List verified limitations.

## Signing / Security

- State whether Windows Authenticode, macOS signing/notarization, Android signing, and iOS signing were used.
- If unsigned: clearly label as unsigned. Do not claim notarization/signing.

## Upgrade Notes

- Describe config/data migration steps if any.

## Full Changelog

- Compare: `https://github.com/DevX-Crafts/Synoptix/compare/<previous-tag>...vX.Y.Z`
- Source: `https://github.com/DevX-Crafts/Synoptix/tree/vX.Y.Z`
