# First logon (build only): open WinRM over HTTP for Packer. sysprep.ps1 reverts this.
$ErrorActionPreference = 'Stop'
Get-NetConnectionProfile | Set-NetConnectionProfile -NetworkCategory Private
winrm quickconfig -quiet
winrm set winrm/config/service '@{AllowUnencrypted="true"}'
winrm set winrm/config/service/auth '@{Basic="true"}'
Set-NetFirewallRule -Name 'WINRM-HTTP-In-TCP' -Enabled True -Profile Any
