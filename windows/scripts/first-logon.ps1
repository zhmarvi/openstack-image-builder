# First logon (build only), run from Autounattend FirstLogonCommands.
# 1. Install VirtIO drivers and the QEMU guest agent. NetKVM resets the network adapter,
#    so this must finish BEFORE WinRM is opened (a reset drops Packer's session).
# 2. Open WinRM over HTTP for Packer. sysprep.ps1 reverts this.
$ErrorActionPreference = 'Stop'
Start-Transcript -Path C:\Windows\Temp\oib-first-logon.log
$cd = (Get-Volume -FileSystemLabel 'OIBCFG').DriveLetter + ':'

# Trust Red Hat's driver signing certificate so driver installs cannot block on a prompt.
$cert = (Get-AuthenticodeSignature "$cd\virtio\viostor\viostor.cat").SignerCertificate
$store = New-Object System.Security.Cryptography.X509Certificates.X509Store('TrustedPublisher', 'LocalMachine')
$store.Open('ReadWrite'); $store.Add($cert); $store.Close()

$p = Start-Process "$cd\virtio-win-guest-tools.exe" -ArgumentList '/install', '/quiet', '/norestart' -Wait -PassThru
# 3010 = success, reboot required
if ($p.ExitCode -notin 0, 3010) { throw "virtio-win-guest-tools failed: $($p.ExitCode)" }
Set-Service QEMU-GA -StartupType Automatic

# After the adapter reset Windows may still be identifying the network (or call it Public).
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
