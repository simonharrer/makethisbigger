# visual-mode

## Plugin version: raise it with every release

The Claude Code plugin lives in `plugins/visual-mode/` (the repository root holds its marketplace,
`.claude-plugin/marketplace.json`). Its version is `version` in `plugins/visual-mode/.claude-plugin/plugin.json`.
Claude Code, Codex and GitHub Copilot install the plugin by that version: a change pushed without a new version
does not reach people who already have the plugin.

- **Raise the version in the same commit** whenever anything under `plugins/visual-mode/` changes (the skill
  `skills/visual/SKILL.md`, the monitor, `scripts/`, the plugin README, the icon, `plugin.json` itself).
- **Semantic versioning:**
  - patch (1.0.0 → 1.0.1): wording, fixes, clarifications in the skill or README
  - minor (1.0.1 → 1.1.0): something new the agent can do, such as a new command or batch field the skill
    describes, or a new plugin component
  - major (1.1.0 → 2.0.0): a change that breaks older setups, such as the skill needing a newer `visual-mode`
    than people may have installed, or a renamed or removed command, skill or monitor
- `visual-mode.py` is not part of the plugin; the installer updates it. When a change there alters commands or
  output that the skill relies on, update the skill too, and so the version.
- The same version is visual-mode's own: the widget shows it at the bottom left (`v1.0.1`, read from
  `plugin.json`). So raise it for a release of `visual-mode.py` too, even when the plugin did not change.
- Check with `claude plugin validate plugins/visual-mode` and `claude plugin validate .` before pushing.
  GitHub Actions (`.github/workflows/check.yml`) does it too, and fails when `plugins/visual-mode/` changed but its
  version did not go up.

## Changelog: an entry with every version

Every version increment adds an entry at the top of `CHANGELOG.md`, in the same commit:
`## <version> (<YYYY-MM-DD>)` and one to three `- ` lines.

- Short, and about what the user gains when working with the tool: what they can do now, what works better,
  which command or option to use. No internals (helpers, files, refactors, tests) unless they change what the
  user sees.
- The website shows it at https://visual-mode.com/changelog/: `site/publish.sh` builds the page from
  `CHANGELOG.md` with `site/build-changelog.py` when the site is published (a change to `CHANGELOG.md` publishes
  it), so edit only `CHANGELOG.md`.
- GitHub Actions and the tests fail when the version in `plugin.json` has no entry.

## Tests

`uv run --with pytest pytest tests` runs `tests/test_visual_mode.py`: the changelog entry for the version, and the parts of `visual-mode.py` that need no
screen, microphone or widget (transcript cleanup, sentence times, the timeline, the batch window's content,
shortcuts, OpenAI's refusals). They use a temporary data folder, never `~/.visual-mode`. Add a test with a fix
there.
