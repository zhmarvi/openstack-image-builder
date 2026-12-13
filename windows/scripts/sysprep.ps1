# Run as SYSTEM by the oib-sysprep scheduled task (Packer shutdown_command):
# undo build-only settings, then generalize and power off.
$ErrorActionPreference = 'Stop'
schtasks /delete /tn oib-sysprep /f
# Close the build-time WinRM HTTP/Basic access.
winrm set winrm/config/service '@{AllowUnencrypted="false"}'
winrm set winrm/config/service/auth '@{Basic="false"}'
Set-NetFirewallRule -Name 'WINRM-HTTP-In-TCP' -Enabled False
# The build Administrator password is random and discarded; Cloudbase-Init creates
# the login user ("Admin") from instance metadata. Disable the built-in account.
net user Administrator /active:no
Remove-Item $PSCommandPath, C:\Windows\Temp\oib-first-logon.log -ErrorAction SilentlyContinue
$cbi = 'C:\Program Files\Cloudbase Solutions\Cloudbase-Init\conf\Unattend.xml'
& "$env:SystemRoot\System32\Sysprep\sysprep.exe" /generalize /oobe /shutdown /quiet "/unattend:$cbi"
