# Packer provisioner: fail fast if first-logon.ps1 did not set up drivers and the agent.
$ErrorActionPreference = 'Stop'
$svc = Get-Service QEMU-GA
if ($svc.StartType -ne 'Automatic') { throw "QEMU-GA start type is $($svc.StartType)" }
$staged = (Get-WindowsDriver -Online).OriginalFileName | ForEach-Object { Split-Path $_ -Leaf }
foreach ($inf in 'viostor.inf', 'netkvm.inf', 'vioscsi.inf', 'balloon.inf', 'vioser.inf') {
  if ($inf -notin $staged) { throw "driver $inf not in the driver store" }
}
Write-Output 'guest tools OK'
