# Companions and Villa

Open **Companions** after orientation. Adopt a Tinkermoth or Moss Finch for 5 gold each. Only one can be active.

- **Villa** trains inactive companions immediately for gold. Rank caps are 2 for Trainee, 3 for Wayfarer, 4 for Vanguard, and 5 for Warden and Luminary. Level thresholds are 0, 4, 10, 18, and 30 XP. XP earned at the cap is banked.
- **Move training** unlocks individual moves for gold after the companion reaches the listed level. Tinkermoth learns damage and CP support. Moss Finch learns HP and CP support.
- **Battle** gives the active companion one support action after a player action while the encounter is still running. The AI uses a learned move when its effect applies, then falls back to a basic hit. Special moves wait two support turns before reuse. The companion and its cooldowns carry between mission waves.
- **XP** is 20% of awarded encounter XP, rounded down. The companion that entered the encounter receives it in the same transaction as the player reward.

Existing v1 saves migrate automatically with a `<save>.v1.bak` backup. Linux verification covered migration, adoption, training, cooldowns, the battle animation, wave transitions, XP payout, rollback, and relaunch with Internet sockets blocked. Windows remains unverified.
