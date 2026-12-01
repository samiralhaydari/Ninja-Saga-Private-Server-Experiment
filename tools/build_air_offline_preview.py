"""Stage the fork's graphical AIR client with local startup data."""

import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
CLIENT = ROOT / "Custom Client" / "NS Custom Client V1"
GAME_DATA = ROOT / "Database" / "Laragon" / "ninjasage" / "public" / "game_data"
MAIN_SHA256 = "cff6e62d30a96bc4c122c72aace70cf4cbbaddb91a4d430ac41d0335a660e0cc"
CATALOGS = (
    "accessory-effect", "animation", "arena-effect", "back_item-effect", "enemy",
    "gamedata", "library", "mission", "npc", "pet", "senjutsu", "skill-effect",
    "skills", "talents", "weapon-effect",
)
STOCK_TASKS = (
    "new InitTask(this.main,this.stage),new VersionCheckTask(this.main),"
    "new StorageLoader(),new ColorCheckTask(),new ImageDownloadTask(this.main),"
    "true ? new StorageDeleteTask() : null"
)
LOCAL_TASKS = "new InitTask(this.main,this.stage),new StorageLoader()"
PREVIEW = """this.startupTrace("Attaching the village");
         Character.clan_season_number = "";
         Character.crew_season_number = "";
         Character.sw_season_number = "";
         var village:* = this.main.loadPanel("Panels.Village",true);
         if(village.stage == null || village.numChildren == 0 || village.width <= 0 || village.height <= 0)
         {
            throw new Error("Village display objects were not attached.");
         }
         village.mouseChildren = false;
         village.mouseEnabled = false;
         village.tabChildren = false;
         var ready:FileStream = new FileStream();
         ready.open(File.applicationStorageDirectory.resolvePath("offline-village-ready.txt"),FileMode.WRITE);
         ready.writeUTFBytes("Local catalogs loaded. Village attached.");
         ready.close();"""
TRACE_METHODS = """      private function startupTrace(message:String) : void
      {
         try
         {
            var stream:FileStream = new FileStream();
            stream.open(File.applicationStorageDirectory.resolvePath("offline-startup.log"),FileMode.APPEND);
            stream.writeUTFBytes(message + "\\n");
            stream.close();
         }
         catch(error:Error)
         {
            trace(error.message);
         }
      }

      private function startupUncaught(event:*) : void
      {
         this.startupTrace("Uncaught: " + String(event.error));
         if(event.error is Error)
         {
            this.startupTrace(Error(event.error).getStackTrace());
         }
      }

"""


def replace_once(source, before, after):
    if source.count(before) != 1:
        raise ValueError(f"The pinned ActionScript no longer matches {before.splitlines()[0]!r}")
    return source.replace(before, after, 1)


def prepare_app_manager(source):
    source = replace_once(source, "import Storage.StorageLoader;", (
        "import Storage.StorageLoader;\n   import Storage.Character;"
    ))
    source = replace_once(source, "import flash.utils.setTimeout;", (
        "import flash.utils.setTimeout;\n   import flash.filesystem.File;"
        "\n   import flash.filesystem.FileMode;\n   import flash.filesystem.FileStream;"
    ))
    source = replace_once(source, STOCK_TASKS, LOCAL_TASKS)
    source = replace_once(source, 'this.main.loadPanel("Managers.LoginManager");', PREVIEW)
    source = replace_once(
        source, "this.splashScreen = new SplashScreen();",
        'this.startupTrace("Local AIR startup");\n'
        '         this.main.loaderInfo.uncaughtErrorEvents.addEventListener("uncaughtError",this.startupUncaught);\n'
        "         this.splashScreen = new SplashScreen();",
    )
    source = replace_once(
        source, "++this.tasksCompleted;",
        '++this.tasksCompleted;\n         this.startupTrace("Completed task " + this.tasksCompleted);',
    )
    source = replace_once(
        source,
        "this.clearTaskListener(_loc2_);\n         this.nextTask();\n      }"
        "\n      \n      private function clearTaskListener",
        'this.clearTaskListener(_loc2_);\n         this.startupTrace("Task error: " + param1.message);'
        '\n         this.splashScreen.status("Local startup failed.");'
        "\n      }\n      \n      private function clearTaskListener",
    )
    return replace_once(
        source, "      private function clearTaskListener", TRACE_METHODS + "      private function clearTaskListener"
    )


def prepare_storage_loader(source):
    source = replace_once(source, 'https://ninjasage.test/game_data/', 'game_data/')
    return replace_once(
        source,
        '         var _loc1_:* = Zlib.compress(JSON.stringify(this.s));\n'
        '         AppManager.getInstance().main.amf_manager.service("Analytics.libraries",[_loc1_],null);\n'
        '         _loc1_.clear();\n',
        "",
    )


def prepare_asset_resolver(source):
    start = source.index("      public static function url(param1:String) : String")
    end = source.index("      public static function formatBytesSize", start)
    original = source[start:end]
    if "StoreAsset.download" not in original:
        raise ValueError("The pinned asset resolver no longer matches")
    return source[:start] + """      public static function url(param1:String) : String
      {
         if(param1 == null || param1.indexOf(":") >= 0 || param1.indexOf("..") >= 0 ||
            param1.charAt(0) == "/" || param1.indexOf(String.fromCharCode(92)) >= 0)
         {
            throw new ArgumentError("Expected a relative application asset path.");
         }
         return File.applicationDirectory.resolvePath(param1).url;
      }

""" + source[end:]


def run_ffdec(jar, directory, *args):
    result = subprocess.run(
        ["java", "-Djava.awt.headless=true", "-Xmx2g", "-jar", str(jar), *map(str, args)],
        cwd=directory, capture_output=True, text=True,
    )
    if result.returncode or "Error:" in result.stderr or "Compilation error" in result.stdout:
        raise RuntimeError(result.stdout + result.stderr)


def build(jar, output):
    stock = CLIENT / "NinjaSage.swf"
    if hashlib.sha256(stock.read_bytes()).hexdigest() != MAIN_SHA256:
        raise ValueError("The source client does not match the inspected NinjaSage.swf.")
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)

    classes = {
        "Managers.AppManager": (Path("Managers/AppManager.as"), prepare_app_manager),
        "Storage.StorageLoader": (Path("Storage/StorageLoader.as"), prepare_storage_loader),
        "id.ninjasage.Util": (Path("id/ninjasage/Util.as"), prepare_asset_resolver),
    }
    with TemporaryDirectory(dir=output.parent) as temporary:
        work = Path(temporary)
        run_ffdec(jar, work, "-selectclass", ",".join(classes), "-export", "script", "stock", stock)
        replacement_args = []
        for name, (path, prepare) in classes.items():
            original = (work / "stock" / "scripts" / path).read_text(encoding="utf-8")
            replacement = work / path.name
            replacement.write_text(prepare(original), encoding="utf-8")
            replacement_args.extend((name, replacement))
        patched = work / "NinjaSage.swf"
        run_ffdec(jar, work, "-replace", stock, patched, *replacement_args)
        run_ffdec(jar, work, "-selectclass", ",".join(classes), "-export", "script", "checked", patched)
        checked = work / "checked" / "scripts"
        app = (checked / "Managers" / "AppManager.as").read_text(encoding="utf-8")
        storage = (checked / "Storage" / "StorageLoader.as").read_text(encoding="utf-8")
        util = (checked / "id" / "ninjasage" / "Util.as").read_text(encoding="utf-8")
        for source, required, excluded in (
            (app, "offline-village-ready.txt", (
                '"Managers.LoginManager"', "new VersionCheckTask", "new ColorCheckTask", "new ImageDownloadTask",
            )),
            (storage, '"game_data/"', ("Analytics.libraries", "https://ninjasage.test/")),
            (util, "Expected a relative application asset path.", ("StoreAsset.download(",)),
        ):
            if required not in source or any(token in source for token in excluded):
                raise ValueError(f"FFDec did not preserve the intended change for {required!r}")

        stage = work / "client"
        shutil.copytree(CLIENT, stage, ignore=shutil.ignore_patterns("Backup"))
        shutil.copyfile(patched, stage / "NinjaSage.swf")
        catalogs = stage / "game_data"
        catalogs.mkdir()
        for name in CATALOGS:
            shutil.copyfile(GAME_DATA / f"{name}.bin", catalogs / f"{name}.bin")
        stage.rename(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ffdec", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    build(options.ffdec.resolve(), options.output.resolve())
    print(f"Staged graphical AIR startup preview at {options.output}")


if __name__ == "__main__":
    main()
