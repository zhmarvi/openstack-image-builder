"""Parse every PowerShell script so syntax errors fail here, not after a 1h Windows install."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from oib import catalog

SCRIPTS = sorted((catalog.ROOT / "windows" / "scripts").glob("*.ps1"))


def parse_errors(script: Path) -> list[str]:
    path = str(script).replace("'", "''")  # PowerShell single-quoted string escaping
    cmd = (
        "$errs = $null; "
        f"[void][System.Management.Automation.Language.Parser]::ParseFile('{path}', "
        "[ref]$null, [ref]$errs); "
        "ConvertTo-Json -InputObject @($errs | ForEach-Object { $_.Message })"
    )
    out = subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", "-Command", cmd],
                         check=True, capture_output=True, text=True).stdout
    return json.loads(out)


@pytest.mark.skipif(not shutil.which("pwsh"), reason="pwsh not installed")
@pytest.mark.parametrize("script", SCRIPTS, ids=lambda p: p.name)
def test_powershell_parses(script):
    assert parse_errors(script) == []


@pytest.mark.skipif(not shutil.which("pwsh"), reason="pwsh not installed")
def test_parse_check_catches_errors(tmp_path):
    bad = tmp_path / "bad.ps1"
    bad.write_text("winrm set x '@{A=\"b\"}\n$x = 1\n")  # unterminated string
    assert parse_errors(bad)
