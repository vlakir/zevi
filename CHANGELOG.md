# Changelog

Notable changes, in a simplified [Keep a Changelog](https://keepachangelog.com/)
format (Added / Changed / Fixed / Removed / Deprecated / Security). Entries
for numbered tasks include the T-ID; this file is the permanent record of
completed task IDs. Milestone versions are `## [N.M.0]` and end with a short
`### Retrospective`. Automated build releases (`v<zed>-zevi.N`) are listed on
GitHub, not here.

## [Unreleased]

### Added
- Zevi rebranding of the Linux build: name, icon, data directories,
  disabled Zed auto-update (T001).
- PyCharm-style run configurations: Run 'file' in the project panel,
  automatic saved configurations, title bar selector with ▶, a
  configuration editor, and project-aware runners (T001).
- CI that follows stable Zed releases, builds, tests and publishes
  attested releases; automatic patch porting with provider failover;
  installer and verifying updater (T001).
