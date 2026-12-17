# Changelog

All notable changes to this example addon are documented here.

<!-- Replace OWNER/REPOSITORY, dates, version policy and examples before publishing. -->

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
This example uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Preview a route before importing it.

## [1.1.0] - 2026-12-10

### Added

- Save map filters per character.

### Changed

- Map pins now appear in alphabetical order.

### Deprecated

- The command `/pins` will be retired in version 2.0. Use `/mapnotes` instead.

### Removed

- The duplicate reset button on the map has been removed. Reset is still available in settings.

### Fixed

- A saved filter now survives a UI reload.

### Security

- Imported notes are displayed as plain text to prevent misleading links.

## [1.0.0] - 2026-11-02

### Added

- Add personal notes to the world map.

[unreleased]: https://github.com/OWNER/REPOSITORY/compare/v1.1.0...HEAD
[1.1.0]: https://github.com/OWNER/REPOSITORY/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/OWNER/REPOSITORY/releases/tag/v1.0.0
