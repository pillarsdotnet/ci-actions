"""Write a CPE onto the component a CycloneDX document is about.

Dependency-Track matches a component against NVD and JVN by CPE and against
OSV and GitHub by purl, and nothing translates between them. This estate's
documents carry 11,253 purls and, before this ran, zero CPEs - so the two
largest mirrors on the host, 455,170 NVD rows and 323,800 JVN rows, were
matched against a corpus holding nothing they could match. For a C project
the CPE is the only identity that exists at all: there is no package
manager to give it a purl.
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

# argv: the script, the document, the template, the package name.
ARGUMENTS = 4


def upstream_version(version: str) -> str:
    """Reduce a Debian version to the upstream release it was built from."""
    without_epoch = version.split(":", 1)[-1]
    without_revision = without_epoch.rsplit("-", 1)[0]
    return TRAILERS.sub("", without_revision)


def main() -> int:
    """Label every component the template names, in one document."""
    if len(sys.argv) != ARGUMENTS:
        sys.stderr.write(
            "usage: add-cpe.py <bom.json> <cpe-template> <package-name>\n"
        )
        return 2

    path, template, package = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    if "%VERSION%" not in template:
        sys.stderr.write("the template must carry %VERSION%\n")
        return 2

    document = json.loads(path.read_text(encoding="utf-8"))
    labelled = 0

    # EVERY BINARY OF ONE SOURCE, not just the one named: dropbear ships
    # dropbear-bin, dropbear-initramfs and more, and each is the same
    # upstream code. Matching on the name's prefix labels them together,
    # which is what the CPE says about them anyway.
    for component in document.get("components") or []:
        name = component.get("name") or ""
        if name != package and not name.startswith(package + "-"):
            continue
        version = upstream_version(component.get("version") or "")
        if not version:
            continue
        component["cpe"] = template.replace("%VERSION%", version)
        labelled += 1
        sys.stderr.write(f"  {name}: {component['cpe']}\n")

    if labelled:
        path.write_text(json.dumps(document, indent=2), encoding="utf-8")
    sys.stderr.write(f"  labelled {labelled} component(s) in {path.name}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
