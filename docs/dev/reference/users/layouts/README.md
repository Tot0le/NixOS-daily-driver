# `users/layouts/`

*Back to the [reference index](../../README.md). A stub, not a per-file page.*

This folder holds the layouts, the bundles of features an account can start with: `simple.nix` and `all-Feature.nix` at the time of writing. They have no page of their own on purpose: their design is going to change (the per-user opt-out, item 3 of the [maintainer notes](../../../maintainer-notes.md), with the design decided and not yet written), so no page is written for them for now.

What the code says today, in short: an account's flake imports one layout; `all-Feature.nix` imports `simple.nix` and most of the features (`curseforge.nix` is commented out there); the layout name comes from `hosts/<host>/users.nix` ([concepts](../../../concepts.md#layouts-and-features)) and fills `@LAYOUT@` in the template ([`home-flake.nix`](../templates/home-flake.nix.md)), which `setupUserHomes` writes only when the account's flake does not exist.
