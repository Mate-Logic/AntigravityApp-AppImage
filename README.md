# Antigravity AppImage

[![Publish](https://github.com/Mate-Logic/AntigravityApp-AppImage/actions/workflows/release.yml/badge.svg)](https://github.com/Mate-Logic/AntigravityApp-AppImage/actions/workflows/release.yml)

An unofficial, community-maintained mirror of Google's **official** Antigravity
AppImages (the desktop agent, not the IDE) for Linux **x86_64** and **aarch64**,
with zsync update support.

Looking for the IDE? See [AntigravityIDE-AppImage](https://github.com/Mate-Logic/AntigravityIDE-AppImage).

## Download

Download the [latest release](https://github.com/Mate-Logic/AntigravityApp-AppImage/releases/latest).
These permanent links always point to the newest version:

- x86_64: <https://github.com/Mate-Logic/AntigravityApp-AppImage/releases/latest/download/Antigravity-x86_64.AppImage>
- aarch64: <https://github.com/Mate-Logic/AntigravityApp-AppImage/releases/latest/download/Antigravity-aarch64.AppImage>

Every release contains both AppImages, their zsync update files, the
SHA-256, MD5, and SHA-512 manifests, and `SOURCE-SHA256` with the digests of
the official files they come from. The release notes contain a checksum table
for each AppImage.

This project is not affiliated with Google. The application is always
downloaded from Google's servers.

## Run

```bash
chmod +x Antigravity-*.AppImage
./Antigravity-x86_64.AppImage
```

## Updates

Each AppImage embeds update information pointing to this repository's latest
release, so [Gear Lever](https://flathub.org/apps/it.mijorus.gearlever),
[AppImageUpdate](https://github.com/AppImageCommunity/AppImageUpdate), and
other zsync-based updaters can update it, downloading only the changed blocks.

## How it works

Google does not link these AppImages on its
[download page](https://antigravity.google/download). They sit next to the
`Antigravity.tar.gz` that the page links, and the x86_64 one is listed in the
auto-update manifest that the app itself reads (`resources/app-update.yml`
inside the official archive points to it).

The scheduled workflow runs every six hours and also supports manual runs. A
manual run can set `force` to republish the current files. The workflow:

1. Reads the x86_64 auto-update manifest and the official download page, and picks the newest build of the two (the page usually gets a version a few days before the manifest).
2. Downloads `linux-x64/Antigravity.AppImage` and `linux-arm/Antigravity.AppImage` from that build. When the build is the one in the manifest, the x86_64 file must match Google's SHA-512 and size. Both files must be type 2 AppImages of the right architecture.
3. Compares their SHA-256 digests with the `SOURCE-SHA256` asset of the latest release and stops when nothing changed.
4. Writes the update information (`gh-releases-zsync|Mate-Logic|AntigravityApp-AppImage|latest|Antigravity-<arch>.AppImage.zsync`) into the reserved, empty `.upd_info` section of each AppImage. Nothing is compiled or repackaged: only those bytes of the runtime header change, and the application payload stays byte-for-byte Google's.
5. Generates the `.zsync` files and checksums, and publishes a release tagged with the upstream version, such as `v2.39.0`.

Google's manifest SHA-512 is a vendor checksum, not a signed attestation, and
there is no ARM manifest, so the aarch64 file is only checked for its format
and architecture.

## Local inspection

```bash
python3 scripts/resolve-release.py      # downloads both official AppImages into source/
python3 scripts/embed-update-info.py source/Antigravity-x86_64.AppImage \
  'gh-releases-zsync|Mate-Logic|AntigravityApp-AppImage|latest|Antigravity-x86_64.AppImage.zsync'
./source/Antigravity-x86_64.AppImage --appimage-updateinformation
```

## License

The scripts and workflow in this repository are distributed under the MIT
License. See [LICENSE](LICENSE). Antigravity and its trademarks belong to
Google LLC.
