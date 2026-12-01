# Phase 1 client network map

Baseline `ecf9012d885d1c89fd5f42791eed4f37f90f2edd`, original `Custom Client/NS Custom Client V1/NinjaSage.swf`, SHA-256 `cff6e62d30a96bc4c122c72aace70cf4cbbaddb91a4d430ac41d0335a660e0cc`. Locations refer to the FFDec 26.6.0 ActionScript export. This document describes the original client. A disposition specifies how the offline build should handle a dependency.

- **Remove** the transport, browser handoff, online authentication, telemetry, or server-directed maintenance.
- **Local replacement** supplies the required data or operation in the AIR process using bundled assets and local saves.
- **Offline-disabled** keeps a server-only feature or an unadapted legacy code path inaccessible. A local gameplay operation can still use a separately identified route.

The [call-site index](client-network-call-sites.tsv) records the SWF, ActionScript class, line, containing function, operation and disposition for 1,806 statically identified references. It also records AMF response callbacks and the top-level fields read directly by same-class callbacks where they could be resolved. The [asset manifest](../data/manifest.json) records individual packaged paths and catalog references. Multiple references can belong to one operation. The index covers exported source and includes transport helpers even when their runtime reachability is unproven.

## Entry point and startup

`META-INF/AIR/application.xml` identifies `NSCUSTOM` and loads `NinjaSage.swf`. The SWF's symbol-class export binds root symbol `0` to `main`. The root calls `AppManager.boot(this, stage)`. The following sequence is in `Managers/AppManager.as`.

| Task | Baseline operation | Disposition |
| --- | --- | --- |
| `InitTask` | Creates the named BulkLoader instances and main managers, reads `ninja_sage` settings, loads the click sound and optionally queries the host browser through `ExternalInterface`. | Local replacement for initialization and bundled sound. Remove the browser query from the AIR path. |
| `VersionCheckTask` | `SystemLogin.checkVersion` handles success, update and maintenance states. Success supplies session setup, CDN and storage cleanup metadata, with optional PvP and chat addresses. | Remove the remote version and session handshake. Supply any needed build metadata locally. |
| `StorageLoader` | Loads 15 `game_data/*.bin` files, zlib-decompresses them, parses JSON and initializes the compiled data libraries. Sends `Analytics.libraries` on completion. | Local replacement using the bundled BINs. Remove analytics. |
| `ColorCheckTask` | A JSON fetch populates `Character.rgb_data` from `data`, which defaults to an empty object. | Local replacement using compiled defaults or bundled color data. |
| `ImageDownloadTask` | `EventsService.get` supplies `events`, which can list seasonal images through `events.seasonal[].img`. | Local replacement with bundled event metadata and images for supported content. |
| `StorageDeleteTask` | Persists a cleanup marker in the shared settings object and enumerates app-private storage based on server-provided version metadata. | Remove server-directed deletion. |
| `Managers.LoginManager` | The original task sequence opens the online login panel. | Local replacement with local profile selection. Remove online registration and credential persistence. |

## AMF transport and response contracts

`Managers.AmfManager.service` forwards its method name, parameters, response callback and error/reconnect options to `amf.amfConnect`. Some classes instantiate `amfConnect` directly. The wrapper calls the compiled `https://ninjasage.test/amf` gateway through `NetConnection` and delivers results through a responder. Remove this transport and its reconnect path. Move the operations needed by offline gameplay into the AIR client. The index includes the method alone for ordinary calls and the literal subcommand when a service uses `executeService`.

| Call and consumer | Response read by the client | Disposition |
| --- | --- | --- |
| `SystemLogin.loginUser` → `LoginManager.logResponse` | `status`, account ID, session state, event visibility, seasonal identifiers and banners. Other statuses select error or maintenance screens. | Local replacement for profile selection. Remove remote authentication and session state. |
| `SystemLogin.registerUser` → `LoginManager.regResponse` | `status` selects success or an error response. | Remove online account registration. |
| `SystemLogin.getAllCharacters` → `CharacterSelect.charResponse` | `status`, `total_characters`, account tier, tokens, emblem duration and `account_data[]`. The latter fills up to six slots with character identity, appearance, level, rank, elements, talents and currency. The empty-account response initializes empty slots. | Local replacement from the active profile. |
| `CharacterService.characterRegister` → `CharacterCreate.regResponse` | The UI submits the chosen name, gender, element, hairstyle number and colors. `status` indicates whether the character was created. The baseline success path returns to login. | Local replacement that writes the selected character to the active profile. |
| `CharacterService.deleteCharacter` → `Popups.CharacterDelete` | The response selects the success or error path after the existing confirmation UI. | Local replacement for confirmed character deletion. |
| `SystemLogin.getCharacterData` → `CharacterSelect.getLoginResponse` | `character_sets` supplies equipped gear, skills, colors and optional animations. `character_inventory`, `character_slots`, `character_points`, `character_data` and `pet_data` hydrate the character. Also reads recruits, events, flags and clan metadata. Success opens the Village and HUD. | Local replacement for character state and local companions. Offline-disable clan and online account data. |
| `CharacterService.getInfo` → `Combat.CharacterModel.handleCharacterData` | Nested `character_data`, `character_points`, `character_sets`, `character_inventory` and `pet_data` feed the character model. | Local replacement for the selected player. Offline-disable remote player, friend and PvP lookups. |
| `CharacterService.getMissionRoomData` → `MissionRoom.onGetMissionData` | `status`, `recruit` for party slots and `daily` for remaining attempts. Mission definitions come from the loaded catalog. | Local replacement from mission definitions, local counters and companions. |
| `BattleSystem.startMission` → `MissionRoom.onStartMissionAmf` | Successful response supplies a battle identifier. The client builds the teams and scene from its selected mission. | Local replacement for eligibility and encounter creation. Remove server battle identifiers from the offline flow. |
| `BattleSystem.finishMission` → `Battle.onBattleFinishAmf` | `status`, `xp`, `level`, `level_up` and the reward tuple `result` (XP, gold, items). | Local replacement for results, progression and persisted rewards. |
| `BattleSystem.startSageScrollMiniGame` / `finishSageScrollMiniGame` | The start callback checks status and opens the background's SWF as a mini-game. Mission SWF finish callbacks consume the reward response. | Local replacement for puzzle entry, completion and rewards. |

Other AMF routes are indexed by call site. Local replacements cover PvE missions and exams, local recruits, equipment and items, skills and talents, pet ownership and training, and supported local event and reward mechanics. Disable live multiplayer, friend and clan operations, shared histories, online mail, leaderboards, giveaways, premium membership and real-money checkout. Local event or shop content can use the bundled definitions without the online promotion or payment path.

## Gameplay running in the AIR client

- `Storage/MissionLibrary` and `id/ninjasage/features/MissionRoom` provide mission definitions, category lists and the selection flow. `Combat/BattleManager` and `BattleLoader` join the selected scene, character and enemy definitions.
- `Combat/AgilityBarManager` and `BattleTimer` handle turn order and timing. `ActionsManager`, `HealthManager`, `EffectsManager`, `StatsManager` and `SkillHandler` handle action selection, HP/CP, status effects, stats and skill execution. `EnemyModel.getAttack` and `PetModel.getAttack` choose combat actions in the client.
- `Combat/Battle` and `Popups/MissionReward` render the fight and reward screen. The baseline still delegates mission entry, reward authority and progress to AMF. The compiled exam branches in `main.as` also load scripts from individual exam SWFs.
- The external mission exports contain old tutorial-notice code, including `ninjasaga/Main.as` references to an account registration tutorial notice. The audit did not establish a reachable dedicated Academy Student tutorial in this fork. The catalog's level-one academy battle is a separately identified mission.

## Asset and local file sources

| Source or loader | Baseline route | Disposition |
| --- | --- | --- |
| Root and timeline symbols | `main.loadPanel` resolves classes compiled into the main SWF. The AIR descriptor, captive runtime and application icons are packaged alongside it. | Local replacement via the existing package and embedded symbols. |
| `Util.url` and `StoreAsset` | Relative path resolves through `File.applicationDirectory`, then `File.applicationStorageDirectory`. An HTTP(S) input passes through. A missing file triggers a CDN download into app storage through `URLLoader` and `FileStream`. | Local replacement via the application package. Remove HTTP passthrough, CDN fallback and cache writes. |
| `BulkLoader` and loading types | String requests pass through URL substitution, which can call `Util.url`. Prebuilt `URLRequest` objects and loaders that use raw paths require independent review. Image, binary, text, sound and video loaders consume the resolved request. Local video uses `NetConnection.connect(null)`. | Local replacement using packaged paths. Offline-disable untrusted remote or runtime-supplied inputs. |
| `main.loadExternalSwfPanel` and `onExternalSwfPanelLoaded` | Load `swfpanels/<name>.swf`. The normal branch attaches the loaded timeline to `id.ninjasage.features.<name>` in the main SWF. The alternate branch resolves a constructor from the loaded SWF's application domain. | Local replacement for supported panels and their reviewed script branches. Offline-disable online-only panels. |
| `main.loadMissionMiniGame`, exam stage loaders, `loadSwf` and `loadSkillSWF` | Load `mission/<id>.swf`, `skills/<id>.swf`, or another folder plus SWF ID. Exam and puzzle entry points resolve classes from the asset SWF. | Local replacement for reviewed scenes, effects and gameplay. Offline-disable embedded legacy transport. |
| `NinjaLoader`, `OutfitManager` and `NinjaSage.loadIconSWF` | Compose SWF paths using folder, catalog ID, outfit component and gender as applicable. Includes `items/`, `pets/`, `enemy/`, `npcs/`, `consumables/`, `materials/` and `essentials/`. `NinjaLoader` has a direct relative `URLRequest` route. | Local replacement using the bundled asset manifest and original symbols. |
| `SoundAS` / `SoundManager` | Sound events and music resolve `sounds/<id>.mp3`. SoundManager constructs its own request. | Local replacement from bundled audio. |
| Promotion and live social images | `GetPromotion` consumes the banner URL and optional browser link. `UI_Profile`, `WallOfFame` and social panels can load clan banners supplied at runtime. | Offline-disable remote assets and remove external browser handoffs. Use only bundled imagery in retained offline UI. |
| `SharedObject.getLocal("ninja_sage")` | Init and options read and write local preferences. Login uses the same object to store online sign-in data. Stats and options expose local reset paths. | Local replacement for preferences, with a scope limited to intended settings. Remove credential storage and broad resets that can touch future saves. |
| `LocalConnection` | Used by `Optimizer` and a bundled memory helper as an AIR/Flash local cleanup mechanism. | Local replacement for cleanup. This is local IPC rather than a server dependency. |

## Network paths outside the main AMF dispatcher

| Path | Dependency | Disposition |
| --- | --- | --- |
| `Clan` and `Crew` through `Http` / `RequestWrapper` | Separate JSON HTTP transport for membership, clan and crew events, requests, rankings and battles. | Offline-disabled, including authenticated JSON requests. |
| `Panels.ClanVillage` and `id.ninjasage.features.ArenaRewards` | Rewards panels fetch JSON through BulkLoader outside AMF. | Offline-disabled for live clan and Shadow War rewards feeds. |
| `PvPSocket`, `PvP` and `ClanWarLeaderboard` | Socket.IO, live room updates, spectators and standings. The PvP address can be supplied by the version response and otherwise has a loopback fallback. | Offline-disabled, including polling, websocket and policy-file requests. |
| `RealtimeChat` / `Panels.WorldChat` | Socket connection to an address selected through client configuration, with world/clan channel handling. | Offline-disabled. |
| `navigateToURL` and browser bridges | External account help, merchant pages, promotional links, social sites, leaderboards and update links. | Remove. |
| Legacy mission libraries | `mission_201`, `mission_204`, and `mission_247` through `mission_251` include older `ninjasaga` libraries with their own AMF connection, browser hooks and loaders. These classes can exist in an SWF without being called by its AIR entry point. | Offline-disable the independent legacy transports and their dependent routes. Adapt the reviewed exam entry points and their calls to the parent AIR client locally. |
| Direct callbacks from other mission SWFs | `mission_57` and `mission_58` call Chunin completion. `mission_200` through `mission_204` contain Special Jounin callbacks. `mission_247` through `mission_251` contain Ninja Tutor callbacks. `mission_279` through `mission_281` call puzzle completion. | Local replacement for exam and puzzle transitions, time extensions and rewards. Calls that use the parent AMF manager are distinct from independent legacy transport. |

## Reproducing the audit

Use JPEXS FFDec 26.6.0. From the fork root, export the original main SWF to a working directory outside the checkout.

```sh
java -jar /path/to/ffdec.jar -export script,symbolClass /tmp/ninja-phase1-main \
  "Custom Client/NS Custom Client V1/NinjaSage.swf"
```

The main export contains 796 ActionScript files. The active package contains 7,456 SWFs and eight backups. Decode the active SWF bodies, walk their tag headers and nested sprite tags, and select AVM1 action or AVM2 ABC tags. The scan found 99 active SWFs with ABC, including the main SWF. The other 7,357 had no action or ABC tags in the scanned bodies. Exporting the 98 additional scripted SWFs produced 1,790 ActionScript files. Of these, the 72 files in `swfpanels/` contain 31 exported scripts and had no direct network sink matches. Several use network actions implemented by the main SWF's panel wrapper.

The index records static call sites and destination sources, including dynamic arguments whose values arrive from a response or are composed at runtime. FFDec output can omit or simplify bytecode, so this audit establishes dispositions for observed paths. It does not establish runtime reachability of every branch or prove the application has zero network activity. That requires the offline runtime validation phase.
