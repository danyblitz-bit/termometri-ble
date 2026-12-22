# Richiede PowerShell 7 su Windows e la chiave privata del progetto nel profilo personale.
# Nessuna modifica agli archivi Root o TrustedPublisher.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^[0-9A-Fa-f]{40}$')][string]$Thumbprint,
    [switch]$AlreadySigned
)

$ErrorActionPreference = 'Stop'
$root = (Get-Item -LiteralPath $PSScriptRoot).Parent.Parent.FullName
$dir = Join-Path $root 'dist'
$version = (Select-String -LiteralPath (Join-Path $root 'pyproject.toml') -Pattern '^version = "(\d+\.\d+\.\d+)"$').Matches.Groups[1].Value
if (-not $version) { throw 'Versione non valida.' }
$name = "Termometri-BLE-$version-Windows-x64.exe"
$path = Join-Path $dir $name
$file = Get-Item -LiteralPath $path
if ($file.VersionInfo.ProductVersion -cne $version -or $file.VersionInfo.ProductName -cne 'Termometri BLE') {
    throw 'Informazioni di versione incoerenti.'
}
$cert = Get-Item -LiteralPath "Cert:\CurrentUser\My\$Thumbprint"
if (-not $cert.HasPrivateKey -or $cert.NotAfter -le (Get-Date) -or $cert.NotBefore -gt (Get-Date)) {
    throw 'Certificato di progetto non disponibile o scaduto.'
}
$public = [System.Security.Cryptography.X509Certificates.RSACertificateExtensions]::GetRSAPublicKey($cert)
try {
    $expected = $public.ExportSubjectPublicKeyInfoPem().Replace("`r","")
    $code = Get-Content -LiteralPath (Join-Path $root 'termometri/updates.py') -Raw
    if (-not $code.Replace("`r","").Contains($expected)) { throw 'Chiave diversa da quella del client.' }
} finally { $public.Dispose() }

if (-not $AlreadySigned) {
    if ((Get-AuthenticodeSignature -FilePath $path).Status -ne 'NotSigned') {
        throw 'Firma già presente. Ricompila oppure specifica -AlreadySigned per mantenere la firma.'
    }
    Set-AuthenticodeSignature -FilePath $path -Certificate $cert -HashAlgorithm SHA256 -IncludeChain Signer | Out-Null
}
$signature = Get-AuthenticodeSignature -FilePath $path
if (-not $signature.SignerCertificate -or $signature.Status -in @('NotSigned','HashMismatch','NotSupportedFileFormat')) {
    throw 'Firma Authenticode assente o file modificato.'
}
if (-not $AlreadySigned -and $signature.SignerCertificate.Thumbprint -ne $cert.Thumbprint) { throw 'Firmatario inatteso.' }
if ($AlreadySigned -and $signature.Status -ne 'Valid') {throw 'La firma esterna non risulta attendibile per Windows.'}
if ($signature.Status -ne 'Valid') {
    Write-Warning "Firma di progetto senza attendibilità pubblica Windows. $($signature.StatusMessage)"
}
$file = Get-Item -LiteralPath $path
$hash = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
$payload = "Termometri BLE Windows x64`n$version`n$name`n$($file.Length)`n$hash`n"
$key = [System.Security.Cryptography.X509Certificates.RSACertificateExtensions]::GetRSAPrivateKey($cert)
try {
    $signed = $key.SignData([Text.Encoding]::ASCII.GetBytes($payload),
        [Security.Cryptography.HashAlgorithmName]::SHA256,[Security.Cryptography.RSASignaturePadding]::Pss)
} finally { $key.Dispose() }
$manifest = [ordered]@{
    version=$version; name=$name; size=$file.Length; sha256=$hash
    signature=[Convert]::ToBase64String($signed)
}
$manifest | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $dir 'Termometri-BLE.update.json') -Encoding utf8NoBOM
$files = @($name,'Termometri-BLE.update.json','ThirdPartyNotices.zip')
$files | ForEach-Object {
    (Get-FileHash -LiteralPath (Join-Path $dir $_) -Algorithm SHA256).Hash.ToLowerInvariant()+'  '+$_
} | Set-Content -LiteralPath (Join-Path $dir 'SHA256SUMS.txt') -Encoding ascii
[pscustomobject]$manifest | Select-Object version,name,size,sha256
