# Transitional: still a module, so that existing flakes keep building
{ ... }:

{
  imports = [ ../features/base.nix ];
}
