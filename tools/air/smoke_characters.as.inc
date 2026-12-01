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
         if(hud.frame.txt_name.text.indexOf("AIR Smoke") < 0 || hud.frame.txt_hp.text == "NaN / NaN")
         {
            throw new Error("HUD did not display the saved character and stats.");
         }
         if(hud.txt_gold.text == "1020" && hud.frame.txt_lvl.text == "2")
         {
            this.startupTrace("Reloaded battle gold and level in the HUD");
            return;
         }
         if(hud.txt_gold.text != "1000" || hud.frame.txt_lvl.text != "1")
         {
            throw new Error("HUD did not display the expected starter state.");
         }
         this.startupTrace("Saved character loaded into village and HUD");
         village.btn_MissionRoom.dispatchEvent(click);
         setTimeout(this.smokeMissionRoom,250,0);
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


      private function smokeMissionRoom(attempt:int) : void
      {
         var panel:* = this.main.extClassLoaded;
         if(panel == null || panel.panelMC.stage == null)
         {
            if(attempt == 40)
            {
               throw new Error("The bundled Mission Room did not attach.");
            }
            setTimeout(this.smokeMissionRoom,250,attempt + 1);
            return;
         }
         panel.panelMC.missionPanel.menu1.btnGrade_c.dispatchEvent(new MouseEvent(MouseEvent.CLICK));
         this.startupTrace("Opened Grade C in the existing Mission Room");
         setTimeout(this.smokeAcceptMission,250,0);
      }

      private function smokeAcceptMission(attempt:int) : void
      {
         var menu:* = this.main.extClassLoaded.panelMC.missionPanel;
         if(!menu.missionListMc || !menu.missionListMc.btnMission_0.missionData)
         {
            if(attempt == 40)
            {
               throw new Error("The starter mission did not appear.");
            }
            setTimeout(this.smokeAcceptMission,250,attempt + 1);
            return;
         }
         menu.missionListMc.btnMission_0.dispatchEvent(new MouseEvent(MouseEvent.CLICK));
         menu.detailMc.btnAccept.dispatchEvent(new MouseEvent(MouseEvent.CLICK));
         if(this.main.combat == null || this.main.combat.stage == null)
         {
            throw new Error("The stock combat screen did not attach.");
         }
         this.startupTrace("Attached the stock mission battle");
         setTimeout(this.smokeFight,250,0,false);
      }

      private function smokeFight(attempt:int, attacked:Boolean) : void
      {
         var battle:* = this.main.combat;
         if(battle != null && battle.getTotalDamageDoneToEnemies() > 0 && !attacked)
         {
            this.startupTrace("Applied damage through the stock battle controls");
            attacked = true;
         }
         for(var index:int = 0; index < this.main.loader.numChildren; index++)
         {
            var result:* = this.main.loader.getChildAt(index);
            if(result is MissionReward)
            {
               if(!attacked || result.txt_gold.text != "20" || result.txt_xp.text != "20")
               {
                  throw new Error("Starter battle result '" + result.battleStatus.text +
                     "', gold=" + result.txt_gold.text + ", XP=" + result.txt_xp.text +
                     ", damage=" + battle.getTotalDamageDoneToEnemies() + ", save error=" + battle.localRewardError);
               }
               this.startupTrace("Starter battle victory and reward shown");
               setTimeout(this.smokeClaimReward,250,0,result);
               return;
            }
         }
         if(attempt == 300)
         {
            throw new Error("The starter battle did not resolve.");
         }
         if(battle != null && battle.actionBar.visible && battle.attacker_model != null &&
            battle.attacker_model.isCharacter() && battle.attacker_model.getPlayerTeam() == "player" &&
            battle.actionBar.btnAttack.enabled)
         {
            var skill:* = battle.actionBar.skill_0;
            if(skill.enabled && battle.attacker_model.health_manager.getCurrentCP() >= 30)
            {
               skill.dispatchEvent(new MouseEvent(MouseEvent.CLICK));
            }
            if(battle.actionBar.visible)
            {
               battle.actionBar.btnAttack.dispatchEvent(new MouseEvent(MouseEvent.CLICK));
            }
         }
         setTimeout(this.smokeFight,250,attempt + 1,attacked);
      }


      private function smokeClaimReward(attempt:int, reward:*) : void
      {
         for(var index:int = 0; index < this.main.loader.numChildren; index++)
         {
            var popup:* = this.main.loader.getChildAt(index);
            if(popup is LevelUp)
            {
               if(popup.currentFrame >= 135)
               {
                  popup.btn_confirm.dispatchEvent(new MouseEvent(MouseEvent.CLICK));
                  break;
               }
               if(attempt == 40)
               {
                  throw new Error("The level-up popup did not finish.");
               }
               setTimeout(this.smokeClaimReward,250,attempt + 1,reward);
               return;
            }
         }
         reward.btn_claim.dispatchEvent(new MouseEvent(MouseEvent.CLICK));
         var village:* = this.main.loader.getChildByName("Panels.Village");
         var hud:* = this.main.loader.getChildByName("Panels.HUD");
         if(this.main.combat != null || village == null || hud == null || hud.txt_gold.text != "1020")
         {
            throw new Error("The reward screen did not return to the village.");
         }
         if(hud.mouseChildren || hud.mouseEnabled)
         {
            throw new Error("Unsupported HUD actions are active after returning to the village.");
         }
         this.startupTrace("Claimed reward and returned to the village");
      }
