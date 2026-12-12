# brand

Parker Wahle's brand assets: the mark, the wordmark, the masthead, and the
mark on its background, each in a dark and a light variant.

`data/` holds them, exported from Figma by the
[Export from Figma](.github/workflows/export.yml) workflow and named after the
file's components and variants, for example
`data/Logo Vector/Mode=Dark/Logo Vector.svg`. `src/export.py` describes the
layout. Don't edit `data/` by hand: change the Figma file, then run the
workflow.

## Using them

Check this repository out as a git submodule at `regulad/brand`:

```sh
git submodule add https://github.com/regulad/brand.git regulad/brand
```

Dependabot's `gitsubmodule` updates then keep it current.

## LLM usage

<!--AI_USAGE_DISCLOSED-->
Anthropic's Claude Code using the model Claude Opus 5.5 was used to accelerate
the iteration of this project.

## Copyright

Copyright © 2026 Parker Wahle. All rights reserved.

These assets are not covered by the licence of any project that includes them.
