# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/2.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## 0.2.1 - 2026-12-05

### Fixed

- Align victory props with the dwarf and play their animations through the end-screen prop slot.

## 0.2.0 - 2026-12-05

### Added

- The editor lists all 43 victory moves with All, Dances and Victory Moves filters.
- Victory moves check ownership for the current dwarf before playback and load their clips and props on demand.

## 0.1.2 - 2026-12-05

### Fixed

- Play Victory Twerk through the final slot in the third-person animation graph.

## 0.1.1 - 2026-12-05

### Added

- Victory Twerk plays locally for one cycle.

### Changed

- The wheel opens after 0.20 seconds and uses the menu cursor.
- Movement, damage and equipping an item no longer make Dance Wheel stop the dance.

## [0.1.0] - 2026-12-05

### Added

- Dance wheel: hold Left Alt, point at a dance, let go or left-click. 8 numbered petals on 4 pages, a pointer
  that follows the mouse, petals that grow and light up under it.
- 1-8 start a slot at once. Q / E or the mouse wheel turn the pages.
- Tap the key or pick the same dance again to stop. Moving, taking damage, being downed and drawing a weapon also
  stop it.
- Third-person camera while you dance; your weapon comes back when you stop.
- Editor: right-click a petal or click MENU, pick a slot, click a dance. Search, page and slot badges and
  RESET PAGE.
- Dances a game update adds appear in the editor and fill the free slots.
- Other players see the dance without the mod.
- Mod Hub page: rebind the wheel key.

[unreleased]: https://github.com/byrodi/dance-wheel-drg/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/byrodi/dance-wheel-drg/releases/tag/v0.1.0
