      private function smokeCharacters() : void
      {
         var select:* = this.main.loader.getChildByName("Panels.CharacterSelect");
         var click:MouseEvent = new MouseEvent(MouseEvent.CLICK);
         if(!File.applicationStorageDirectory.resolvePath("offline-characters-v1.json").exists)
         {
            if(!select.slot_0.btn_create.visible || select.btn_play.visible)
            {
               throw new Error("Expected a fresh character slot.");
            }
            select.slot_0.btn_create.dispatchEvent(click);
            var create:* = this.main.loader.getChildByName("Panels.CharacterCreate");
            if(create == null || create.stage == null || create.width <= 0 || create.height <= 0)
            {
               throw new Error("Character Creator did not attach.");
            }
            this.startupTrace("Character creation attached");
            setTimeout(this.smokeCreate,1500);
            return;
         }
         if(select.slot_0.btn_create.visible || select.slot_0.txt_name.text != "AIR Smoke")
         {
            throw new Error("Saved character did not return in slot 0.");
         }
         select.slot_0.dispatchEvent(click);
         if(!select.btn_play.visible)
         {
            throw new Error("Selected character is not playable.");
         }
         this.startupTrace("Play clicked for saved character");
         select.btn_play.dispatchEvent(click);
         var village:* = this.main.loader.getChildByName("Panels.Village");
         var hud:* = this.main.loader.getChildByName("Panels.HUD");
         if(village == null || village.stage == null || village.width <= 0 || village.height <= 0)
         {
            throw new Error("Village did not attach.");
         }
         if(hud == null || hud.stage == null || hud.width <= 0 || hud.height <= 0)
         {
            throw new Error("Character HUD did not attach.");
         }
         if(hud.frame.txt_name.text.indexOf("AIR Smoke") < 0 || hud.frame.txt_hp.text == "NaN / NaN" ||
            hud.txt_gold.text != "1000")
         {
            throw new Error("HUD did not display the saved character and starter stats.");
         }
         this.startupTrace("Saved character loaded into village and HUD");
      }

      private function smokeCreate() : void
      {
         var create:* = this.main.loader.getChildByName("Panels.CharacterCreate");
         if(create.char_mc["weapon"].numChildren == 0)
         {
            throw new Error("Character Creator did not load its local starter weapon.");
         }
         create.char_name.text = "AIR Smoke";
         create.btn_create.dispatchEvent(new MouseEvent(MouseEvent.CLICK));
         var select:* = this.main.loader.getChildByName("Panels.CharacterSelect");
         if(select == null || select.slot_0.txt_name.text != "AIR Smoke")
         {
            throw new Error("Created character did not return in slot 0.");
         }
         this.startupTrace("Created character stored and shown in slot 0");
      }
