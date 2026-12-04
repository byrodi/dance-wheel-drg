# Dance Wheel

A four-page wheel for the vanilla dwarf dances in Deep Rock Galactic.

Hold **Left Alt** and release over a dance. Select the same dance again to stop. Use **Q / E** or the mouse wheel to change pages. Left-click **MENU** or right-click a petal to assign dances. Mod Hub lets you rebind the activation key and restore Left Alt.

The wheel reads the game's dance settings at level startup. The first 24 default slots contain the original dances. Newly discovered moves fill the spare slots and appear in the assignment menu, including when all 32 slots are full. Assignments are saved by animation path so the game can reorder its dance list.

The client uses the vanilla player character's reliable server event to start and stop dancing. No custom network actor is spawned. Mod Hub is optional.

## Build

In the drg-toolkit workspace with the BPForge editor support for the shipping `Server_SetIsDancing` signature:

```
drg all dance-wheel
drg install dance-wheel
```
