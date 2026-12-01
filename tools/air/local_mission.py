"""Connect the bundled starter mission to the AIR battle and reward screens."""

from air.local_bootstrap import replace_block

STARTER_MISSION = "msn_1"


def prepare_village(source):
    return replace_block(
        source,
        '         this.eventHandler.addListener(this.btn_MissionRoom,',
        "      public function destroy",
        """         this.eventHandler.addListener(this.btn_MissionRoom,MouseEvent.CLICK,this.openMissionRoom,false,0,true);
         for each(var button:SimpleButton in [
            this.btn_Recruit,this.btn_TalentShop,this.btn_Scroll_Shop,this.btn_Scroll_Pet,
            this.btn_Scroll_Academy,this.btn_Headquarter,this.btn_Scroll_Battle,this.btn_Scroll_Hunting,
            this.btn_Encyclopedia,this.clanBtn,this.btnCrew,this.btn_Scroll_Arena,this.btn_Scroll_Senjutsu
         ])
         {
            if(button != null)
            {
               button.enabled = false;
            }
         }
      }

      internal function openMissionRoom(event:MouseEvent) : void
      {
         this.main.loadExternalSwfPanel("MissionRoom","MissionRoom");
      }

""",
    )


def prepare_mission_room(source):
    source = source.replace('MissionLibrary.getMissionIds("c")', f'["{STARTER_MISSION}"]', 1)
    for grade in ("a", "b", "s", "ss", "tp", "special", "daily"):
        source = source.replace(f'MissionLibrary.getMissionIds("{grade}")', '[]', 1)
    source = source.replace(
        """         this.getMissionData();
         this.initButton();
         this.initBasicUI();""",
        """         this.initButton();
         this.initBasicUI();
         this.response = {daily: {}};
         this.recruitArray = ["char_" + Character.char_id];
         this.initRecruitUI();""",
        1,
    )
    source = source.replace('this.main.initButton(this.panelMC.getMoreBtn,this.openRecharge,"");', 'this.panelMC.getMoreBtn.visible = false;', 1)
    source = replace_block(
        source, "      private function getMissionData", "      public function initRecruitUI", "",
    )
    return replace_block(
        source,
        "      private function startMission",
        "      private function onStartMiniGameAmf",
        f"""      private function startMission(event:MouseEvent) : void
      {{
         if(this.selectedMission.msn_id != "{STARTER_MISSION}")
         {{
            this.main.giveMessage("This mission is unavailable offline.");
            return;
         }}
         if(int(Character.character_lvl) < int(this.selectedMission.msn_level) ||
            !Character.character_skill_set)
         {{
            this.main.giveMessage("Check your level and equipped skills.");
            return;
         }}
         var client:* = this.main;
         var mission:Object = this.selectedMission;
         this.destroy();
         Character.mission_level = int(mission.msn_level);
         Character.mission_id = mission.msn_id;
         client.combat = client.loadPanel("Combat.Battle",true);
         BattleManager.init(client.combat,client,BattleVars.MISSION_MATCH,mission.msn_bg);
         BattleManager.addPlayerToTeam("player","char_" + Character.char_id);
         for each(var enemy:String in mission.msn_enemy)
         {{
            BattleManager.addPlayerToTeam("enemy",enemy);
         }}
         BattleManager.startBattle();
      }}

""",
    )


def prepare_battle(source):
    source = source.replace("   import Storage.Character;", "   import Storage.Character;\n   import Panels.CharacterSelect;\n   import Storage.MissionLibrary;", 1)
    source = source.replace(
        "      public function Battle(param1:*)",
        "      private var localResultShown:Boolean = false;\n\n      public function Battle(param1:*)",
        1,
    )
    source = source.replace(
        '         this.eventHandler.addListener(this["btn_WorldChat"],MouseEvent.CLICK,this.openWorldChat);',
        '         this.btn_WorldChat.enabled = false;',
        1,
    )
    source = source.replace(
        '         this.eventHandler.addListener(this["btn_UI_Gear"],MouseEvent.CLICK,this.onOpenGear);',
        '         this.btn_UI_Gear.enabled = false;',
        1,
    )
    return replace_block(
        source,
        "      private function endBattleAndCallAmf",
        "      public function endBattle(",
        f"""      private function endBattleAndCallAmf(won:Boolean) : void
      {{
         if(this.localResultShown)
         {{
            return;
         }}
         this.localResultShown = true;
         if(won && BattleManager.BATTLE_VARS.BATTLE_MODE == BattleVars.MISSION_MATCH &&
            Character.mission_id == "{STARTER_MISSION}")
         {{
            var mission:Object = MissionLibrary.getMissionInfo(Character.mission_id);
            var rewards:Object = mission.msn_rewards;
            var leveledUp:Boolean;
            try
            {{
               leveledUp = CharacterSelect.recordLocalBattle(int(rewards.xp),int(rewards.gold));
            }}
            catch(error:Error)
            {{
               this._main.battleRewards("0","0",[],false);
               this._main.giveMessage(error.message);
               this.resetGameModes();
               return;
            }}
            this._main.battleRewards(String(rewards.xp),String(rewards.gold),[],leveledUp);
         }}
         else
         {{
            this._main.battleRewards("0","0","Lost",false);
         }}
         this.resetGameModes();
      }}

""",
    )
