{ ... }:
{
  # Standalone defaults for the NixOS configuration. Calamares replaces this
  # module with UUID-based hardware data before installing a machine.
  fileSystems."/" = { device = "/dev/disk/by-label/EIRWEN"; fsType = "ext4"; };
  fileSystems."/boot/efi" = { device = "/dev/disk/by-label/EIRWENESP"; fsType = "vfat"; };
  boot.loader.grub.device = "nodev";
  boot.loader.grub.efiSupport = true;
  boot.loader.grub.efiInstallAsRemovable = true;
  boot.loader.efi.canTouchEfiVariables = false;
  boot.loader.efi.efiSysMountPoint = "/boot/efi";
  boot.initrd.availableKernelModules = [ "ahci" "nvme" "xhci_pci" "usbhid" "sd_mod" "virtio_pci" "virtio_blk" ];
}
