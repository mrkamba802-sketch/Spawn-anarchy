#!/usr/bin/env python3
"""Export Snowpine as a regular Minecraft Java 1.21.4 world save."""
from __future__ import annotations

import gzip
import math
import struct
import time
import zipfile
import zlib
from pathlib import Path

DATA_VERSION = 4189
WORLD_NAME = "Snowpine_Winter_Spawn"
WORLD_BASE_Y = 64
MIN_WORLD_Y = -64
MAX_WORLD_Y = 320


class Tag:
    __slots__ = ("kind", "name", "value")
    def __init__(self, kind: int, name: str, value):
        self.kind, self.name, self.value = kind, name, value


def T(kind: int, name: str, value) -> Tag:
    return Tag(kind, name, value)


def _string(value: str) -> bytes:
    raw = value.encode("utf-8")
    if len(raw) > 65535:
        raise ValueError("NBT string too long")
    return struct.pack(">H", len(raw)) + raw


def _signed_long(value: int) -> int:
    value &= (1 << 64) - 1
    return value if value < (1 << 63) else value - (1 << 64)


def _payload(kind: int, value) -> bytes:
    if kind == 1:
        return struct.pack(">b", int(value))
    if kind == 2:
        return struct.pack(">h", int(value))
    if kind == 3:
        return struct.pack(">i", int(value))
    if kind == 4:
        return struct.pack(">q", _signed_long(int(value)))
    if kind == 5:
        return struct.pack(">f", float(value))
    if kind == 6:
        return struct.pack(">d", float(value))
    if kind == 7:
        raw = bytes(value)
        return struct.pack(">i", len(raw)) + raw
    if kind == 8:
        return _string(str(value))
    if kind == 9:
        element_kind, items = value
        return bytes([element_kind]) + struct.pack(">i", len(items)) + b"".join(_payload(element_kind, item) for item in items)
    if kind == 10:
        return b"".join(_write_named(item) for item in value) + b"\x00"
    if kind == 11:
        return struct.pack(">i", len(value)) + b"".join(struct.pack(">i", int(v)) for v in value)
    if kind == 12:
        return struct.pack(">i", len(value)) + b"".join(struct.pack(">q", _signed_long(int(v))) for v in value)
    raise ValueError(f"Unsupported NBT tag type {kind}")


def _write_named(tag: Tag) -> bytes:
    if tag.kind == 0:
        return b"\x00"
    return bytes([tag.kind]) + _string(tag.name) + _payload(tag.kind, tag.value)


def _root_nbt(tags: list[Tag]) -> bytes:
    return b"\x0a" + _string("") + _payload(10, tags)


def _pack_no_crossing(values: list[int], bits: int) -> list[int]:
    """Modern Minecraft packed-long format: entries never straddle longs."""
    per_long = 64 // bits
    mask = (1 << bits) - 1
    longs = [0] * math.ceil(len(values) / per_long)
    for i, value in enumerate(values):
        if value < 0 or value > mask:
            raise ValueError(f"Value {value} does not fit in {bits} bits")
        longs[i // per_long] |= value << ((i % per_long) * bits)
    return longs


def _blockstate_parts(state: str) -> tuple[str, dict[str, str]]:
    if "[" not in state:
        return state, {}
    name, rest = state.split("[", 1)
    rest = rest.rstrip("]")
    props = {}
    for entry in rest.split(","):
        key, value = entry.split("=", 1)
        props[key] = value
    return name, props


def _palette_entry(state: str) -> list[Tag]:
    name, props = _blockstate_parts(state)
    tags = [T(8, "Name", name)]
    if props:
        tags.append(T(10, "Properties", [T(8, k, v) for k, v in sorted(props.items())]))
    return tags


def builder_h(builder) -> int:
    return builder.H if hasattr(builder, "H") else 32


def _make_section(builder, chunk_x: int, chunk_z: int, section_y: int, reverse_palette: dict[int, str]) -> Tag | None:
    palette: list[str] = ["minecraft:air"]
    local_ids = {"minecraft:air": 0}
    indices = [0] * 4096
    non_air = False

    for sy in range(16):
        local_y = (section_y - (WORLD_BASE_Y // 16)) * 16 + sy
        if not (0 <= local_y < builder_h(builder)):
            continue
        for z in range(16):
            gz = chunk_z * 16 + z
            for x in range(16):
                gx = chunk_x * 16 + x
                global_palette_id = builder.get(gx, local_y, gz)
                if global_palette_id == 0:
                    continue
                state = reverse_palette[global_palette_id]
                local_id = local_ids.get(state)
                if local_id is None:
                    local_id = len(palette)
                    local_ids[state] = local_id
                    palette.append(state)
                indices[sy * 256 + z * 16 + x] = local_id
                non_air = True

    if not non_air:
        return None

    bits = max(4, (len(palette) - 1).bit_length())
    block_state_tags = [T(9, "palette", (10, [_palette_entry(state) for state in palette]))]
    if len(palette) > 1:
        block_state_tags.append(T(12, "data", _pack_no_crossing(indices, bits)))

    section_tags = [
        T(1, "Y", section_y),
        T(10, "block_states", block_state_tags),
        T(10, "biomes", [T(9, "palette", (8, ["minecraft:snowy_plains"]))]),
    ]
    return T(10, "", section_tags)


def _make_chunk(builder, chunk_x: int, chunk_z: int, reverse_palette: dict[int, str]) -> bytes:
    sections = []
    heights_surface = [0] * 256
    heights_motion = [0] * 256
    heights_motion_no_leaves = [0] * 256

    first_section = WORLD_BASE_Y // 16
    last_section = (WORLD_BASE_Y + builder_h(builder) - 1) // 16
    for section_y in range(first_section, last_section + 1):
        section = _make_section(builder, chunk_x, chunk_z, section_y, reverse_palette)
        if section is not None:
            sections.append(section.value)

    for z in range(16):
        gz = chunk_z * 16 + z
        for x in range(16):
            gx = chunk_x * 16 + x
            col = z * 16 + x
            top_surface = top_motion = top_no_leaves = 0
            for local_y in range(builder_h(builder)):
                global_palette_id = builder.get(gx, local_y, gz)
                if global_palette_id == 0:
                    continue
                state = reverse_palette[global_palette_id]
                height_value = WORLD_BASE_Y + local_y + 1 - MIN_WORLD_Y
                top_surface = max(top_surface, height_value)
                top_motion = max(top_motion, height_value)
                if "_leaves[" not in state:
                    top_no_leaves = max(top_no_leaves, height_value)
            heights_surface[col] = top_surface
            heights_motion[col] = top_motion
            heights_motion_no_leaves[col] = top_no_leaves

    height_bits = (MAX_WORLD_Y - MIN_WORLD_Y).bit_length()
    heightmaps = [
        T(12, "WORLD_SURFACE", _pack_no_crossing(heights_surface, height_bits)),
        T(12, "WORLD_SURFACE_WG", _pack_no_crossing(heights_surface, height_bits)),
        T(12, "MOTION_BLOCKING", _pack_no_crossing(heights_motion, height_bits)),
        T(12, "MOTION_BLOCKING_NO_LEAVES", _pack_no_crossing(heights_motion_no_leaves, height_bits)),
    ]
    structures = [T(10, "starts", []), T(10, "References", [])]
    tags = [
        T(3, "DataVersion", DATA_VERSION),
        T(3, "xPos", chunk_x),
        T(3, "yPos", -4),
        T(3, "zPos", chunk_z),
        T(8, "Status", "minecraft:full"),
        T(4, "LastUpdate", 0),
        T(4, "InhabitedTime", 0),
        T(9, "sections", (10, sections)),
        T(10, "Heightmaps", heightmaps),
        T(9, "block_entities", (10, [])),
        T(9, "block_ticks", (10, [])),
        T(9, "fluid_ticks", (10, [])),
        T(10, "structures", structures),
        T(1, "isLightOn", 0),
    ]
    return _root_nbt(tags)


def _region_file(builder) -> bytes:
    reverse_palette = {idx: state for state, idx in builder.palette.items()}
    header = bytearray(8192)
    sectors = bytearray()
    next_sector = 2
    timestamp = int(time.time())
    chunks_x = math.ceil(builder.W / 16)
    chunks_z = math.ceil(builder.L / 16)

    for cz in range(chunks_z):
        for cx in range(chunks_x):
            raw_nbt = _make_chunk(builder, cx, cz, reverse_palette)
            compressed = zlib.compress(raw_nbt, level=9)
            record = struct.pack(">I", len(compressed) + 1) + b"\x02" + compressed
            sector_count = math.ceil(len(record) / 4096)
            if sector_count > 255:
                raise ValueError("Chunk data exceeds Anvil sector limit")
            offset = next_sector
            index = cx + cz * 32
            header[index * 4:index * 4 + 4] = offset.to_bytes(3, "big") + bytes([sector_count])
            time_offset = 4096 + index * 4
            header[time_offset:time_offset + 4] = struct.pack(">I", timestamp)
            sectors.extend(record)
            sectors.extend(b"\x00" * (sector_count * 4096 - len(record)))
            next_sector += sector_count

    return bytes(header + sectors)


def _dimension_overworld() -> Tag:
    # Use vanilla noise terrain. The previous custom flat preset had a single
    # bedrock layer, which made newly generated chunks look like a bedrock void
    # when this hub save was accidentally used as the server's main world.
    biome_source = [
        T(8, "type", "minecraft:multi_noise"),
        T(8, "preset", "minecraft:overworld"),
    ]
    generator = [
        T(8, "type", "minecraft:noise"),
        T(8, "settings", "minecraft:overworld"),
        T(10, "biome_source", biome_source),
    ]
    return T(10, "minecraft:overworld", [
        T(8, "type", "minecraft:overworld"),
        T(10, "generator", generator),
    ])


def _dimension_nether() -> Tag:
    biome_source = [T(8, "type", "minecraft:multi_noise"), T(8, "preset", "minecraft:nether")]
    generator = [
        T(8, "type", "minecraft:noise"),
        T(8, "settings", "minecraft:nether"),
        T(10, "biome_source", biome_source),
    ]
    return T(10, "minecraft:the_nether", [
        T(8, "type", "minecraft:the_nether"), T(10, "generator", generator)
    ])


def _dimension_end() -> Tag:
    generator = [
        T(8, "type", "minecraft:noise"),
        T(8, "settings", "minecraft:end"),
        T(10, "biome_source", [T(8, "type", "minecraft:the_end")]),
    ]
    return T(10, "minecraft:the_end", [
        T(8, "type", "minecraft:the_end"), T(10, "generator", generator)
    ])


def _level_dat(level_name: str, region_size: int, builder) -> bytes:
    now_ms = int(time.time() * 1000)
    spawn_x, spawn_y, spawn_z = getattr(builder, 'spawn', (50, WORLD_BASE_Y + 4, 70))
    border_x, border_z = getattr(builder, 'border_center', (builder.W / 2, builder.L / 2))
    border_size = getattr(builder, 'border_size', min(builder.W, builder.L) - 10)
    world_gen = [
        T(1, "bonus_chest", 0),
        T(1, "generate_features", 1),
        T(4, "seed", 12042024),
        T(10, "dimensions", [_dimension_overworld(), _dimension_nether(), _dimension_end()]),
    ]
    datapacks = [
        T(9, "Enabled", (8, ["vanilla"])),
        T(9, "Disabled", (8, [])),
    ]
    gamerules = [
        T(8, "doDaylightCycle", "false"),
        T(8, "doWeatherCycle", "false"),
        T(8, "doMobSpawning", "false"),
        T(8, "doPatrolSpawning", "false"),
        T(8, "doTraderSpawning", "false"),
    ]
    version = [
        T(3, "Id", DATA_VERSION), T(8, "Name", "1.21.4"),
        T(8, "Series", "main"), T(1, "Snapshot", 0),
    ]
    data = [
        T(3, "DataVersion", DATA_VERSION),
        T(3, "version", 19133),
        T(8, "LevelName", level_name),
        T(1, "allowCommands", 1),
        T(3, "GameType", 0),
        T(1, "hardcore", 0),
        T(1, "initialized", 1),
        T(1, "raining", 1),
        T(1, "thundering", 0),
        T(3, "rainTime", 1000000),
        T(3, "thunderTime", 0),
        T(3, "clearWeatherTime", 0),
        T(3, "SpawnX", int(spawn_x)),
        T(3, "SpawnY", int(spawn_y)),
        T(3, "SpawnZ", int(spawn_z)),
        T(1, "Difficulty", 0),
        T(1, "DifficultyLocked", 1),
        T(4, "Time", 0),
        T(4, "DayTime", 13000),
        T(4, "LastPlayed", now_ms),
        T(4, "SizeOnDisk", region_size),
        T(6, "BorderCenterX", float(border_x)),
        T(6, "BorderCenterZ", float(border_z)),
        T(6, "BorderSize", float(border_size)),
        T(6, "BorderSafeZone", 5.0),
        T(6, "BorderDamagePerBlock", 0.2),
        T(6, "BorderWarningBlocks", 5.0),
        T(6, "BorderWarningTime", 15.0),
        T(9, "ServerBrands", (8, ["vanilla"])),
        T(10, "DataPacks", datapacks),
        T(10, "GameRules", gamerules),
        T(10, "Version", version),
        T(10, "WorldGenSettings", world_gen),
    ]
    return gzip.compress(_root_nbt([T(10, "Data", data)]), compresslevel=9, mtime=0)


def export_world(builder, out_dir: Path) -> Path:
    """Create a normal Java world ZIP with level.dat and Anvil region data."""
    world_dir = out_dir / WORLD_NAME
    if world_dir.exists():
        import shutil
        shutil.rmtree(world_dir)
    (world_dir / "region").mkdir(parents=True, exist_ok=True)
    (world_dir / "datapacks").mkdir(parents=True, exist_ok=True)
    (world_dir / "playerdata").mkdir(parents=True, exist_ok=True)
    (world_dir / "entities").mkdir(parents=True, exist_ok=True)
    (world_dir / "poi").mkdir(parents=True, exist_ok=True)

    region = _region_file(builder)
    (world_dir / "region" / "r.0.0.mca").write_bytes(region)
    (world_dir / "session.lock").write_bytes(struct.pack(">q", int(time.time() * 1000)))
    (world_dir / "level.dat").write_bytes(_level_dat("Snowpine Winter Hub", len(region), builder))

    archive = out_dir / "Snowpine_Winter_Spawn.zip"
    if archive.exists():
        archive.unlink()
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in sorted(world_dir.rglob("*")):
            if path.is_file():
                zf.write(path, (Path(WORLD_NAME) / path.relative_to(world_dir)).as_posix())
    return archive
