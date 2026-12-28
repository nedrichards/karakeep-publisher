# SPDX-License-Identifier: GPL-3.0-only
"""Only a fully updated stable/security package set satisfies release approval."""

import runpy

import pytest

pytestmark = pytest.mark.container
verify = runpy.run_path("scripts/check_debian.py")["verify"]
RELEASE = {"ID": "debian", "VERSION_ID": "13", "VERSION_CODENAME": "trixie"}
POLICY = """Package files:
 100 /var/lib/dpkg/status
     release a=now
 500 https://deb.debian.org/debian trixie/main amd64 Packages
     release v=13.8,o=Debian,a=stable,n=trixie,l=Debian,c=main,b=amd64
 500 https://deb.debian.org/debian-security trixie-security/main amd64 Packages
     release v=13,o=Debian,a=stable-security,n=trixie-security,l=Debian-Security,c=main,b=amd64
"""
CURRENT = "0 upgraded, 0 newly installed, 0 to remove and 0 not upgraded.\n"


def test_current_stable():
    report = verify(RELEASE, POLICY, "", CURRENT)
    assert report["pending_changes"] == 0
    assert not report["held_packages"]
    assert report["suites"] == ["trixie", "trixie-security"]


@pytest.mark.parametrize(
    "fault",
    [
        "distro",
        "version",
        "codename",
        "testing",
        "third-party",
        "missing-security",
        "held",
        "upgrade",
        "kept-back",
        "remove",
        "unknown",
        "duplicate",
    ],
)
def test_rejects_unverified_package_state(fault):
    release, policy, held, simulation = dict(RELEASE), POLICY, "", CURRENT
    if fault in {"distro", "version", "codename"}:
        release[
            {"distro": "ID", "version": "VERSION_ID", "codename": "VERSION_CODENAME"}[
                fault
            ]
        ] = "unexpected"
    elif fault == "testing":
        policy += "     release o=Debian,a=testing,n=forky\n"
    elif fault == "third-party":
        policy += "     release o=Other,n=trixie\n"
    elif fault == "missing-security":
        policy = policy.replace("n=trixie-security", "n=trixie")
    elif fault == "held":
        held = "openssh-client\n"
    elif fault == "upgrade":
        simulation = CURRENT.replace("0 upgraded", "1 upgraded", 1)
    elif fault == "kept-back":
        simulation = CURRENT.replace("0 not upgraded", "1 not upgraded")
    elif fault == "remove":
        simulation = CURRENT.replace("0 to remove", "1 to remove")
    elif fault == "unknown":
        simulation = "unrecognised response"
    else:
        simulation += CURRENT
    with pytest.raises(SystemExit):
        verify(release, policy, held, simulation)
