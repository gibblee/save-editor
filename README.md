# save-editor

Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)

The "Save Garage" tab runs Save Garage (GPL v3, additional terms in `repo/vendor/save-garage/NOTICE`), from the
HelloMoon-1 fork. This app is a modified work that includes it, not the official Save Garage; NotHGM does not make,
check or support it. The 3D viewer (`repo/ui/viewer3d.js`) is Save Garage's, with three.js and meshoptimizer (MIT).
Clothing pictures and 3D models are read from savegarage.dev when shown, and are not included.

## Windows and macOS

The app is the same on both: a native window (`native/`, Rust: tao + wry) that starts the Python engine (`repo/engine`)
and shows its page. Player data stays in the user folder, never next to the app.

| | Windows | macOS |
|---|---|---|
| Build | `python tools/release.py` (one `GTA6 Editor.exe`) | `python3 tools/build_mac.py` on a Mac, or Actions > mac-app > Run workflow |
| Output | `GTA6 Editor.exe` | `native/dist/<arch>/GTA6 Save Editor.app` and `native/dist/GTA6SaveEditor-mac-<arch>.zip` |
| Python | the PC's Python 3.14, packed in the exe, unpacked once to `%LOCALAPPDATA%\GTA6SaveEditor\runtime` | Python 3.14 from python-build-standalone (pinned, SHA-256 checked), inside the app, run in place |
| Data | `%LOCALAPPDATA%\GTA6SaveEditor\data` | `~/Library/Application Support/GTA6SaveEditor/data` |
| Updates | drop-in exe in `...\GTA6SaveEditor\updates` | replace the app |

Mac builds:

- `--arch arm64` (Apple Silicon, the default on those Macs) or `--arch x86_64` (Intel). Both build on an Apple Silicon Mac.
- Needs Rust (`rustup`) and the Xcode command line tools (`xcode-select --install`).
- Without `--sign`, the app is signed ad hoc. The first time, macOS blocks it: open **System Settings → Privacy &
  Security** and click **Open Anyway**. With `--sign "Developer ID Application: ..." --notary-profile NAME`, it is
  signed and notarized and opens without a warning.
- On first use, allow access to devices on the local network (the PS5) and, if the macOS firewall is on, incoming
  connections for `python3.14`.
- The app includes `travail/` (donor save, Xeno catalogue, save history) only when it is built on a machine that has it.
  The GitHub Actions build does not.
