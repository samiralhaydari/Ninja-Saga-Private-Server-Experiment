# Alder Reach desktop package

Extract the portable archive before launching **AlderReach.exe** on Windows or **AlderReach** on Linux. The package includes Python, Tk, SQLite, the original app icon, the catalog manifest, and both save schemas. It runs independently of the source checkout and stock AIR client.

The title screen opens at 1280×720 when space permits. The character HUD shows rank, level, XP, and wallet balances. The bottom toolbar opens the village, Missions, Profile, Techniques, Gear, Items, Companions, and Options. F11 toggles fullscreen. Escape leaves it from the main screen. Options saves fullscreen and text size to the selected local profile.

## Build on the target OS

Use Python 3.10 or later with Tk and SQLite support. From the repository root run:

```text
python -m pip install pyinstaller==6.16.0
python tools/build_desktop.py --output packages
```

The script produces a Windows ZIP or Linux tarball under `packages/`. Use a build host compatible with the target architecture. On Linux, older target distributions can require building on an older compatible host. The game keeps saves in the same application-data directory as the source version. Use `--save <path>` to select another database.

Linux x86-64 verification used the extracted executable with Internet sockets blocked. It exercised profile and character creation, orientation, combat, rewards, and relaunch. The Windows workflow builds and smoke-tests a native ZIP when the fork allows Actions.

See the [offline validation report](offline-validation-report.md) for the Phase 11 packages and test coverage.
