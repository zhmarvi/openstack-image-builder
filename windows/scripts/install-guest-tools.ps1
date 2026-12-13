# Install all VirtIO drivers and the QEMU guest agent from the config CD.
$ErrorActionPreference = 'Stop'
$cd = (Get-Volume -FileSystemLabel 'OIBCFG').DriveLetter + ':'
$p = Start-Process "$cd\virtio-win-guest-tools.exe" -ArgumentList '/install', '/quiet', '/norestart' -Wait -PassThru
# 3010 = success, reboot required
if ($p.ExitCode -notin 0, 3010) { throw "virtio-win-guest-tools failed: $($p.ExitCode)" }
Get-Service QEMU-GA | Set-Service -StartupType Automatic
