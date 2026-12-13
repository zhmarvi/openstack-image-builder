# Packer provisioner: fail fast if first-logon.ps1 did not install the guest tools.
$ErrorActionPreference = 'Stop'
$svc = Get-Service QEMU-GA
if ($svc.StartType -ne 'Automatic') { throw "QEMU-GA start type is $($svc.StartType)" }
foreach ($d in 'viostor', 'netkvm', 'balloon', 'vioser') {
  if (-not (Get-CimInstance Win32_SystemDriver -Filter "Name='$d'")) { throw "driver $d missing" }
}
Write-Output 'guest tools OK'
