# Graphical AIR startup

This branch starts from the fork's existing Windows AIR client. Its build script stages a separate copy, edits the startup in the existing SWF, and adds the 15 original local BIN catalogs. Runtime art and the village come directly from that client.

```text
python tools/build_air_offline_preview.py --ffdec <path-to-ffdec.jar> --output <new-folder>
```

Use JPEXS FFDec 26.6.0. The script validates the pinned client hash and checks the edited methods by decompiling the result. The Windows workflow checks launch with inbound and outbound blocks on the captive launcher, and requires the readiness marker emitted after local data loading and village placement.

This is a startup-only preview. Village interaction is disabled. Offline character creation, saves, and gameplay still need to be connected to the AIR client.
