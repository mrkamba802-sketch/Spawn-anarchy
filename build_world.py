#!/usr/bin/env python3
"""Build a normal Java Edition world save from the checked-in Sponge source map."""
from __future__ import annotations

import gzip
import struct
from pathlib import Path

from world_export import export_world

ROOT = Path(__file__).resolve().parent
SCHEMATIC = ROOT / "winter_spawn_1.21.4.schem"
OUT = ROOT / "dist"


def read_string(data: bytes, pos: int) -> tuple[str, int]:
    length = struct.unpack_from(">H", data, pos)[0]
    pos += 2
    return data[pos:pos + length].decode("utf-8"), pos + length


def read_payload(kind: int, data: bytes, pos: int):
    if kind == 1:
        return struct.unpack_from(">b", data, pos)[0], pos + 1
    if kind == 2:
        return struct.unpack_from(">h", data, pos)[0], pos + 2
    if kind == 3:
        return struct.unpack_from(">i", data, pos)[0], pos + 4
    if kind == 4:
        return struct.unpack_from(">q", data, pos)[0], pos + 8
    if kind == 5:
        return struct.unpack_from(">f", data, pos)[0], pos + 4
    if kind == 6:
        return struct.unpack_from(">d", data, pos)[0], pos + 8
    if kind == 7:
        length = struct.unpack_from(">i", data, pos)[0]
        pos += 4
        return data[pos:pos + length], pos + length
    if kind == 8:
        return read_string(data, pos)
    if kind == 9:
        item_kind = data[pos]
        length = struct.unpack_from(">i", data, pos + 1)[0]
        pos += 5
        items = []
        for _ in range(length):
            value, pos = read_payload(item_kind, data, pos)
            items.append(value)
        return items, pos
    if kind == 10:
        items = {}
        while True:
            item_kind = data[pos]
            pos += 1
            if item_kind == 0:
                break
            name, pos = read_string(data, pos)
            value, pos = read_payload(item_kind, data, pos)
            items[name] = value
        return items, pos
    if kind == 11:
        length = struct.unpack_from(">i", data, pos)[0]
        pos += 4
        return list(struct.unpack_from(">" + "i" * length, data, pos)), pos + 4 * length
    if kind == 12:
        length = struct.unpack_from(">i", data, pos)[0]
        pos += 4
        return list(struct.unpack_from(">" + "q" * length, data, pos)), pos + 8 * length
    raise ValueError(f"Unsupported NBT tag type {kind}")


def parse_nbt(raw: bytes) -> dict:
    if not raw or raw[0] != 10:
        raise ValueError("Schematic root is not an NBT compound")
    _, pos = read_string(raw, 1)
    root, pos = read_payload(10, raw, pos)
    if pos != len(raw):
        raise ValueError("Unexpected trailing bytes in schematic NBT")
    return root


def read_varints(data: bytes, expected_count: int) -> list[int]:
    values = []
    value = shift = 0
    for byte in data:
        value |= (byte & 0x7F) << shift
        if byte & 0x80:
            shift += 7
            if shift > 35:
                raise ValueError("Malformed block palette varint")
        else:
            values.append(value)
            value = shift = 0
            if len(values) == expected_count:
                break
    if len(values) != expected_count or shift:
        raise ValueError(f"Expected {expected_count} block values, found {len(values)}")
    return values


class SchematicBlocks:
    def __init__(self, path: Path):
        nbt = parse_nbt(gzip.decompress(path.read_bytes()))
        self.W = int(nbt["Width"])
        self.H = int(nbt["Height"])
        self.L = int(nbt["Length"])
        self.palette = {name: int(index) for name, index in nbt["Palette"].items()}
        self.blocks = read_varints(nbt["BlockData"], self.W * self.H * self.L)
        if self.palette.get("minecraft:air") != 0:
            raise ValueError("Expected minecraft:air at palette index zero")

    def get(self, x: int, y: int, z: int) -> int:
        if not (0 <= x < self.W and 0 <= y < self.H and 0 <= z < self.L):
            return 0
        return self.blocks[y * self.L * self.W + z * self.W + x]


def main() -> None:
    if not SCHEMATIC.exists():
        raise FileNotFoundError(f"Missing source schematic: {SCHEMATIC}")
    builder = SchematicBlocks(SCHEMATIC)
    archive = export_world(builder, OUT)
    world_dir = OUT / "Snowpine_Winter_Spawn"
    print(f"Created Java world folder: {world_dir}")
    print(f"Created uploadable world ZIP: {archive} ({archive.stat().st_size} bytes)")
    print(f"Dimensions: {builder.W} x {builder.H} x {builder.L}; palette: {len(builder.palette)}")


if __name__ == "__main__":
    main()
