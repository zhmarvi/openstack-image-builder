"""Parse every PowerShell script so syntax errors fail here, not after a 1h Windows install."""
import json
import shutil
import subprocess

import pytest

from oib import catalog

SCRIPTS = sorted((catalog.ROOT / "windows" / "scripts").glob("*.ps1"))
PARSE = (
    "$errs = $null; "
    "[void][System.Management.Automation.Language.Parser]::ParseFile($args[0], [ref]$null, [ref]$errs); "
    "$errs | ForEach-Object { $_.Message } | ConvertTo-Json -AsArray"
)


@pytest.mark.skipif(not shutil.which("pwsh"), reason="pwsh not installed")
@pytest.mark.parametrize("script", SCRIPTS, ids=lambda p: p.name)
def test_powershell_parses(script):
    out = subprocess.run(["pwsh", "-NoProfile", "-Command", PARSE, str(script)],
                         check=True, capture_output=True, text=True).stdout
    assert json.loads(out or "[]") == []
