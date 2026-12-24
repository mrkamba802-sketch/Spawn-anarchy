from pathlib import Path

path = Path("world_export.py")
source = path.read_text(encoding="utf-8")
replacements = [
    (
        '    for section_y in (4, 5):\n',
        '    first_section = WORLD_BASE_Y // 16\n'
        '    last_section = (WORLD_BASE_Y + builder_h(builder) - 1) // 16\n'
        '    for section_y in range(first_section, last_section + 1):\n'
    ),
    (
        'def _level_dat(level_name: str, archive_size: int) -> bytes:\n',
        'def _level_dat(level_name: str, archive_size: int, builder) -> bytes:\n'
    ),
    (
        '    now_ms = int(time.time() * 1000)\n    world_gen = [\n',
        '    now_ms = int(time.time() * 1000)\n'
        '    spawn_x, spawn_y, spawn_z = getattr(builder, "spawn", (50, WORLD_BASE_Y + 4, 70))\n'
        '    border_x, border_z = getattr(builder, "border_center", (builder.W / 2, builder.L / 2))\n'
        '    border_size = getattr(builder, "border_size", min(builder.W, builder.L) - 10)\n'
        '    world_gen = [\n'
    ),
    ('        T(3, "SpawnX", 50),\n', '        T(3, "SpawnX", int(spawn_x)),\n'),
    ('        T(3, "SpawnY", WORLD_BASE_Y + 4),\n', '        T(3, "SpawnY", int(spawn_y)),\n'),
    ('        T(3, "SpawnZ", 70),\n', '        T(3, "SpawnZ", int(spawn_z)),\n'),
    ('        T(6, "BorderCenterX", 50.0),\n', '        T(6, "BorderCenterX", float(border_x)),\n'),
    ('        T(6, "BorderCenterZ", 50.0),\n', '        T(6, "BorderCenterZ", float(border_z)),\n'),
    ('        T(6, "BorderSize", 112.0),\n', '        T(6, "BorderSize", float(border_size)),\n'),
    (
        '_level_dat("Snowpine Winter Hub", len(region))',
        '_level_dat("Snowpine Winter Hub", len(region), builder)'
    ),
    (
        'archive = out_dir / "Snowpine_Winter_Spawn_1.21.4.zip"',
        'archive = out_dir / "Snowpine_Winter_Spawn.zip"'
    ),
    (
        'zf.write(path, path.relative_to(world_dir).as_posix())',
        'zf.write(path, (Path(WORLD_NAME) / path.relative_to(world_dir)).as_posix())'
    ),
]
for old, new in replacements:
    if old not in source:
        raise SystemExit("Required world_export.py patch target not found: " + old[:80])
    source = source.replace(old, new, 1)
path.write_text(source, encoding="utf-8")
print("World exporter patched for 181x181 world, dynamic sections, spawn and border.")
