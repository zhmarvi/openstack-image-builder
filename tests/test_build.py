from pathlib import Path

from oib import catalog
from oib.build import virt_customize_args

ROOT = catalog.ROOT


def test_all_linux_entries_load():
    for f in (ROOT / "catalog" / "linux").glob("*.yaml"):
        catalog.load(f.stem)


def test_rhel_gets_selinux_relabel_last():
    args = virt_customize_args(catalog.load("rocky-9"), Path("w.qcow2"), ROOT)
    assert args[-1] == "--selinux-relabel"
    assert "--update" in args and "qemu-guest-agent" in args


def test_debian_has_no_relabel():
    assert "--selinux-relabel" not in virt_customize_args(catalog.load("debian-13"),
                                                          Path("w.qcow2"), ROOT)


def test_rhel_pins_cmdline_before_update():
    args = virt_customize_args(catalog.load("almalinux-10"), Path("w.qcow2"), ROOT)
    run = args.index("--run")
    assert args[run + 1].endswith("scripts/guest/rhel-pin-kernel-cmdline.sh")
    assert run < args.index("--update")
