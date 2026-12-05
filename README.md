# Dance Wheel

[![Latest release](https://img.shields.io/github/v/release/byrodi/dance-wheel-drg)](https://github.com/byrodi/dance-wheel-drg/releases/latest)
[![License](https://img.shields.io/github/license/byrodi/dance-wheel-drg?cacheSeconds=3600)](LICENSE)

Deep Rock Galactic mod: every dwarf dance on a wheel, one key away.

![On the Space Rig: the wheel opens, a dance is picked and the dwarf dances in third person, then the editor](.github/images/demo.gif)

Hold **Left Alt**, point at a dance and let go: your dwarf dances, in the cave or on the Space Rig. The wheel has
4 pages of 8 dances. You choose which dance sits in which slot.

## How to use

- **Hold Left Alt for 0.20 s.** The wheel opens: 8 numbered petals round the page number (1 / 4). A pointer follows the
  mouse; the petal under it grows and lights up. The camera stands still while the wheel is open.
- **Let go of Left Alt** or **left-click** over a petal: your dwarf dances. Let go over the centre to do nothing.
- **1-8** start that slot at once.
- **Q / E** or the **mouse wheel** turn the pages.
- **Tap the wheel key** or pick the same dance again to stop. Pick another dance to switch.
  The mod clears the dance when you are downed or leave the mission.
- While you dance, the camera goes to third person. In a cave the mod puts your weapon away.
  If you equip another item during the dance, you keep it when you stop.

![The first page: Twerk, Robot, SpongeBob Shuffle, The Wave, Batman, Wiggle Wiggle, Ballet and Disco Dad](.github/images/wheel.jpg)

Victory moves play once for the length of their animation and use the same stop controls.
Each dwarf can play the victory moves unlocked for that class. A locked slot keeps its assignment.

## Choose your dances

**Right-click** a petal, or click **MENU** under the wheel, to open the editor.

- Pick a page and a slot, then click a dance to put it there. The change is saved at once.
- Each dance shows where it sits: **P1.2** means page 1, slot 2. **+1** means it sits in one more slot.
- **ALL**, **DANCES** and **VICTORY MOVES** filter the catalog. Search narrows the active category by name.
- **LOCKED** marks victory moves your current class has yet to unlock.
- **RESET PAGE** puts the page's default dances back.

The first 24 slots hold the game's dances. The list is read from the game when a level starts, so dances a game
update adds show up in the editor by themselves and fill the free slots on page 4.

![The editor: page 1, slot 1 (Twerk) picked; every dance with the page and slot it sits in](.github/images/editor.jpg)

## Settings

With [Mod Hub](https://mod.io/g/drg/m/mod-hub), the Dance Wheel page has **OPEN WHEEL**: click the key box, then
press the new key. **RESET TO LEFT ALT** puts the default back. Without Mod Hub the key is Left Alt.

## Multiplayer

An unmodded host can see ordinary wheel dances performed by a joining player with Dance Wheel.
Victory moves and their props play only on the selecting player's machine, even if both players have the mod.

## Performance

The victory catalog stores clip paths and labels. Opening the editor checks ownership and reuses its cards
across searches and category changes. Selecting an unlocked victory move loads its clip and any associated
prop assets. A one-shot timer ends the move. No per-frame movement check runs during a dance.

## Installation

Subscribe on mod.io (the link follows with the first release), or by hand:

1. Download `dance-wheel-0.1.0.zip` from the [latest release](https://github.com/byrodi/dance-wheel-drg/releases/latest)
   and unzip `dance-wheel.pak`.
2. Add it to [mint](https://github.com/trumank/mint) as a local mod and install the profile.
3. Start the game. With [Mod Hub](https://mod.io/g/drg/m/mod-hub) installed, the key setting is on the
   "Dance Wheel" page.

## Compatibility

- [Mod Hub](https://mod.io/g/drg/m/mod-hub) for the settings page (optional).
- [Shout Wheel](https://github.com/byrodi/shout-wheel-drg) uses the same wheel on the Shout key. Only one wheel
  opens at a time.

## Build from source

The mod is built with the drg-toolkit workspace (an Unreal Engine 4.27 project with the BPForge plugin):

```
drg build dance-wheel --save   # textures (Tools/dance_wheel_art.py) and Blueprints into Content/_DanceWheel
drg test dance-wheel           # headless test of the slot layout (Tools/dance_wheel_test.py)
drg pack dance-wheel           # cook and pack dance-wheel.pak
drg install dance-wheel        # local test with mint
```

`Tools/dance_catalog.py` holds the default order of the 24 game dances.

## License

[MIT](LICENSE)
