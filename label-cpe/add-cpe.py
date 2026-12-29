"""Give a CycloneDX document an identity its vulnerability sources can match.

A scanner names what it found; it does not name what the document is ABOUT,
and the two vocabularies that matter here key on the latter.

NVD and JVN match by CPE. Measured 2026-12-29, this estate's documents held
11,253 purls and zero CPEs, so 455,170 NVD rows and 323,800 JVN rows were
matched against a corpus holding nothing they could match.

OSV's Ubuntu data keys on the SOURCE package, as
"pkg:deb/ubuntu/<source>?arch=source&distro=<codename>" with no version in
the purl. A scan of an installed tree emits the BINARY packages instead -
"pkg:deb/ubuntu/dropbear-bin@<version>?arch=amd64&distro=ubuntu-26.10" -
which differs in the name, the arch and the distro, so it matches none of
them. Checked the same day: OSV holds six CVEs against dropbear in Ubuntu
26.10 that neither vocabulary could reach from what the scan wrote.

So one synthetic component is added per document, standing for the source
package, carrying both identities at once.

ONE COMPONENT, NOT A LABEL ON EACH BINARY. dropbear ships three binary
packages from one tree; giving each the same CPE would have Dependency-Track
report one flaw three times.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

# WHERE THE VERSION IN A CPE COMES FROM, and it is not the Debian version.
# NVD records a vulnerability against the version UPSTREAM released, so
# "2026.95" matches, while the full Debian version with its revision,
# snapshot stamp and series suffix matches nothing. Cut the revision, then
# the snapshot and repack suffixes that only a distribution ever adds.
TRAILERS = re.compile(r"(\+git[0-9].*|\+dfsg.*|\+really.*|\+ds.*|~.*)$")

# argv: the script, the document, the package name, the CPE template.
# The template may be empty: the source purl is worth adding on its own.
ARGUMENTS = 4


def upstream_version(version: str) -> str:
    """Reduce a Debian version to the upstream release it was built from."""
    without_epoch = version.split(":", 1)[-1]
    without_revision = without_epoch.rsplit("-", 1)[0]
    return TRAILERS.sub("", without_revision)


def binary_version(components: list[dict]) -> str:
    """Report the Debian version the binaries in one document were built at.

    ANY DEB COMPONENT WILL DO, and matching the package name will not.
    Every deb in the document came from the one source package the job
    built, because the scan unpacks only what it downloaded for that
    package - so the first one carries the right version.

    Matching on the name was the first attempt and it was wrong: a binary
    package need not be named after its source. sane-backends ships
    libsane1, libsane-common, libsane-dev and airsane, not one of which
    begins with "sane-backends", so the whole document went unidentified
    while the step reported success.
    """
    for component in components:
        if (component.get("purl") or "").startswith("pkg:deb/"):
            return component.get("version") or ""
    return ""


def main() -> int:
    """Add the source component one document is about."""
    if len(sys.argv) != ARGUMENTS:
        sys.stderr.write("usage: add-cpe.py <bom.json> <package> <cpe>\n")
        return 2

    path, package, template = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    if template and "%VERSION%" not in template:
        sys.stderr.write("a CPE template must carry %VERSION%\n")
        return 2

    # THE CODENAME IS THE FILE'S NAME. The scan writes one document per
    # series as boms/<codename>.json, and OSV's distro qualifier is that
    # codename - so the document says which series it describes without
    # this action needing to be told once per series.
    codename = path.stem
    if codename == "source":
        sys.stderr.write("  source-tree document: no distro to name\n")
        return 0

    document = json.loads(path.read_text(encoding="utf-8"))
    components = document.get("components") or []
    version = binary_version(components)
    if not version:
        sys.stderr.write(
            f"  no deb in {path.name}: nothing to identify\n"
        )
        return 0

    purl = f"pkg:deb/ubuntu/{package}?arch=source&distro={codename}"
    source = {
        "bom-ref": purl,
        "name": package,
        "purl": purl,
        "type": "application",
        "version": version,
    }
    if template:
        source["cpe"] = template.replace(
            "%VERSION%", upstream_version(version)
        )

    # REPLACE RATHER THAN APPEND, so running twice over one document does
    # not leave two of these.
    document["components"] = [
        c for c in components if c.get("purl") != purl
    ] + [source]
    path.write_text(json.dumps(document, indent=2), encoding="utf-8")

    sys.stderr.write(f"  {path.name}: + {purl}\n")
    if template:
        sys.stderr.write(f"  {path.name}: + {source['cpe']}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
