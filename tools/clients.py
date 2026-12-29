"""Live targets shared by the reader, example builds and CurseForge publisher."""

import re
from typing import NamedTuple


class Client(NamedTuple):
    name: str
    product: str
    build: str
    folder: str
    version_type: int

    @property
    def version(self):
        return self.build.rsplit(".", 1)[0]

    @property
    def interface(self):
        major, minor, patch = map(int, self.version.split("."))
        return f"{major}{minor:02}{patch:02}"


# Blizzard live feeds, 2026-12-22. Hardcore uses the Era installation.
# CurseForge gameVersionTypeID values (not game versions or Interface numbers):
# https://github.com/BigWigsMods/packager/blob/8b152ed271e91433e57db540a0a333c818b18402/release.sh#L2903-L2910
FOREVER_16001 = Client("WoW Forever", "wowf", "1.60.1.71346", "_forever_", 88568)
CLIENTS = (
    Client("Classic Era / Hardcore", "wow_classic_era", "1.15.9.71313", "_classic_era_", 67408),
    Client("Burning Crusade Classic Anniversary", "wow_anniversary", "2.5.6.71321", "_anniversary_", 73246),
    Client("Mists of Pandaria Classic", "wow_classic", "5.5.4.71317", "_classic_", 79434),
    FOREVER_16001._replace(build="1.60.1.71542"),
    Client("Retail", "wow", "12.1.7.71586", "_retail_", 517),
)


def check_interfaces(lines, source, clients=CLIENTS):
    """Require one unambiguous universal TOC. Order and whitespace are immaterial."""
    fields = [line.partition(":")[2] for line in lines
              if re.match(r"^\s*##\s*Interface\s*:", line, re.IGNORECASE)]
    expected = [client.interface for client in clients]
    if len(fields) != 1 or sorted(v.strip() for v in fields[0].split(",")) != sorted(expected):
        raise ValueError(f"{source} must declare exactly one ## Interface: {', '.join(expected)}")
