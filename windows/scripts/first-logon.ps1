# First logon (build only), run from Autounattend FirstLogonCommands.
# 1. Stage all VirtIO drivers and install the QEMU guest agent.
# 2. Open WinRM over HTTP for Packer. sysprep.ps1 reverts this.
$ErrorActionPreference = 'Stop'
Start-Transcript -Path C:\Windows\Temp\oib-first-logon.log
$cd = (Get-Volume -FileSystemLabel 'OIBCFG').DriveLetter + ':'

# Trust Red Hat's driver signing certificate so driver installs cannot block on a prompt.
$cert = (Get-AuthenticodeSignature "$cd\virtio\viostor\viostor.cat").SignerCertificate
$store = New-Object System.Security.Cryptography.X509Certificates.X509Store('TrustedPublisher', 'LocalMachine')
$store.Open('ReadWrite'); $store.Add($cert); $store.Close()

# Setup already installed viostor/NetKVM from these same files, so this does not reset
# the NIC. Drivers for devices OpenStack adds later (balloon, virtio-serial, virtio-scsi)
# go into the driver store and install automatically when the device appears.
pnputil.exe /add-driver "$cd\virtio\*.inf" /subdirs /install
# pnputil: 0 = ok, 3010 = ok/reboot needed, 259 = nothing to install (already current)
if ($LASTEXITCODE -notin 0, 3010, 259) { throw "pnputil failed: $LASTEXITCODE" }

$p = Start-Process msiexec.exe -ArgumentList '/i', "$cd\qemu-ga-x86_64.msi", '/qn', '/norestart' -Wait -PassThru
if ($p.ExitCode -notin 0, 3010) { throw "qemu-ga install failed: $($p.ExitCode)" }
Set-Service QEMU-GA -StartupType Automatic

for ($i = 0; $i -lt 30; $i++) {
  try { Get-NetConnectionProfile -ErrorAction Stop | Set-NetConnectionProfile -NetworkCategory Private -ErrorAction Stop; break }
  catch { Start-Sleep -Seconds 5 }
}
# Works on Public networks too; the firewall rule below is opened for all profiles.
Enable-PSRemoting -SkipNetworkProfileCheck -Force
winrm set winrm/config/service '@{AllowUnencrypted="true"}'
winrm set winrm/config/service/auth '@{Basic="true"}'
Set-NetFirewallRule -Name 'WINRM-HTTP-In-TCP' -Enabled True -Profile Any
Stop-Transcript
