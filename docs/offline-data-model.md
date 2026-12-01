# Phase 2 AIR data contract

The Windows AIR build loads the 15 compressed catalogs from the fork's `public/game_data` directory. These define items, skills, enemies, missions, pets and other static data. The staged client reads them using its existing catalog loader.

Regenerate the audit from the branch root.

```sh
python tools/build_offline_data.py /tmp/ninja-air-catalog-audit
```

The generated `manifest.json` records the pinned source revision, data hashes, per-catalog ID lists and missing references. The audit checks 7,509 committed client files and parses 11,140 rows. It found 152 missing asset paths and 37 missing ID references in the reference checks. The manifest also records duplicate IDs and the difference between `talents.bin` and its JSON sibling. The preview uses the BIN version because that is what the existing AIR loader reads.

The current device save is `offline-characters-v1.json` in AIR application storage. The root object contains `version: 1` and an ordered `characters` array. The original six character cards correspond to the six positions in that array. Each character stores its ID, name, gender, hair number and color, element, level, rank, XP, available attribute points and currency values. A starter mission victory updates the saved XP, level, available points and gold together. Equipped starter gear and skills resolve against existing catalog IDs. The client writes a pending file before replacing the save. It rejects unsupported versions and malformed records.

Profile selection, inventory and mission progress need their own persisted state before they can participate in the save contract.

Additive v1 fields use defaults when loading earlier v1 saves. A future incompatible layout needs to read v1, validate the converted records and write a separate versioned file before it starts using the new format. Keep the v1 file available for recovery.
