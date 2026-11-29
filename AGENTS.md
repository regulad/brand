# Agent notes for `regulad/brand`

Parker's brand assets, exported from Figma. Projects check this repository out
as a git submodule at `regulad/brand` (README.md).

## The export

- `data/` is generated. `src/export.py` writes it from the Figma file whose key
  `.github/workflows/export.yml` sets, and its docstring defines the layout.
  Never edit `data/` by hand: change the file in Figma, then run the workflow.
- The workflow runs only on `workflow_dispatch`. Figma's webhooks need a
  Professional plan, and the file's team, "regulad's team", is on Starter
  (Figma MCP's `whoami`, 2026-11-28). Figma's webhook docs give limits only for
  paid plans, and Starter teams get "Upgrade to professional team to enable
  webhooks".
- It commits with GraphQL's `createCommitOnBranch` and the workflow's own
  token, as regulad/homelab's `tasks/exports.sh` does, so GitHub signs the
  commit. No action is used: `IAreKyleW00t/verified-bot-commit` (v2.3.7)
  doesn't document deleting files, and `planetscale/ghcommit-action` (v0.2.22)
  is a Docker action that pulls its image on every run (both checked
  2026-11-28).
- Run anywhere but Actions, `src/export.py` writes the changes into `data/` and
  commits nothing. It needs `FIGMA_FILE_KEY` and `FIGMA_TOKEN`.

## Figma's limits

- **Rate limits:** reading the file and rendering images are Tier 1 calls,
  which Starter allows "up to 20" a month, and the rate-limit page's prose says
  6 for Starter files. A run makes one call to read the file, and one per
  format and scale among the exports: two today, since every export is SVG at
  1×. Don't run the export to experiment.
- **The Figma MCP** has its own budget on Starter: 20 read calls a month, with
  `whoami` exempt.
- **SVG options:** the REST API sees an export setting's format, suffix and
  constraint, but not its SVG options (outline text, `id` attributes, simplify
  stroke, contents only). It renders with Figma's defaults, which every export
  setting in the file uses today. A setting changed away from them won't carry
  through.

## Secrets

`FIGMA_TOKEN` is an Actions secret from regulad/homelab: it lives in
`tofu/figma/secrets.sops.yaml` as `figma_pats.terraform-brand--figma`, and
`tofu/github`'s `repo-1475998679.tf` sets it here. It's a Figma personal
access token with only the `file_content:read` scope. Figma has capped those
at 90 days since 2025-04-28, its API can't report a token's expiry, and the
year-long plan access tokens are only for Organization and Enterprise plans.
So a run that fails with a 403 most likely needs a new token, which Parker
issues and homelab applies.

## Files in the root

`.pre-commit-config.yaml`, and `git-conventional-commits.yaml` for its
commit-message hook, stay in the root, where those tools read them. The code is
in `src/` and the exports in `data/`.

## Commits

- Conventional Commits: `<type>(<scope>): <summary>`. The scope is the area
  changed: `export` (`src/export.py`), `workflow`, `settings`, `dependabot`,
  `pre-commit`, `agents` for this file, or `readme`. The workflow's own commits
  are `chore(data): export Figma version <version>`.
- Run `pre-commit install` once. Its hooks skip `data/`, so that no hook ever
  rewrites an export.
