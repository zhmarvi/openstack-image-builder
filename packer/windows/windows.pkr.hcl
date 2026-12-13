# Windows Server install from ISO with VirtIO drivers and Cloudbase-Init.
# Driven by `oib build <windows-image>`, which renders the config CD and sets these variables.
packer {
  required_plugins {
    qemu = {
      source  = "github.com/hashicorp/qemu"
      version = "~> 1.1"
    }
  }
}

variable "iso_path" { type = string }
variable "iso_checksum" { type = string }
variable "cd_dir" { type = string }        # rendered Autounattend.xml, scripts, drivers
variable "output_dir" { type = string }
variable "vm_name" { type = string }
variable "disk_size" { type = string }
variable "accelerator" { type = string }   # kvm, or tcg when /dev/kvm is missing (very slow)
variable "timeout" { type = string }       # WinRM wait and shutdown wait
variable "admin_password" {
  type      = string
  sensitive = true                         # set via PKR_VAR_admin_password, never on argv
}

source "qemu" "windows" {
  iso_url          = var.iso_path
  iso_checksum     = var.iso_checksum
  output_directory = var.output_dir
  vm_name          = "${var.vm_name}.qcow2"
  format           = "qcow2"
  disk_size        = var.disk_size
  disk_interface   = "virtio"
  net_device       = "virtio-net"
  accelerator      = var.accelerator
  cpus             = 2
  memory           = 4096
  headless         = true
  qemuargs         = [["-cpu", "max"], ["-serial", "file:${var.output_dir}-serial.log"]]

  cd_files = ["${var.cd_dir}/*"]
  cd_label = "OIBCFG"

  communicator   = "winrm"
  winrm_username = "Administrator"
  winrm_password = var.admin_password
  winrm_timeout  = var.timeout

  # Sysprep runs from a SYSTEM scheduled task so that closing WinRM access cannot kill it
  # mid-run. It shuts the VM down and Packer waits for that.
  shutdown_command = "schtasks /create /tn oib-sysprep /ru SYSTEM /sc once /st 00:00 /f /tr \"powershell -NoProfile -ExecutionPolicy Bypass -File C:\\Windows\\Temp\\oib-sysprep.ps1\" && schtasks /run /tn oib-sysprep"
  shutdown_timeout = var.timeout
}

build {
  sources = ["source.qemu.windows"]

  # Guest tools are installed at first logon (see first-logon.ps1); only check them here.
  provisioner "powershell" {
    scripts = ["${var.cd_dir}/check-guest-tools.ps1", "${var.cd_dir}/install-cloudbase-init.ps1"]
    timeout = "2h"
  }

  provisioner "file" {
    source      = "${var.cd_dir}/sysprep.ps1"
    destination = "C:/Windows/Temp/oib-sysprep.ps1"
    timeout     = "10m"
  }
}
