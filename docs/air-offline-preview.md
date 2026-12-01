# Ninja Sage AIR offline preview

The build stages the existing AIR client from the fork. It applies local startup and save handling to the main SWF and copies the bundled catalogs into the staged client. The checkout's original files stay intact.

Use Python 3, Java, and FFDec 26.6.0.

```powershell
python tools/build_air_offline_preview.py --ffdec C:/tools/ffdec/ffdec.jar --output C:/games/ninja-offline
```

Open `NSCUSTOM.exe` in the output folder on Windows. The client starts on its existing character selection screen. Use an empty slot to create a character, then select it to open the village and character HUD. This build uses one device save with up to six characters. Open **Mission Room → Grade C → Hardworking Ninja** for the bundled level-one battle. Use the existing combat controls. Victory saves the catalog’s XP and gold. The stage exposes the starter mission only.

The save is `offline-characters-v1.json` in the AIR application storage directory, usually `%APPDATA%/id.ninjasage/Local Store`. Startup errors appear in `offline-startup.log` in the same directory.

The GitHub Windows check stages a disposable copy with synthetic button clicks. It creates a character, relaunches into the village, wins the starter battle using the existing controls, and checks the save and reloaded HUD. Windows Firewall blocks the launcher in both directions throughout the check.
