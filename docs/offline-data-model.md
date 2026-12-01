# Phase 2 AIR data contract

The Windows AIR build loads the 15 compressed catalogs from the fork's `public/game_data` directory. These define items, skills, enemies, missions, pets and other static data. The staged client reads them using its existing catalog loader.

Regenerate the audit from the branch root.

```sh
python tools/build_offline_data.py /tmp/ninja-air-catalog-audit
```

The generated `manifest.json` records the pinned source revision, data hashes, per-catalog ID lists and missing references. The audit checks 7,509 committed client files and parses 11,140 rows. It found 152 missing asset paths and 37 missing ID references in the reference checks. The manifest also records duplicate IDs and the difference between `talents.bin` and its JSON sibling. The preview uses the BIN version because that is what the existing AIR loader reads.

The current device save is `offline-characters-v1.json` in AIR application storage. The root object contains `version: 1` and an ordered `characters` array. The original six character cards correspond to the six positions in that array. Each character stores its ID, name, gender, hair number and color, and initial element, level, rank, XP and currency values. Equipped starter gear and skills resolve against existing catalog IDs. The client writes a pending file before replacing the save. It rejects unsupported versions and malformed records.

Profile selection, inventory and mission progress need their own persisted state before they can participate in the save contract.
