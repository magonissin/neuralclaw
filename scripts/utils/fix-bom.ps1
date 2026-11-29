Get-ChildItem "d:\neuralclaw\scripts" -Filter "*.ps1" -Recurse | ForEach-Object {
    $c = [System.IO.File]::ReadAllText($_.FullName)
    $clean = $c.TrimStart([char]0xFEFF)
    if ($c -ne $clean) {
        [System.IO.File]::WriteAllText($_.FullName, $clean, [System.Text.UTF8Encoding]::new($false))
        Write-Host "BOM removido: $($_.Name)"
    }
}
