# Offline validation report

**Build tested** `c9dca12`, Alder Reach standalone desktop prototype. [Native build and validation run](https://github.com/samiralhaydari/Ninja-Saga-Private-Server-Experiment/actions/runs/46379310059)

## Network isolation

- **Linux workspace** — the extracted package passed the full GUI scenario under seccomp with IPv4, IPv6, and packet sockets blocked. Both game launches were traced with `strace`.
- **Linux hosted runner** — the packaged playthrough and relaunch passed in fresh network and mount namespaces. Loopback was down and no network adapter was attached. IPv4 and IPv6 input, output, and forwarding policies were all `DROP`. The mount namespace hid host services under `/run`. Separate IPv4, IPv6, and TCP loopback probes confirmed the block. [Linux job](https://github.com/samiralhaydari/Ninja-Saga-Private-Server-Experiment/actions/runs/46379310059/job/141714309052)
- **Windows hosted runner** — the extracted EXE passed launch, save creation, close, and relaunch with active per-executable inbound and outbound firewall blocks. The Windows scope was launch and persistence with the runner adapter connected. [Windows job](https://github.com/samiralhaydari/Ninja-Saga-Private-Server-Experiment/actions/runs/46379310059/job/141714308521)

The Linux trace gate checks for IPv4, IPv6, packet socket, bind, and listen calls. It checks Unix socket destinations and permits the local X display and failed lookups of the absent name service cache. This covers HTTP, AMF, DNS, TCP, WebSocket, and CDN traffic during the tested path.

## Packaged Linux gameplay

- Created and selected local profiles, finished orientation, and reopened the character after exit. Cancelled deletion once, then confirmed deletion of a disposable profile. Verified its character was removed and SQLite foreign keys remained valid.
- Solved the beacon puzzle, cleared both waves, completed the main story and festival relay, and checked that first clears and the daily patrol could not be repeated immediately. Claimed the daily task and scratch ticket once.
- Exercised Attack, Dodge, Charge, Pulse, Mend, and Run. Verified lingering damage, reward application, level-up, and all four rank promotions.
- Bought, equipped, unequipped, and sold gear. Checked the equipment bonus in the next battle and consumed a purchased draught. Learned and equipped Glint and upgraded advanced studies. Ordinary techniques use fixed levels. Equipment changes apply between encounters.
- Adopted two companions, set one active, trained the other at the Villa, learned and observed Soothing Trill, and verified the saved companion XP, levels, and move.
- Reopened the local save and verified character rank, loadout, upgrades, companions, mission flags, and that consumed or sold items remained absent.

Run the checks using `tools/validate_network_namespace.sh` and `tools/validate_offline_desktop.py` as wired in the desktop workflow. This report applies to the original standalone prototype. The stock AIR client and historical feature parity are outside the tested build.
