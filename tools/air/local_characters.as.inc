      private static function saveFile() : File
      {
         return File.applicationStorageDirectory.resolvePath("offline-characters-v1.json");
      }

      public static function localCharacters() : Array
      {
         var file:File = saveFile();
         if(!file.exists)
         {
            return [];
         }
         var stream:FileStream = new FileStream();
         var saved:Object;
         stream.open(file,FileMode.READ);
         try
         {
            saved = JSON.parse(stream.readUTFBytes(stream.bytesAvailable));
         }
         finally
         {
            stream.close();
         }
         if(saved == null || saved.version !== 1 || !(saved.characters is Array) || saved.characters.length > 6)
         {
            throw new Error("Unsupported local character save.");
         }
         for(var index:int = 0; index < saved.characters.length; index++)
         {
            var character:Object = saved.characters[index];
            if(character == null || character.char_id !== index + 1 ||
               !validCharacter(character.character_name,character.character_gender,
                  character.character_element_1,character.hairNumber,character.hairColor))
            {
               throw new Error("Invalid local character record.");
            }
         }
         return saved.characters;
      }

      private static function validCharacter(name:String, gender:int, element:int, hair:int, color:String) : Boolean
      {
         return name != null && name.length >= 2 && name.length <= 20 &&
            !/[<>&\x00-\x1f]/.test(name) && (gender == 0 || gender == 1) &&
            element >= 1 && element <= 5 && hair >= 1 && hair <= 18 &&
            color != null && /^[0-9]{1,8}\|[0-9]{1,8}$/.test(color);
      }

      public static function addLocalCharacter(name:String, gender:int, element:int, hair:int, color:String) : void
      {
         name = name.replace(/^\s+|\s+$/g,"");
         if(!validCharacter(name,gender,element,hair,color))
         {
            throw new ArgumentError("Enter a name with 2 to 20 characters and valid appearance choices.");
         }
         var characters:Array = localCharacters();
         if(characters.length >= 6)
         {
            throw new Error("All character slots are filled.");
         }
         for each(var existing:Object in characters)
         {
            if(existing.character_name.toLowerCase() == name.toLowerCase())
            {
               throw new Error("That character name is already in use.");
            }
         }
         characters.push({
            char_id: characters.length + 1,
            character_name: name,
            character_gender: gender,
            character_element_1: element,
            character_element_2: 0,
            character_element_3: 0,
            character_talent_1: "",
            character_talent_2: "",
            character_talent_3: "",
            character_level: 1,
            character_xp: 0,
            character_rank: 1,
            character_gold: 1000,
            character_tp: 0,
            character_prestige: 0,
            attributePoints: 1,
            hairNumber: hair,
            hairColor: color
         });

         writeLocalCharacters(characters);
      }

      private static function writeLocalCharacters(characters:Array) : void
      {
         var payload:String = JSON.stringify({version: 1, characters: characters});
         var target:File = saveFile();
         var pending:File = File.applicationStorageDirectory.resolvePath("offline-characters-v1.pending");
         var stream:FileStream = new FileStream();
         try
         {
            stream.open(pending,FileMode.WRITE);
            try
            {
               stream.writeUTFBytes(payload);
            }
            finally
            {
               stream.close();
            }
            pending.moveTo(target,true);
         }
         finally
         {
            if(pending.exists)
            {
               pending.deleteFile();
            }
         }
      }

      public static function recordLocalBattle(xp:int, gold:int) : Boolean
      {
         var characters:Array = localCharacters();
         var saved:Object = characters[Character.selected_char];
         if(saved == null || saved.char_id != Character.char_id)
         {
            throw new Error("The active character could not be saved.");
         }
         var startLevel:int = int(saved.character_level);
         var previousLevel:int = startLevel;
         var remainingXp:int = int(saved.character_xp) + xp;
         var stats:StatManager = new StatManager();
         var needed:int = stats.calculate_xp(startLevel);
         while(startLevel < 20 && needed > 0 && remainingXp >= needed)
         {
            remainingXp -= needed;
            startLevel++;
            needed = stats.calculate_xp(startLevel);
         }
         saved.character_level = startLevel;
         saved.character_xp = startLevel < 20 ? remainingXp : 0;
         saved.character_gold = int(saved.character_gold) + gold;
         saved.attributePoints = int(saved.hasOwnProperty("attributePoints") ? saved.attributePoints : 1) + startLevel - previousLevel;
         writeLocalCharacters(characters);
         Character.character_xp = saved.character_xp;
         Character.character_lvl = saved.character_level;
         Character.atrrib_free = saved.attributePoints;
         return startLevel > previousLevel;
      }

      private function enterLocalVillage(character:Object) : void
      {
         var gender:String = "_" + character.character_gender;
         var haircut:String = (character.hairNumber < 10 ? "0" : "") + character.hairNumber;
         var skills:Array = ["skill_13","skill_10","skill_01","skill_12","skill_09"];
         Character.character_weapon = "wpn_01";
         Character.character_back_item = "back_01";
         Character.character_accessory = "accessory_01";
         Character.character_set = "set_01" + gender;
         Character.character_hair = "hair_" + haircut + gender;
         Character.character_face = "face_01" + gender;
         Character.character_color_hair = character.hairColor;
         Character.character_color_skin = "null|null";
         Character.character_skill_set = skills[character.character_element_1 - 1];
         Character.character_equipped_skills = Character.character_skill_set;
         Character.character_skills = Character.character_skill_set;
         Character.character_equipped_senjutsu_skills = "";
         Character.character_talent_skills = "";
         Character.character_senjutsu_skills = "";
         Character.character_materials = "";
         Character.character_essentials = "";
         Character.character_consumables = "";
         Character.character_weapons = "wpn_01:1";
         Character.character_back_items = "back_01:1";
         Character.character_accessories = "accessory_01:1";
         Character.character_sets = Character.character_set + ":1";
         Character.character_hairs = Character.character_hair;
         Character.equipped_animations = {
            dodge: "ani_1", standby: "ani_5", win: "ani_7", dead: "ani_3",
            charge: "ani_9", hit: "ani_10", run: "ani_11"
         };
         Character.atrrib_wind = 0;
         Character.atrrib_fire = 0;
         Character.atrrib_lightning = 0;
         Character.atrrib_water = 0;
         Character.atrrib_earth = 0;
         Character.atrrib_free = character.hasOwnProperty("attributePoints") ? character.attributePoints : 1;
         Character.character_pet = "";
         Character.character_recruit_ids = [];
         Character.welcome_status = 1;
         Character.hide_event = [];
         Character.clan_season_number = "";
         Character.crew_season_number = "";
         Character.sw_season_number = "";

         this.main.loadPanel("Panels.Village");
         var hud:* = this.main.loadPanel("Panels.HUD",true);
         hud.mouseChildren = false;
         hud.mouseEnabled = false;
         hud.tabChildren = false;
         this.main.startBgm();
         this.destroy();
      }
