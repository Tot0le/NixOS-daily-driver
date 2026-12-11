# /etc/nixos/modules/avahi.nix
{ ... }:

{
  # GNOME already enables Avahi with mkDefault; declaring it here keeps .local
  # resolution working if GNOME is ever removed
  services.avahi.enable = true;
  # Lets every program resolve .local names (a server announced on the local
  # network) through NSS; IPv4 only, since most mDNS responders only announce
  # IPv4 and mdns6 would add timeouts
  services.avahi.nssmdns4 = true;
}
