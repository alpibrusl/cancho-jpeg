# forge/ — what Forge is told of this product

[cancho-forge](https://github.com/alpibrusl/cancho-forge) runs the stages that turn a request into checked code, and
under its always-on design (cancho-forge `docs/always-on.md`) it starts this product from a brief and maintains it. This folder is what
it reads of cancho-jpeg. It is kept here because it changes with the code. The layout and its rules are in cancho-forge
`docs/product-folder.md`.

| file | what it holds |
|---|---|
| [`product.md`](product.md) | what cancho-jpeg is for, what it will not do, and the intents in the board's order. These are decisions; the design stays in `docs/` |
| [`siblings.tsv`](siblings.tsv) | the other repositories this product's work may reach, and whether an issue may be opened in each |
| [`features.tsv`](features.tsv) | the features Forge has been asked for: name, state, where. The first is `baseline-decoder` |
| `features/<name>/` | one feature: its stages, what each stage is told, the brief and the measured facts |

Rules:
- Nothing private is kept here.
- A fact says where it came from.
- A design is named by its path in `docs/` and not copied.
- A run's own files are not kept here.
- A change to this folder changes what Forge may do for cancho-jpeg. It is the board's, never merged by policy.
