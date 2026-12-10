# Git, with micro as the editor of Git and of the shell session
{ ... }:

{
  programs.git = {
    enable = true;
    # Identity lives outside the repo, per user: git refuses to commit without it
    includes = [ { path = "~/.config/git/identity"; } ];
    settings = {
      core.editor = "micro";
      user.useConfigOnly = true;
    };
  };

  # The empty askpass values are kept from the former all-Feature layout; why
  # they are there is an open question in docs/dev/status.md
  home.sessionVariables = {
    EDITOR = "micro";
    VISUAL = "micro";
    GIT_ASKPASS = "";
    SSH_ASKPASS = "";
  };
}
