# Cursor / Windsurf / Cline / Continue — turkish-property-search

The skill is written for Claude Code, but the same content works in
every agent that reads rule files. The rule is
`turkish-property-search.mdc` (this folder).

## Cursor

1. Copy the rule into your project (or your global rules):

   ```bash
   cp cursor/turkish-property-search.mdc .cursor/rules/
   ```

   Or copy the whole skill folder and point the rule at it — the rule
   references the scripts by relative path
   (`skills/turkish-property-search/scripts/turkish_property.py`).
   For a single-project install, copy the skill folder into your
   project and adjust the paths in the `.mdc` to match.
2. Cursor loads `.mdc` files automatically. The rule is not
   `alwaysApply` — it triggers on Turkish property listings, so mention
   a listing, a portal (Sahibinden / Emlakjet / Hepsiemlak) or a price
   comparison and it applies.

## Windsurf

Copy `turkish-property-search.mdc` to `.windsurf/rules/` (same format —
Windsurf reads `.mdc` rule files). Same path note as Cursor.

## Cline

Copy the content of `turkish-property-search.mdc` (everything below
the frontmatter) into `.clinerules/` as `turkish-property-search.md`,
or add it to your project's `CLAUDE.md` / custom instructions. Cline
does not use the `globs` frontmatter — the text itself carries the
trigger ("Turkish property listings").

## Continue

Add the file as a context item: copy
`turkish-property-search.mdc` to `.continue/rules/` as
`turkish-property-search.md` (drop the frontmatter), or paste the
SKILL.md into a `.continue/rules/` file. Continue reads Markdown rule
files the same way.

## What the rule needs

- Python 3.8+ (standard library only — no packages to install).
- The engine script at
  `skills/turkish-property-search/scripts/turkish_property.py`
  (copy the whole `skills/turkish-property-search/` folder, not just
  the `.mdc`).
- Listings as JSON (one object or a list) — see
  `skills/turkish-property-search/references/examples.md` for the shape.
