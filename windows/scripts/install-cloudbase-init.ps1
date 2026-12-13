# Download Cloudbase-Init, check its Authenticode signature, install it.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$msi = "$env:TEMP\CloudbaseInitSetup.msi"
Invoke-WebRequest -UseBasicParsing -Uri 'https://cloudbase.it/downloads/CloudbaseInitSetup_Stable_x64.msi' -OutFile $msi
$sig = Get-AuthenticodeSignature $msi
if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Cloudbase Solutions') {
  throw "Cloudbase-Init MSI signature check failed: $($sig.Status) $($sig.SignerCertificate.Subject)"
}
$log = "$env:TEMP\cloudbase-init-install.log"
$p = Start-Process msiexec.exe -ArgumentList '/i', $msi, '/qn', '/l*v', $log, 'LOGGINGSERIALPORTNAME=COM1' -Wait -PassThru
if ($p.ExitCode -ne 0) { throw "Cloudbase-Init install failed: $($p.ExitCode), see $log" }
Remove-Item $msi
