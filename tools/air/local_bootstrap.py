"""Adapt the existing AIR character screens to read and write a device save."""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def replace_block(source, start, end, replacement):
    first = source.index(start)
    last = source.index(end, first + len(start))
    return source[:first] + replacement + source[last:]


def prepare_character_select(source):
    source = source.replace("   import Managers.OutfitManager;", "   import Managers.OutfitManager;\n   import Managers.StatManager;", 1)
    source = source.replace(
        "   import flash.events.MouseEvent;",
        """   import flash.events.MouseEvent;
   import flash.filesystem.File;
   import flash.filesystem.FileMode;
   import flash.filesystem.FileStream;""",
        1,
    )
    source = replace_block(
        source,
        "         this.eventHandler.addListener(this.btn_logout,",
        "      internal function charResponse",
        """         this.btn_logout.visible = false;
         OutfitManager.removeChildsFromMovieClips(this.main.loader);
         this.setButtons(false);
         try
         {
            this.showLocalCharacters(localCharacters());
         }
         catch(error:Error)
         {
            this.main.giveMessage(error.message);
         }
      }

""",
    )
    start = source.index("      internal function charResponse")
    end = source.index("      internal function setButtons", start)
    original = source[start:end]
    render_start = original.index("            this.clearSlots();")
    render_end = original.index("         else if(param1.status == 2)")
    slots = original[render_start:render_end].rsplit("         }", 1)[0]
    slots = "\n".join(line[3:] for line in slots.split("\n"))
    slots = slots.replace("_loc3_", "index").replace("_loc2_", "characters.length")
    slots = slots.replace("param1.account_data", "characters")
    source = source[:start] + """      internal function showLocalCharacters(characters:Array) : void
      {
         var index:int;
         Character.account_type = 0;
         Character.account_tokens = 0;
         this.txt_version.text = Character.build_num;
         this.txt_account.text = "Offline";
""" + slots + "      }\n\n" + source[end:]
    source = replace_block(
        source,
        "      internal function setButtons",
        "      internal function over",
        """      internal function setButtons(selected:Boolean) : void
      {
         this.btn_play.visible = selected;
         this.btn_upgrade.visible = false;
         this.btn_delete.visible = false;
         if(selected)
         {
            this.eventHandler.addListener(this.btn_play,MouseEvent.CLICK,this.playGame);
         }
      }

      internal function playGame(event:MouseEvent) : void
      {
         var character:Object;
         try
         {
            character = localCharacters()[int(Character.selected_char)];
         }
         catch(error:Error)
         {
            this.main.giveMessage(error.message);
            return;
         }
         if(character != null && character.char_id == Character.char_id)
         {
            this.enterLocalVillage(character);
         }
      }

""" + (HERE / "local_characters.as.inc").read_text(encoding="utf-8"),
    )
    source = replace_block(
        source,
        "      internal function deleteChar",
        "      internal function selectChar",
        "",
    )
    return replace_block(
        source,
        "      internal function createChar",
        "      public function destroy",
        """      internal function createChar(event:MouseEvent) : void
      {
         this.main.loadPanel("Panels.CharacterCreate");
         this.destroy();
      }

""",
    )


def prepare_character_create(source):
    source = replace_block(
        source,
        "      internal function createChar",
        "      internal function killEverything",
        """      internal function createChar(event:MouseEvent) : void
      {
         try
         {
            CharacterSelect.addLocalCharacter(this.char_name.text,this.current_gender,
               int(this.element),int(this.hair_num),this.selected_hair_style_color);
         }
         catch(error:Error)
         {
            this.main.giveMessage(error.message);
            return;
         }
         this.changeCharacter(event);
      }

""",
    )
    return replace_block(
        source,
        "      internal function regResponse",
        "      internal function colorChangeHandler1",
        "",
    )


def prepare_offline_amf(source):
    return """package amf
{
   import Managers.AppManager;

   public class amfConnect
   {
      public function service(param1:String, param2:Array, param3:Function, param4:Boolean = false, param5:Function = null) : void
      {
         var main:* = AppManager.getInstance().main;
         main.loading(false);
         main.giveMessage("This feature requires an online service.");
      }
   }
}
"""
