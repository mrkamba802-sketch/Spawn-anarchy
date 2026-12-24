#!/usr/bin/env python3
"""Build a spacious winter village hub as a normal Minecraft Java 1.21.4 world."""
from __future__ import annotations

import json
import math
from array import array
from pathlib import Path
from PIL import Image, ImageDraw

from world_export import export_world

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "dist"
OUT.mkdir(exist_ok=True)
W = L = 181
H = 56
CX = CZ = 90
BASE_Y = 64


class Builder:
    def __init__(self):
        self.W, self.H, self.L = W, H, L
        self.palette = {"minecraft:air": 0}
        self.blocks = array("I", [0]) * (W * H * L)
        self.spawn = (CX, BASE_Y + 4, 132)
        self.border_center = (CX, CZ)
        self.border_size = 174.0

    def index(self, x, y, z):
        return y * self.L * self.W + z * self.W + x

    def set(self, x, y, z, block):
        if not (0 <= x < W and 0 <= y < H and 0 <= z < L):
            return
        idx = self.palette.get(block)
        if idx is None:
            idx = len(self.palette)
            self.palette[block] = idx
        self.blocks[self.index(x, y, z)] = idx

    def get(self, x, y, z):
        if not (0 <= x < W and 0 <= y < H and 0 <= z < L):
            return 0
        return self.blocks[self.index(x, y, z)]

    def fill(self, x1, y1, z1, x2, y2, z2, block):
        xa, xb = sorted((x1, x2))
        ya, yb = sorted((y1, y2))
        za, zb = sorted((z1, z2))
        for y in range(max(0, ya), min(H-1, yb)+1):
            for z in range(max(0, za), min(L-1, zb)+1):
                for x in range(max(0, xa), min(W-1, xb)+1):
                    self.set(x, y, z, block)

    def disk(self, cx, cz, y, radius, block, inner=0):
        r2, i2 = radius * radius, inner * inner
        for z in range(max(0, cz-radius), min(L, cz+radius+1)):
            for x in range(max(0, cx-radius), min(W, cx+radius+1)):
                d2 = (x-cx)**2 + (z-cz)**2
                if i2 <= d2 <= r2:
                    self.set(x, y, z, block)

    def path(self, x1, z1, x2, z2, width=11, block="minecraft:calcite"):
        dx, dz = x2-x1, z2-z1
        steps = max(abs(dx), abs(dz), 1)
        radius = width / 2 + 0.6
        for i in range(steps+1):
            x = round(x1 + dx*i/steps)
            z = round(z1 + dz*i/steps)
            for oz in range(-width//2-1, width//2+2):
                for ox in range(-width//2-1, width//2+2):
                    if ox*ox + oz*oz <= radius*radius:
                        self.set(x+ox, 2, z+oz, block)
            self.set(x, 2, z, "minecraft:packed_ice")


def ground_and_roads(b):
    # Circular snow island surrounded by a frozen lake, not an empty void.
    for z in range(L):
        for x in range(W):
            d = math.hypot(x-CX, z-CZ)
            b.set(x, 0, z, "minecraft:bedrock")
            if d <= 84:
                b.set(x, 1, z, "minecraft:stone_bricks")
                b.set(x, 2, z, "minecraft:snow_block")
                if d > 80:
                    b.set(x, 2, z, "minecraft:polished_andesite")
                if d > 82:
                    b.set(x, 3, z, "minecraft:stone_brick_slab[type=top,waterlogged=false]")
            else:
                b.set(x, 1, z, "minecraft:blue_ice")
                b.set(x, 2, z, "minecraft:ice")
                if (x*7 + z*11) % 29 == 0:
                    b.set(x, 2, z, "minecraft:packed_ice")

    # Large central square and concentric ring paving.
    for z in range(CZ-39, CZ+40):
        for x in range(CX-39, CX+40):
            d = math.hypot(x-CX, z-CZ)
            if d <= 38:
                if 28 <= d <= 30:
                    block = "minecraft:packed_ice"
                elif 31 <= d <= 32:
                    block = "minecraft:polished_andesite"
                elif round(d) % 8 == 0:
                    block = "minecraft:calcite"
                elif (x+z) % 11 == 0:
                    block = "minecraft:smooth_quartz"
                else:
                    block = "minecraft:polished_andesite"
                b.set(x, 2, z, block)

    # Broad four-way paths and smaller diagonals to the village cottages.
    for end in [(CX, 24), (CX, 158), (24, CZ), (156, CZ)]:
        b.path(CX, CZ, end[0], end[1], 13)
    for end in [(43, 43), (137, 43), (50, 148), (137, 137)]:
        b.path(CX, CZ, end[0], end[1], 9)

    # Circular promenade with blue-ice edging around the central garden.
    b.disk(CX, CZ, 2, 27, "minecraft:packed_ice", inner=25)
    b.disk(CX, CZ, 2, 24, "minecraft:polished_andesite", inner=23)

    # Decorative stone and lantern rim.
    for angle in range(0, 360, 10):
        a = math.radians(angle)
        x, z = round(CX+82*math.cos(a)), round(CZ+82*math.sin(a))
        b.fill(x-1, 3, z-1, x+1, 4, z+1, "minecraft:stone_bricks")
        b.set(x, 5, z, "minecraft:lantern[hanging=false]")


def cabin(b, cx, cz, hw=8, hd=7, dark=False):
    x1, x2, z1, z2 = cx-hw, cx+hw, cz-hd, cz+hd
    wall = "minecraft:dark_oak_planks" if dark else "minecraft:spruce_planks"
    b.fill(x1, 2, z1, x2, 2, z2, "minecraft:spruce_planks")
    b.fill(x1, 3, z1, x2, 9, z2, wall)

    # Exposed timber frame and tall icy-blue windows.
    for x in (x1, x1+4, x2-4, x2):
        for z in (z1, z2):
            b.fill(x, 3, z, x, 9, z, "minecraft:stripped_spruce_log[axis=y]")
    for z in (z1, z2):
        for x in (cx-3, cx+3):
            if z != z2 or x not in (cx-1, cx, cx+1):
                b.fill(x, 5, z, x, 7, z, "minecraft:light_blue_stained_glass")
                side = z-1 if z == z1 else z+1
                b.set(x-1, 6, side, "minecraft:spruce_trapdoor")
                b.set(x+1, 6, side, "minecraft:spruce_trapdoor")
    for x in (x1, x2):
        for z in (cz-2, cz+2):
            b.fill(x, 5, z, x, 7, z, "minecraft:light_blue_stained_glass")

    # Deep entry, door, porch and timber canopy.
    b.fill(cx-1, 3, z2, cx+1, 6, z2, "minecraft:air")
    b.set(cx, 3, z2, "minecraft:spruce_door[facing=south,half=lower,hinge=left,open=false,powered=false]")
    b.set(cx, 4, z2, "minecraft:spruce_door[facing=south,half=upper,hinge=left,open=false,powered=false]")
    b.fill(cx-3, 8, z2+1, cx+3, 8, z2+3, "minecraft:spruce_planks")
    b.fill(cx-2, 2, z2+1, cx+2, 2, z2+4, "minecraft:spruce_slab[type=top,waterlogged=false]")
    for x in (cx-3, cx+3):
        b.fill(x, 3, z2+2, x, 7, z2+2, "minecraft:oak_fence")

    # Triangular gable ends and a stepped, snowy roof.
    for yoff in range(7):
        span = max(0, hw-yoff)
        for x in range(cx-span, cx+span+1):
            b.set(x, 10+yoff, z1, wall)
            b.set(x, 10+yoff, z2, wall)
    for level in range(7):
        rz1, rz2 = z1-1+level, z2+1-level
        b.fill(x1-1, 10+level, rz1, x2+1, 10+level, rz2, "minecraft:spruce_planks")
        if level in (0, 2, 4, 6):
            for x in range(x1-1, x2+2):
                b.set(x, 11+level, rz1, "minecraft:snow")
                b.set(x, 11+level, rz2, "minecraft:snow")
    b.fill(cx-hw, 17, cz, cx+hw, 17, cz, "minecraft:dark_oak_log[axis=x]")

    # Brick chimney, warm hearth, table and outside lanterns.
    chx, chz = cx+hw-2, cz-hd+3
    b.fill(chx, 12, chz, chx+1, 18, chz+1, "minecraft:bricks")
    b.fill(chx, 19, chz, chx+1, 19, chz+1,
           "minecraft:campfire[lit=true,signal_fire=false,waterlogged=false,facing=north]")
    b.fill(cx-hw+2, 3, cz-hd+2, cx-hw+4, 4, cz-hd+2, "minecraft:bricks")
    b.set(cx-hw+3, 3, cz-hd+3, "minecraft:campfire[lit=true,signal_fire=false,waterlogged=false,facing=north]")
    b.fill(cx+3, 3, cz+1, cx+5, 3, cz+1, "minecraft:spruce_slab[type=bottom,waterlogged=false]")
    b.set(cx+4, 3, cz+3, "minecraft:spruce_stairs[facing=north,half=bottom,shape=straight,waterlogged=false]")
    for z in (cz-4, cz+4):
        b.fill(cx-hw-1, 4, z, cx-hw-1, 6, z, "minecraft:chain")
        b.set(cx-hw-1, 3, z, "minecraft:lantern[hanging=false]")


def pavilion(b, cx, cz, hw, hd, kind, slots):
    x1, x2, z1, z2 = cx-hw, cx+hw, cz-hd, cz+hd
    b.fill(x1, 2, z1, x2, 2, z2, "minecraft:polished_andesite")
    b.fill(x1+2, 2, z1+2, x2-2, 2, z2-2, "minecraft:calcite")
    # Open timber arcade with repeated posts and lanterns.
    for x in range(x1, x2+1, 6):
        for z in (z1, z2):
            b.fill(x, 3, z, x, 10, z, "minecraft:stripped_spruce_log[axis=y]")
            b.set(x, 11, z, "minecraft:lantern[hanging=false]")
    for z in range(z1+3, z2, 6):
        for x in (x1, x2):
            b.fill(x, 3, z, x, 10, z, "minecraft:stripped_spruce_log[axis=y]")
    for a, c in [(x1,x2)]:
        b.fill(a, 10, z1, c, 10, z1, "minecraft:spruce_planks")
        b.fill(a, 10, z2, c, 10, z2, "minecraft:spruce_planks")
    b.fill(x1, 10, z1, x1, 10, z2, "minecraft:spruce_planks")
    b.fill(x2, 10, z1, x2, 10, z2, "minecraft:spruce_planks")

    # Layered roof with deep eaves and snowy trim.
    for level in range(6):
        rx1, rx2 = x1-1+level, x2+1-level
        rz1, rz2 = z1-1+level, z2+1-level
        b.fill(rx1, 11+level, rz1, rx2, 11+level, rz2, "minecraft:spruce_planks")
        if level in (0, 2, 4, 5):
            for x in range(rx1, rx2+1):
                b.set(x, 12+level, rz1, "minecraft:snow")
                b.set(x, 12+level, rz2, "minecraft:snow")

    if kind == "cases":
        for sx, sz in slots:
            b.fill(sx-2, 3, sz-2, sx+2, 3, sz+2, "minecraft:stone_bricks")
            b.fill(sx-1, 4, sz-1, sx+1, 4, sz+1, "minecraft:polished_blackstone")
            b.set(sx, 5, sz, "minecraft:sea_lantern")
            b.set(sx, 6, sz, "minecraft:amethyst_block")
            b.set(sx, 7, sz, "minecraft:chain")
            b.set(sx, 8, sz, "minecraft:lantern[hanging=false]")
    else:
        for sx, sz in slots:
            b.disk(sx, sz, 3, 3, "minecraft:stone_bricks")
            b.disk(sx, sz, 4, 2, "minecraft:calcite")
            b.set(sx, 4, sz, "minecraft:gold_block")
            b.set(sx, 9, sz, "minecraft:lantern[hanging=false]")
            b.fill(sx-2, 3, sz-6, sx+2, 4, sz-5, "minecraft:spruce_planks")
            b.set(sx, 5, sz-5, "minecraft:lantern[hanging=false]")


def christmas_tree(b):
    b.disk(CX, CZ, 3, 17, "minecraft:stone_bricks")
    b.disk(CX, CZ, 4, 15, "minecraft:packed_ice")
    b.disk(CX, CZ, 4, 12, "minecraft:snow_block")
    b.fill(CX-1, 5, CZ-1, CX+1, 40, CZ+1, "minecraft:spruce_log[axis=y]")
    tiers = [(7,10),(10,13),(13,12),(16,11),(19,10),(22,9),(25,8),(28,7),(31,6),(34,5),(37,3)]
    for y, radius in tiers:
        for z in range(CZ-radius, CZ+radius+1):
            for x in range(CX-radius, CX+radius+1):
                dx, dz = x-CX, z-CZ
                if dx*dx+dz*dz <= radius*radius and abs(dx)+abs(dz) <= radius*1.72:
                    b.set(x, y, z, "minecraft:spruce_leaves[persistent=true,distance=1]")
                    if (x*3+z*5+y) % 11 == 0:
                        b.set(x, y+1, z, "minecraft:snow")
    ornaments = [(-8,9),(-5,12),(5,12),(8,9),(-10,16),(10,16),(-7,20),(7,20),
                 (-6,25),(6,25),(-4,30),(4,30),(0,18),(0,27)]
    colors = ["minecraft:red_wool","minecraft:yellow_wool","minecraft:light_blue_wool","minecraft:magenta_wool"]
    for i, (dx, y) in enumerate(ornaments):
        rz = int(math.sqrt(max(0, 11**2-dx**2)))
        for side in (-1, 1):
            z = CZ + side*rz
            b.set(CX+dx, y, z, colors[i % len(colors)])
            if i % 2 == 0:
                b.set(CX+dx, y-1, z, "minecraft:glowstone")
    b.set(CX, 41, CZ, "minecraft:sea_lantern")
    b.set(CX, 42, CZ, "minecraft:gold_block")
    b.set(CX, 43, CZ, "minecraft:lightning_rod[facing=up,waterlogged=false]")
    for dx, dz in [(0,-19),(0,19),(-19,0),(19,0)]:
        b.fill(CX+dx-2, 4, CZ+dz-1, CX+dx+2, 4, CZ+dz+1, "minecraft:spruce_slab[type=bottom,waterlogged=false]")
        b.set(CX+dx, 5, CZ+dz, "minecraft:lantern[hanging=false]")


def spruce_tree(b, cx, cz, height=13, radius=4):
    b.fill(cx, 2, cz, cx, 2+height, cz, "minecraft:spruce_log[axis=y]")
    for layer in range(2, height+1, 2):
        r = max(1, radius-layer//3)
        for z in range(cz-r, cz+r+1):
            for x in range(cx-r, cx+r+1):
                if abs(x-cx)+abs(z-cz) <= r+1:
                    b.set(x, 2+layer, z, "minecraft:spruce_leaves[persistent=true,distance=1]")
                    if (x+z+layer) % 9 == 0:
                        b.set(x, 3+layer, z, "minecraft:snow")


def lamp(b, x, z, tall=False):
    top = 7 if tall else 5
    b.fill(x, 3, z, x, top, z, "minecraft:stripped_spruce_log[axis=y]")
    b.set(x-1, top, z, "minecraft:chain")
    b.set(x+1, top, z, "minecraft:chain")
    b.set(x, top+1, z, "minecraft:lantern[hanging=false]")
    b.fill(x-1, 2, z-1, x+1, 2, z+1, "minecraft:stone_bricks")


def frozen_pond(b, cx=45, cz=120):
    for z in range(cz-13, cz+14):
        for x in range(cx-18, cx+19):
            q = ((x-cx)/18)**2 + ((z-cz)/13)**2
            if q <= 1:
                if q > .88: block = "minecraft:stone_bricks"
                elif q > .76: block = "minecraft:packed_ice"
                else: block = "minecraft:blue_ice" if (x+z)%5 else "minecraft:ice"
                b.set(x, 2, z, block)
    b.fill(cx-6, 3, cz-15, cx+6, 3, cz-13, "minecraft:spruce_planks")
    for x in range(cx-6, cx+7, 3):
        b.fill(x, 4, cz-15, x, 6, cz-15, "minecraft:oak_fence")
    for x,z in [(cx-14,cz-8),(cx+14,cz+8),(cx-13,cz+7),(cx+12,cz-8)]:
        spruce_tree(b,x,z,8,3)


def preview(b, path):
    scale = 4
    image = Image.new("RGB", (W*scale, L*scale), (230,240,248))
    pixels = image.load()
    colors = {
        "minecraft:snow_block": (234,244,251), "minecraft:calcite": (221,231,236),
        "minecraft:polished_andesite": (125,143,156), "minecraft:packed_ice": (133,197,225),
        "minecraft:blue_ice": (78,158,208), "minecraft:ice": (164,215,232),
        "minecraft:stone_bricks": (91,101,110), "minecraft:spruce_planks": (112,82,57),
        "minecraft:dark_oak_planks": (75,51,38),
        "minecraft:spruce_leaves[persistent=true,distance=1]": (25,88,66),
        "minecraft:sea_lantern": (185,224,220), "minecraft:bricks": (140,74,60),
        "minecraft:light_blue_stained_glass": (123,194,225), "minecraft:gold_block": (232,190,62),
        "minecraft:smooth_quartz": (236,236,230), "minecraft:bedrock": (70,70,76),
    }
    reverse = {v:k for k,v in b.palette.items()}
    for z in range(L):
        for x in range(W):
            top = 0
            for y in range(H-1,-1,-1):
                value = b.get(x,y,z)
                if value:
                    top = value
                    break
            if top:
                color = colors.get(reverse[top], (170,185,196))
                for yy in range(z*scale,(z+1)*scale):
                    for xx in range(x*scale,(x+1)*scale):
                        pixels[xx,yy] = color
    ImageDraw.Draw(image).rectangle((0,0,image.width-1,image.height-1), outline=(40,65,84), width=4)
    image.save(path)


def build():
    b = Builder()
    ground_and_roads(b)
    christmas_tree(b)

    # Five display positions under the large north pavilion.
    case_slots = [(70,26),(80,26),(90,26),(100,26),(110,26)]
    pavilion(b, 90, 24, 28, 12, "cases", case_slots)

    # Six NPC positions in two covered galleries.
    west_slots = [(24,72),(24,90),(24,108)]
    east_slots = [(156,72),(156,90),(156,108)]
    pavilion(b, 24, 90, 12, 23, "npc", west_slots)
    pavilion(b, 156, 90, 12, 23, "npc", east_slots)

    # Four detailed cottages and a warm southern lodge.
    cabin(b, 43, 43)
    cabin(b, 137, 43)
    cabin(b, 50, 148)
    cabin(b, 137, 137, dark=True, hw=8, hd=7)
    cabin(b, 90, 158, hw=12, hd=8, dark=True)

    # Frozen pond, bridge, snowy fir groves and lighting.
    frozen_pond(b)
    grove = [(17,24),(30,17),(151,18),(164,29),(18,151),(29,164),(151,163),(165,150),
             (65,16),(115,16),(65,165),(115,165),(13,65),(13,115),(168,65),(168,115),
             (62,61),(118,61),(62,119),(118,119),(34,82),(146,82),(34,98),(146,98)]
    for i,(x,z) in enumerate(grove):
        spruce_tree(b,x,z,10+(i%4)*2,3+(i%2))

    # Arrival pad and decorative timber arch; it is not an exit to survival.
    b.disk(CX,132,2,10,"minecraft:stone_bricks")
    b.disk(CX,132,3,8,"minecraft:calcite")
    b.disk(CX,132,3,5,"minecraft:packed_ice")
    b.disk(CX,132,3,2,"minecraft:sea_lantern")
    b.set(CX,4,132,"minecraft:sea_lantern")
    for x in (CX-8,CX+8):
        b.fill(x,3,146,x,12,146,"minecraft:stripped_spruce_log[axis=y]")
    b.fill(CX-8,12,146,CX+8,12,146,"minecraft:spruce_planks")
    b.fill(CX-7,13,146,CX+7,13,146,"minecraft:snow_block")
    for x in (CX-5,CX+5):
        b.set(x,10,146,"minecraft:lantern[hanging=false]")

    for angle in range(0,360,22):
        a=math.radians(angle)
        lamp(b,round(CX+34*math.cos(a)),round(CZ+34*math.sin(a)))
    for x,z in [(90,40),(90,140),(40,90),(140,90),(50,50),(130,50),(50,130),(130,130),
                (90,116),(90,148),(58,90),(122,90),(24,55),(156,55),(24,125),(156,125)]:
        lamp(b,x,z,True)
    for x,z in [(31,31),(55,31),(125,31),(149,31),(31,149),(55,149),(125,149),(149,149),
                (75,45),(105,45),(75,135),(105,135)]:
        b.disk(x,z,2,3,"minecraft:snow_block")
        b.set(x,3,z,"minecraft:azalea")
        b.set(x+1,3,z,"minecraft:flowering_azalea_leaves[persistent=true,distance=1]")

    metadata = {
        "name":"Snowpine Winter Hub",
        "minecraft_java":"1.21.4+",
        "world_folder":"Snowpine_Winter_Spawn",
        "dimensions":{"width":W,"height":H,"length":L},
        "world_spawn":{"x":90,"y":68,"z":132},
        "world_border":{"center_x":90,"center_z":90,"diameter":174},
        "case_positions":[{"x":x,"y":68,"z":z} for x,z in case_slots],
        "npc_positions":[{"x":x,"y":69,"z":z,"facing":"east" if x<90 else "west"} for x,z in west_slots+east_slots],
        "features":["large open plaza","giant decorated Christmas tree","five winter cabins and lodge","five case display points","six NPC points","two covered NPC galleries","frozen pond and bridge","spruce groves","wide icy promenades","warm lantern lighting"],
        "notes":["Vanilla blocks only","No sign spam","No exit to the ordinary survival world","NPC and case mechanics are connected separately through server plugins"],
        "palette_entries":len(b.palette),
        "non_air_blocks":sum(value != 0 for value in b.blocks),
    }
    archive = export_world(b, OUT)
    metadata["archive"] = archive.name
    (OUT/"spawn_points.json").write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    preview(b,OUT/"winter_spawn_preview.png")
    return metadata,archive


if __name__ == "__main__":
    meta, archive = build()
    print(json.dumps({**meta,"archive_bytes":archive.stat().st_size},ensure_ascii=False))
