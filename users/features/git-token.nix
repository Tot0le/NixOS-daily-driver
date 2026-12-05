# copyGitToken: copies a stored Git token to the clipboard
{ pkgs, ... }:

{
  home.packages = [
    (pkgs.writeShellScriptBin "copyGitToken" (builtins.readFile ../../scripts/copy_git_token.sh))
  ];
}
