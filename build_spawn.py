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
        self.spawn = (CX, BASE_Y + 5, 132)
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
    # A continuous snowy village square with a soft forest-and-snowbank perimeter.
    for z in range(L):
        for x in range(W):
            edge = min(x, z, W-1-x, L-1-z)
            b.set(x, 0, z, "minecraft:bedrock")
            b.set(x, 1, z, "minecraft:stone_bricks")
            top = 2 if edge >= 9 else 2 + max(0, (9-edge+2)//3)
            for y in range(2, top+1):
                b.set(x, y, z, "minecraft:snow_block")
            if edge <= 2:
                b.set(x, top+1, z, "minecraft:snow")
            elif edge <= 5 and (x+z) % 4 == 0:
                b.set(x, top+1, z, "minecraft:snow")

    # A spacious rectangular village green with a patterned stone plaza.
    for z in range(CZ-40, CZ+41):
        for x in range(CX-40, CX+41):
            dx, dz = abs(x-CX), abs(z-CZ)
            d = max(dx, dz)
            if d <= 39:
                if d in (37, 38, 39):
                    block = "minecraft:stone_bricks"
                elif d in (29, 30):
                    block = "minecraft:packed_ice"
                elif d in (27, 28):
                    block = "minecraft:polished_andesite"
                elif (x//4 + z//4) % 2 == 0:
                    block = "minecraft:calcite"
                elif (x+z) % 9 == 0:
                    block = "minecraft:smooth_quartz"
                else:
                    block = "minecraft:polished_andesite"
                b.set(x, 2, z, block)

    # Broad paved avenues connect the plaza to every part of the village.
    for end in [(CX, 13), (CX, 168), (13, CZ), (168, CZ)]:
        b.path(CX, CZ, end[0], end[1], 13, "minecraft:calcite")
        b.path(CX, CZ, end[0], end[1], 2, "minecraft:packed_ice")
    for end in [(44, 58), (136, 58), (48, 155), (136, 150), (90, 164),
                (57,72), (123,72), (57,118), (123,118), (53,122)]:
        b.path(CX, CZ, end[0], end[1], 9, "minecraft:calcite")
        b.path(CX, CZ, end[0], end[1], 1, "minecraft:blue_ice")

    # A snowflake-shaped circular garden and promenade around the giant tree.
    b.disk(CX, CZ, 2, 27, "minecraft:packed_ice", inner=25)
    b.disk(CX, CZ, 2, 24, "minecraft:polished_andesite", inner=23)
    for angle in range(0, 360, 45):
        a = math.radians(angle)
        for radius in (21, 23, 25):
            x, z = round(CX+radius*math.cos(a)), round(CZ+radius*math.sin(a))
            b.set(x, 2, z, "minecraft:sea_lantern" if radius == 23 else "minecraft:calcite")

    # Low stone edging and evenly spaced lanterns make the square boundary legible.
    for x in range(6, W-6, 8):
        for z in (5, L-6):
            b.fill(x-1, 3, z-1, x+1, 4, z+1, "minecraft:stone_bricks")
            b.set(x, 5, z, "minecraft:lantern[hanging=false]")
    for z in range(14, L-14, 8):
        for x in (5, W-6):
            b.fill(x-1, 3, z-1, x+1, 4, z+1, "minecraft:stone_bricks")
            b.set(x, 5, z, "minecraft:lantern[hanging=false]")

def cabin(b, cx, cz, hw=8, hd=7, dark=False, style="cabin"):
    """A proper timber-and-stone alpine chalet with a steep pitched roof."""
    x1, x2, z1, z2 = cx-hw, cx+hw, cz-hd, cz+hd
    wall = "minecraft:dark_oak_planks" if dark else "minecraft:spruce_planks"
    roof = "minecraft:dark_oak_planks" if dark else "minecraft:spruce_planks"
    trim = "minecraft:stripped_spruce_log[axis=y]"
    b.fill(x1-1, 2, z1-1, x2+1, 2, z2+1, "minecraft:stone_bricks")
    b.fill(x1, 3, z1, x2, 3, z2, "minecraft:spruce_planks")
    b.fill(x1, 4, z1, x2, 9, z2, wall)

    # Heavy timber frame, stone corners and a contrasting base course.
    for x in (x1, cx, x2):
        for z in (z1, z2):
            b.fill(x, 4, z, x, 10, z, trim)
    for z in (z1, z2):
        b.fill(x1, 4, z, x1, 5, z, "minecraft:stone_bricks")
        b.fill(x2, 4, z, x2, 5, z, "minecraft:stone_bricks")
    for x in (x1, x2):
        b.fill(x, 4, z1, x, 4, z2, "minecraft:stone_bricks")

    # Large divided windows with timber mullions and shutters.
    for z in (z1, z2):
        for wx in (cx-5, cx+5):
            for yy in (6, 7, 8):
                b.set(wx, yy, z, "minecraft:light_blue_stained_glass")
            b.set(wx-1, 7, z, "minecraft:spruce_trapdoor")
            b.set(wx+1, 7, z, "minecraft:spruce_trapdoor")
            b.set(wx, 5, z, "minecraft:spruce_slab[type=top,waterlogged=false]")
            b.set(wx, 9, z, "minecraft:spruce_slab[type=bottom,waterlogged=false]")
    for x in (x1, x2):
        for wz in (cz-3, cz+3):
            for yy in (6, 7, 8):
                b.set(x, yy, wz, "minecraft:light_blue_stained_glass")
            b.set(x, 7, wz-1, "minecraft:spruce_trapdoor")
            b.set(x, 7, wz+1, "minecraft:spruce_trapdoor")

    # Recessed entrance, double-height door, deep porch and hanging lights.
    b.fill(cx-1, 4, z2, cx+1, 7, z2, "minecraft:air")
    b.set(cx, 4, z2, "minecraft:spruce_door[facing=south,half=lower,hinge=left,open=false,powered=false]")
    b.set(cx, 5, z2, "minecraft:spruce_door[facing=south,half=upper,hinge=left,open=false,powered=false]")
    b.fill(cx-4, 8, z2+1, cx+4, 8, z2+3, "minecraft:spruce_planks")
    b.fill(cx-4, 8, z2+1, cx+4, 8, z2+1, "minecraft:spruce_slab[type=top,waterlogged=false]")
    for px in (cx-4, cx+4):
        b.fill(px, 4, z2+2, px, 8, z2+2, "minecraft:spruce_fence")
        b.set(px, 9, z2+2, "minecraft:lantern[hanging=false]")
    b.fill(cx-3, 2, z2+1, cx+3, 2, z2+5, "minecraft:stone_brick_slab[type=top,waterlogged=false]")
    b.fill(cx-2, 3, z2+4, cx+2, 3, z2+4, "minecraft:spruce_planks")
    b.set(cx-2, 4, z2+3, "minecraft:flower_pot")
    b.set(cx+2, 4, z2+3, "minecraft:flower_pot")

    # Triangular gable walls on both ends.
    for rise in range(hw):
        left, right = cx-hw+rise, cx+hw-rise
        for x in range(left, right+1):
            b.set(x, 10+rise, z1, wall)
            b.set(x, 10+rise, z2, wall)
        if rise in (1, 3, 5):
            b.set(cx, 10+rise, z1, "minecraft:light_blue_stained_glass")
            b.set(cx, 10+rise, z2, "minecraft:light_blue_stained_glass")

    # Real gabled roof: each side climbs toward a continuous ridge.
    for rise in range(hw+1):
        left_x = cx-hw-1+rise
        right_x = cx+hw+1-rise
        roof_y = 10+rise
        for z in range(z1-2, z2+3):
            b.set(left_x, roof_y, z, roof)
            b.set(right_x, roof_y, z, roof)
            if rise in (0, 2, 4, 6):
                b.set(left_x, roof_y+1, z, "minecraft:snow")
                b.set(right_x, roof_y+1, z, "minecraft:snow")
        # Eave fascia and occasional exposed rafter ends.
        b.set(left_x, roof_y, z1-2, "minecraft:spruce_stairs[facing=east,half=bottom,shape=straight,waterlogged=false]")
        b.set(right_x, roof_y, z2+2, "minecraft:spruce_stairs[facing=west,half=bottom,shape=straight,waterlogged=false]")
    b.fill(cx-1, 11+hw, z1-2, cx+1, 11+hw, z2+2, "minecraft:dark_oak_log[axis=z]")
    # Dormer windows break up the roof silhouette.
    for dx in (-5, 5):
        b.fill(cx+dx-2, 13, z2+1, cx+dx+2, 16, z2+2, wall)
        b.fill(cx+dx-1, 14, z2+2, cx+dx+1, 15, z2+2, "minecraft:light_blue_stained_glass")
        b.fill(cx+dx-2, 16, z2, cx+dx+2, 16, z2+3, roof)
        b.set(cx+dx, 17, z2+1, "minecraft:snow_block")

    # Tall brick chimney with a lit hearth, stacked firewood and flower boxes.
    chx, chz = cx+hw-3, cz-hd+3
    b.fill(chx, 12, chz, chx+1, 18, chz+1, "minecraft:bricks")
    b.fill(chx, 19, chz, chx+1, 19, chz+1, "minecraft:campfire[lit=true,signal_fire=false,waterlogged=false,facing=north]")
    b.fill(cx-hw+2, 4, cz-hd+2, cx-hw+4, 4, cz-hd+2, "minecraft:bricks")
    b.set(cx-hw+3, 4, cz-hd+3, "minecraft:campfire[lit=true,signal_fire=false,waterlogged=false,facing=north]")
    for wx in (cx-5, cx+5):
        b.fill(wx-1, 4, z2+1, wx+1, 4, z2+1, "minecraft:oak_slab[type=top,waterlogged=false]")
        b.set(wx, 5, z2+1, "minecraft:flower_pot")
    # Side woodpile and small lantern posts.
    b.fill(x1-2, 3, cz-2, x1-2, 4, cz+2, "minecraft:spruce_log[axis=x]")
    b.set(x1-2, 5, cz, "minecraft:lantern[hanging=false]")
    b.set(x2+1, 5, cz-2, "minecraft:lantern[hanging=false]")

    # Individual identity for each building: awnings, balconies and flower boxes.
    if style == "inn":
        for dx, wool in [(-4, "minecraft:green_wool"), (-3, "minecraft:white_wool"),
                         (3, "minecraft:white_wool"), (4, "minecraft:green_wool")]:
            b.set(cx+dx, 9, z2+1, wool)
        b.fill(cx-5, 9, z2+2, cx+5, 9, z2+2, "minecraft:spruce_slab[type=top,waterlogged=false]")
        b.fill(cx-5, 10, z2+2, cx+5, 10, z2+2, "minecraft:snow")
        for dx in (-6, 6):
            b.fill(cx+dx, 4, z2+3, cx+dx, 7, z2+3, "minecraft:spruce_fence")
    elif style == "bakery":
        for dx in range(-5, 6):
            block = "minecraft:red_wool" if (dx+5)//2 % 2 == 0 else "minecraft:white_wool"
            b.set(cx+dx, 9, z2+1, block)
        b.fill(cx-5, 10, z2+1, cx+5, 10, z2+1, "minecraft:snow")
        for dx in (-6, 6):
            b.set(cx+dx, 8, z2+2, "minecraft:lantern[hanging=false]")
        for dx in (-5, 5):
            b.set(cx+dx, 5, z2+1, "minecraft:barrel[facing=up,open=false]")
    elif style == "lodge":
        b.fill(cx-hw+2, 9, z2+1, cx+hw-2, 9, z2+3, "minecraft:dark_oak_planks")
        for dx in range(-hw+2, hw-1, 2):
            b.fill(cx+dx, 10, z2+3, cx+dx, 11, z2+3, "minecraft:dark_oak_fence")
        b.fill(cx-hw+1, 12, z2+1, cx+hw-1, 12, z2+1, "minecraft:spruce_slab[type=top,waterlogged=false]")
        for dx in (-8, 8):
            b.set(cx+dx, 13, z2+2, "minecraft:lantern[hanging=false]")
    else:
        for dx in (-5, 5):
            b.set(cx+dx, 4, z2+2, "minecraft:flower_pot")


def pavilion(b, cx, cz, hw, hd, kind, slots):
    """Covered timber market hall with trussed roof, arches and finished bases."""
    x1, x2, z1, z2 = cx-hw, cx+hw, cz-hd, cz+hd
    b.fill(x1-2, 2, z1-2, x2+2, 2, z2+2, "minecraft:stone_bricks")
    b.fill(x1, 3, z1, x2, 3, z2, "minecraft:polished_andesite")
    b.fill(x1+2, 3, z1+2, x2-2, 3, z2-2, "minecraft:calcite")

    # Tall, evenly spaced timber columns with stone plinths.
    for x in range(x1, x2+1, 6):
        for z in (z1, z2):
            b.fill(x-1, 3, z-1, x+1, 3, z+1, "minecraft:stone_bricks")
            b.fill(x, 4, z, x, 11, z, "minecraft:stripped_spruce_log[axis=y]")
            b.set(x, 12, z, "minecraft:lantern[hanging=false]")
    for z in range(z1+6, z2, 6):
        for x in (x1, x2):
            b.fill(x, 4, z, x, 11, z, "minecraft:stripped_spruce_log[axis=y]")
            b.set(x, 12, z, "minecraft:lantern[hanging=false]")

    # Heavy perimeter beams and decorative cross-bracing.
    b.fill(x1, 10, z1, x2, 10, z1, "minecraft:dark_oak_log[axis=x]")
    b.fill(x1, 10, z2, x2, 10, z2, "minecraft:dark_oak_log[axis=x]")
    for z in (z1, z2):
        for x in range(x1+2, x2-1, 6):
            b.set(x, 9, z, "minecraft:spruce_stairs[facing=north,half=bottom,shape=straight,waterlogged=false]")
    for x in (x1, x2):
        b.fill(x, 10, z1, x, 10, z2, "minecraft:dark_oak_log[axis=z]")

    # Gabled roof pitched across the shorter span, with white snow seams.
    if hw >= hd:
        for rise in range(hd+1):
            y = 11 + rise
            zfront, zback = cz-hd-1+rise, cz+hd+1-rise
            b.fill(x1-2, y, zfront, x2+2, y, zfront, "minecraft:spruce_planks")
            b.fill(x1-2, y, zback, x2+2, y, zback, "minecraft:spruce_planks")
            if rise in (0, 3, 6, 9):
                b.fill(x1-2, y+1, zfront, x2+2, y+1, zfront, "minecraft:snow")
                b.fill(x1-2, y+1, zback, x2+2, y+1, zback, "minecraft:snow")
        b.fill(x1-2, 11+hd, cz-1, x2+2, 11+hd, cz+1, "minecraft:dark_oak_log[axis=x]")
    else:
        for rise in range(hw+1):
            y = 11 + rise
            xleft, xright = cx-hw-1+rise, cx+hw+1-rise
            b.fill(xleft, y, z1-2, xleft, y, z2+2, "minecraft:spruce_planks")
            b.fill(xright, y, z1-2, xright, y, z2+2, "minecraft:spruce_planks")
            if rise in (0, 3, 6, 9):
                b.fill(xleft, y+1, z1-2, xleft, y+1, z2+2, "minecraft:snow")
                b.fill(xright, y+1, z1-2, xright, y+1, z2+2, "minecraft:snow")
        b.fill(cx-1, 11+hw, z1-2, cx+1, 11+hw, z2+2, "minecraft:dark_oak_log[axis=z]")

    # Recessed service stands under a warm lantern canopy.
    if kind == "cases":
        for sx, sz in slots:
            b.fill(sx-3, 3, sz-3, sx+3, 3, sz+3, "minecraft:stone_bricks")
            b.fill(sx-2, 4, sz-2, sx+2, 4, sz+2, "minecraft:dark_oak_planks")
            b.fill(sx-1, 5, sz-1, sx+1, 5, sz+1, "minecraft:polished_blackstone")
            b.set(sx, 6, sz, "minecraft:amethyst_block")
            b.set(sx, 7, sz, "minecraft:sea_lantern")
            for dx in (-2, 2):
                b.set(sx+dx, 5, sz, "minecraft:lantern[hanging=false]")
    else:
        for sx, sz in slots:
            b.disk(sx, sz, 3, 4, "minecraft:stone_bricks")
            b.disk(sx, sz, 4, 3, "minecraft:calcite")
            b.set(sx, 4, sz, "minecraft:gold_block")
            b.fill(sx-3, 3, sz-7, sx+3, 4, sz-6, "minecraft:spruce_planks")
            b.set(sx, 5, sz-6, "minecraft:lantern[hanging=false]")
    # Open arched entrances, twin stairways, and a continuous bench along the back.
    for side_z in (z1, z2):
        for x in (cx-4, cx+4):
            b.fill(x, 4, side_z, x, 8, side_z, "minecraft:spruce_fence")
            b.set(x, 9, side_z, "minecraft:lantern[hanging=false]")
    b.fill(cx-hw+3, 4, z1+2, cx+hw-3, 4, z1+2, "minecraft:spruce_slab[type=top,waterlogged=false]")
    for sx in (cx-hw//2, cx+hw//2):
        b.fill(sx-1, 3, z2+2, sx+1, 3, z2+4, "minecraft:stone_brick_stairs[facing=north,half=bottom,shape=straight,waterlogged=false]")


def npc_booth(b, cx, cz, side="west"):
    """Compact, separate NPC chalet booth facing the middle of the hub."""
    x1, x2, z1, z2 = cx-6, cx+6, cz-5, cz+5
    b.fill(x1-1, 2, z1-1, x2+1, 2, z2+1, "minecraft:stone_bricks")
    b.fill(x1, 3, z1, x2, 3, z2, "minecraft:calcite")
    back_x = x1 if side == "west" else x2
    b.fill(back_x, 4, z1, back_x, 9, z2, "minecraft:dark_oak_planks")
    for z in (z1, z2):
        for x in (x1, x2):
            b.fill(x, 4, z, x, 10, z, "minecraft:stripped_spruce_log[axis=y]")
    for z in (cz-3, cz+3):
        for y in (6,7,8):
            b.set(back_x, y, z, "minecraft:light_blue_stained_glass")
    # Open front, counter, and decorative niche behind the NPC.
    front_x = x2 if side == "west" else x1
    counter_x = front_x-1 if side == "west" else front_x+1
    b.fill(counter_x, 4, cz-3, counter_x, 5, cz+3, "minecraft:spruce_planks")
    b.set(counter_x, 6, cz, "minecraft:lantern[hanging=false]")
    stand_x = cx+3 if side == "west" else cx-3
    b.disk(stand_x, cz, 3, 3, "minecraft:stone_bricks")
    b.disk(stand_x, cz, 4, 2, "minecraft:snow_block")
    b.set(stand_x, 4, cz, "minecraft:gold_block")
    # Steep snow-capped gable roof, with its ridge running north-south.
    for rise in range(7):
        left_x, right_x = cx-7+rise, cx+7-rise
        y = 10+rise
        for z in range(z1-1, z2+2):
            b.set(left_x, y, z, "minecraft:spruce_planks")
            b.set(right_x, y, z, "minecraft:spruce_planks")
            if rise in (0,2,4,6):
                b.set(left_x, y+1, z, "minecraft:snow")
                b.set(right_x, y+1, z, "minecraft:snow")
    b.fill(cx-1, 17, z1-1, cx+1, 17, z2+1, "minecraft:dark_oak_log[axis=z]")
    # Twin hanging lanterns and festive side columns.
    for z in (z1-1, z2+1):
        for x in (x1, x2):
            b.set(x, 9, z, "minecraft:lantern[hanging=false]")
    for x in (x1, x2):
        b.fill(x, 4, cz-1, x, 6, cz+1, "minecraft:spruce_fence")
    # A small awning points inward, toward the plaza.
    if side == "west":
        b.fill(x2, 8, cz-3, x2+3, 8, cz+3, "minecraft:spruce_planks")
        b.fill(x2+1, 9, cz-3, x2+3, 9, cz+3, "minecraft:snow")
    else:
        b.fill(x1-3, 8, cz-3, x1, 8, cz+3, "minecraft:spruce_planks")
        b.fill(x1-3, 9, cz-3, x1-1, 9, cz+3, "minecraft:snow")


def gift_piles(b):
    """Colorful present stacks around the foot of the central Christmas tree."""
    presents = [
        (-21,-5,"minecraft:red_wool"),(-18,10,"minecraft:green_wool"),
        (-12,-20,"minecraft:blue_wool"),(-4,-22,"minecraft:yellow_wool"),
        (7,-21,"minecraft:red_wool"),(18,-12,"minecraft:green_wool"),
        (21,5,"minecraft:blue_wool"),(15,18,"minecraft:yellow_wool"),
        (3,22,"minecraft:red_wool"),(-11,18,"minecraft:green_wool"),
        (-22,3,"minecraft:blue_wool"),(11,-15,"minecraft:yellow_wool")
    ]
    for i,(dx,dz,color) in enumerate(presents):
        x,z=CX+dx,CZ+dz
        b.fill(x-1,4,z-1,x+1,5,z+1,color)
        b.fill(x,4,z-2,x,6,z+2,"minecraft:snow_block")
        b.fill(x-2,4,z,x+2,4,z,"minecraft:snow_block")
        b.set(x,6,z,"minecraft:lantern[hanging=false]" if i%3==0 else "minecraft:gold_block")


def music_stage(b, cx=90, cz=54):
    """Small open-air performance stage with a timber canopy and winter garlands."""
    b.fill(cx-11,2,cz-6,cx+11,2,cz+6,"minecraft:stone_bricks")
    b.fill(cx-10,3,cz-5,cx+10,3,cz+5,"minecraft:dark_oak_planks")
    b.fill(cx-8,4,cz-4,cx+8,4,cz+4,"minecraft:spruce_planks")
    # Back wall with a snowflake motif and colored side banners.
    b.fill(cx-8,4,cz-5,cx+8,9,cz-5,"minecraft:spruce_planks")
    b.fill(cx-5,6,cz-5,cx+5,8,cz-5,"minecraft:light_blue_stained_glass")
    for x in (cx-9,cx+9):
        b.fill(x,4,cz-4,x,12,cz-4,"minecraft:stripped_spruce_log[axis=y]")
        b.fill(x,4,cz+4,x,12,cz+4,"minecraft:stripped_spruce_log[axis=y]")
        b.set(x,13,cz-4,"minecraft:lantern[hanging=false]")
        b.set(x,13,cz+4,"minecraft:lantern[hanging=false]")
    b.fill(cx-10,12,cz-5,cx+10,12,cz+5,"minecraft:dark_oak_planks")
    b.fill(cx-9,13,cz-4,cx+9,13,cz+4,"minecraft:spruce_planks")
    b.fill(cx-8,14,cz-3,cx+8,14,cz+3,"minecraft:snow_block")
    for x in range(cx-8,cx+9,4):
        b.set(x,11,cz+5,"minecraft:red_wool" if x%2==0 else "minecraft:green_wool")
    # Three broad steps toward the main square.
    b.fill(cx-7,3,cz+6,cx+7,3,cz+8,"minecraft:stone_brick_stairs[facing=north,half=bottom,shape=straight,waterlogged=false]")
    b.fill(cx-5,2,cz+9,cx+5,2,cz+10,"minecraft:spruce_slab[type=top,waterlogged=false]")


def garland(b, x1, z1, x2, z2, y=15):
    """Lighted overhead garland across a path; blocks remain above player height."""
    dx, dz = x2-x1, z2-z1
    steps = max(abs(dx), abs(dz), 1)
    for i in range(steps+1):
        x = round(x1 + dx*i/steps)
        z = round(z1 + dz*i/steps)
        if i % 2 == 0:
            b.set(x, y, z, "minecraft:glowstone")
        else:
            b.set(x, y, z, "minecraft:chain")


def market_stall(b, cx, cz, palette_index=0):
    """Compact festive kiosk with striped canopy, counter and warm lighting."""
    colors = [
        ("minecraft:red_wool", "minecraft:white_wool"),
        ("minecraft:green_wool", "minecraft:white_wool"),
        ("minecraft:blue_wool", "minecraft:yellow_wool"),
        ("minecraft:dark_oak_planks", "minecraft:orange_wool"),
    ]
    awning_a, awning_b = colors[palette_index % len(colors)]
    x1, x2, z1, z2 = cx-5, cx+5, cz-4, cz+4
    b.fill(x1-1, 2, z1-1, x2+1, 2, z2+1, "minecraft:stone_bricks")
    b.fill(x1, 3, z1, x2, 3, z2, "minecraft:spruce_planks")
    for x in (x1, x2):
        for z in (z1, z2):
            b.fill(x, 4, z, x, 9, z, "minecraft:stripped_spruce_log[axis=y]")
    for x in range(x1, x2+1):
        block = awning_a if ((x-x1)//2) % 2 == 0 else awning_b
        b.fill(x, 9, z1, x, 9, z2, block)
        b.set(x, 10, z1, "minecraft:snow")
        b.set(x, 10, z2, "minecraft:snow")
    b.fill(x1, 8, z1, x2, 8, z1, "minecraft:spruce_slab[type=top,waterlogged=false]")
    b.fill(x1, 8, z2, x2, 8, z2, "minecraft:spruce_slab[type=top,waterlogged=false]")
    b.fill(cx-4, 4, cz+1, cx+4, 5, cz+1, "minecraft:dark_oak_planks")
    for x in (cx-3, cx+3):
        b.set(x, 4, cz-2, "minecraft:barrel[facing=up,open=false]")
        b.set(x, 10, cz+2, "minecraft:lantern[hanging=false]")
    b.set(cx, 4, cz-2, "minecraft:campfire[lit=true,signal_fire=false,waterlogged=false,facing=north]")
    b.fill(cx-2, 4, cz+3, cx+2, 4, cz+3, "minecraft:spruce_slab[type=top,waterlogged=false]")
    b.set(cx-4, 4, cz-4, "minecraft:flower_pot")
    b.set(cx+4, 4, cz-4, "minecraft:flower_pot")


def bench(b, x, z, facing="north"):
    stair = f"minecraft:spruce_stairs[facing={facing},half=bottom,shape=straight,waterlogged=false]"
    b.set(x-1, 3, z, stair)
    b.set(x, 3, z, "minecraft:spruce_slab[type=top,waterlogged=false]")
    b.set(x+1, 3, z, stair)
    for dx in (-1, 1):
        b.fill(x+dx, 2, z, x+dx, 2, z, "minecraft:stone_bricks")
    b.set(x, 4, z, "minecraft:lantern[hanging=false]")


def planter(b, x, z, radius=4, variant=0):
    b.disk(x, z, 2, radius+1, "minecraft:stone_bricks", inner=radius)
    b.disk(x, z, 3, radius, "minecraft:snow_block")
    if variant % 3 == 0:
        spruce_tree(b, x, z, 7, 2)
    else:
        for dx, dz in [(-2,0),(2,0),(0,-2),(0,2),(-1,-1),(1,1)]:
            b.set(x+dx, 4, z+dz, "minecraft:flowering_azalea_leaves[persistent=true,distance=1]")
        b.set(x, 4, z, "minecraft:lantern[hanging=false]")


def ice_sculpture(b, x, z, kind="snow_golem"):
    # Decorative faceted sculpture on a stepped blue-ice pedestal.
    b.disk(x, z, 2, 5, "minecraft:packed_ice")
    b.disk(x, z, 3, 3, "minecraft:polished_andesite")
    if kind == "snow_golem":
        b.fill(x-2, 4, z-2, x+2, 6, z+2, "minecraft:snow_block")
        b.fill(x-1, 7, z-1, x+1, 9, z+1, "minecraft:snow_block")
        b.set(x-1, 8, z-2, "minecraft:coal_block")
        b.set(x+1, 8, z-2, "minecraft:coal_block")
        b.set(x, 7, z-2, "minecraft:carved_pumpkin")
        b.fill(x-4, 7, z, x-3, 7, z, "minecraft:birch_fence")
        b.fill(x+3, 7, z, x+4, 7, z, "minecraft:birch_fence")
    else:
        b.fill(x-3, 4, z-2, x+3, 6, z+2, "minecraft:packed_ice")
        b.fill(x-2, 7, z-1, x+2, 8, z+1, "minecraft:blue_ice")
        b.set(x-1, 7, z-2, "minecraft:sea_lantern")
        b.set(x+1, 7, z-2, "minecraft:sea_lantern")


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


def spruce_tree(b, cx, cz, height=13, radius=4, base_y=2):
    b.fill(cx, base_y, cz, cx, base_y+height, cz, "minecraft:spruce_log[axis=y]")
    for layer in range(2, height+1, 2):
        r = max(1, radius-layer//3)
        for z in range(cz-r, cz+r+1):
            for x in range(cx-r, cx+r+1):
                if abs(x-cx)+abs(z-cz) <= r+1:
                    b.set(x, base_y+layer, z, "minecraft:spruce_leaves[persistent=true,distance=1]")
                    if (x+z+layer) % 9 == 0:
                        b.set(x, base_y+layer+1, z, "minecraft:snow")


def ridge_height(cx, cz, rx, rz, peak, x, z):
    nx = (x-cx)/rx
    nz = (z-cz)/rz
    radius = math.sqrt(nx*nx + nz*nz)
    if radius >= 1:
        return 2
    # Uneven summit and shoulders create a natural, asymmetrical mountain profile.
    variation = 0.10*math.sin(x*0.7) + 0.07*math.cos(z*0.55) + 0.05*math.sin((x+z)*0.31)
    profile = max(0.0, 1.0-radius+variation)
    return 2 + max(1, int(peak * (profile ** 0.72)))


def snowy_ridge(b, cx, cz, rx=12, rz=13, peak=13, seed=0):
    """Raise a natural snowy hill with stone shoulders, exposed cliff ribs and snow cap."""
    x0, x1 = max(1,cx-rx-1), min(W-2,cx+rx+1)
    z0, z1 = max(1,cz-rz-1), min(L-2,cz+rz+1)
    for z in range(z0,z1+1):
        for x in range(x0,x1+1):
            top = ridge_height(cx,cz,rx,rz,peak,x,z)
            if top <= 2:
                continue
            nx = (x-cx)/rx
            nz = (z-cz)/rz
            radius = math.sqrt(nx*nx+nz*nz)
            # Fill the hill, rather than placing a floating mound on the snow.
            for y in range(3,top):
                if y < top-3:
                    block = "minecraft:stone"
                elif y < top-1:
                    block = "minecraft:packed_mud" if (x+z+seed)%7 else "minecraft:andesite"
                else:
                    block = "minecraft:dirt"
                if y in (top-4, top-3) and (x*5+z*3+seed)%11 == 0:
                    block = "minecraft:andesite"
                b.set(x,y,z,block)
            cap = "minecraft:snow_block"
            if radius > .72 and (x+z+seed)%5 == 0:
                cap = "minecraft:stone"
            elif (x*7+z*11+seed)%13 == 0:
                cap = "minecraft:powder_snow"
            b.set(x,top,z,cap)
            if (x+z+seed)%4 == 0:
                b.set(x,top+1,z,"minecraft:snow")

    # Exposed, jagged stone shelves around the middle slope.
    for angle in range(0,360,18):
        a=math.radians(angle)
        for band in (0.66,0.82):
            x=round(cx+rx*band*math.cos(a))
            z=round(cz+rz*band*math.sin(a))
            y=ridge_height(cx,cz,rx,rz,peak,x,z)
            if (int(angle)+seed)%3:
                b.fill(x-1,y-1,z-1,x+1,y,z+1,"minecraft:stone")
                b.set(x,y+1,z,"minecraft:snow_block")

    # Summit spruce trees stand on top of the hill rather than inside it.
    summit_y = ridge_height(cx,cz,rx,rz,peak,cx,cz)
    spruce_tree(b,cx-3,cz+2,height=10,radius=3,base_y=summit_y)
    spruce_tree(b,cx+4,cz-3,height=8,radius=3,base_y=summit_y-1)
    for dx,dz in [(-7,0),(7,1),(0,-7),(0,7)]:
        x,z=cx+dx,cz+dz
        y=ridge_height(cx,cz,rx,rz,peak,x,z)
        if y>3:
            b.set(x,y+1,z,"minecraft:spruce_leaves[persistent=true,distance=1]")
            b.set(x+1,y+1,z,"minecraft:snow")


def hilltop_lookout(b, cx, cz, base_y, rx, rz, peak):
    """A small timber lookout deck anchored into the summit slope."""
    for x in range(cx-4,cx+5):
        for z in range(cz-4,cz+5):
            ground = ridge_height(cx,cz,rx,rz,peak,x,z)
            if x in (cx-4,cx+4) or z in (cz-4,cz+4):
                b.fill(x,ground+1,z,x,base_y,z,"minecraft:stone_bricks")
    b.fill(cx-5,base_y,cz-5,cx+5,base_y,cz+5,"minecraft:stone_bricks")
    for x in (cx-4,cx+4):
        for z in (cz-4,cz+4):
            b.fill(x,base_y+1,z,x,base_y+5,z,"minecraft:spruce_fence")
            b.set(x,base_y+6,z,"minecraft:lantern[hanging=false]")
    b.fill(cx-4,base_y+4,cz-4,cx+4,base_y+4,cz+4,"minecraft:spruce_planks")
    b.fill(cx-3,base_y+5,cz-3,cx+3,base_y+5,cz+3,"minecraft:spruce_planks")
    b.fill(cx-2,base_y+6,cz-2,cx+2,base_y+6,cz+2,"minecraft:snow_block")
    b.set(cx,base_y+7,cz,"minecraft:lantern[hanging=false]")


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
        "minecraft:snow": (246,250,252), "minecraft:red_wool": (174,58,66),
        "minecraft:white_wool": (247,245,232), "minecraft:green_wool": (45,113,78),
        "minecraft:blue_wool": (65,123,180), "minecraft:yellow_wool": (235,194,71),
        "minecraft:lantern[hanging=false]": (247,178,71), "minecraft:amethyst_block": (155,104,181),
        "minecraft:dark_oak_log[axis=x]": (70,45,33), "minecraft:flowering_azalea_leaves[persistent=true,distance=1]": (61,123,86),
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


def clock_tower(b, cx=116, cz=49):
    """Tall alpine clock tower with open belfry and snow-loaded spire."""
    b.fill(cx-5,2,cz-5,cx+5,2,cz+5,"minecraft:stone_bricks")
    b.fill(cx-4,3,cz-4,cx+4,18,cz+4,"minecraft:spruce_planks")
    for x in (cx-4,cx+4):
        for z in (cz-4,cz+4):
            b.fill(x,3,z,x,20,z,"minecraft:stripped_spruce_log[axis=y]")
    # Stone belt courses and four clock faces.
    for y in (6,12,18):
        b.fill(cx-5,y,cz-5,cx+5,y,cz-5,"minecraft:stone_bricks")
        b.fill(cx-5,y,cz+5,cx+5,y,cz+5,"minecraft:stone_bricks")
    for y in (8,9,10):
        b.set(cx, y, cz-5, "minecraft:light_blue_stained_glass")
        b.set(cx, y, cz+5, "minecraft:light_blue_stained_glass")
    for z in (cz-5,cz+5):
        b.fill(cx-2,14,z,cx+2,17,z,"minecraft:quartz_block")
        b.set(cx,15,z,"minecraft:gold_block")
        b.set(cx,16,z,"minecraft:gold_block")
    # Open belfry, beams and hanging bell.
    b.fill(cx-4,19,cz-4,cx+4,19,cz+4,"minecraft:dark_oak_planks")
    for x in (cx-3,cx+3):
        for z in (cz-3,cz+3):
            b.fill(x,20,z,x,24,z,"minecraft:spruce_fence")
    b.fill(cx-4,24,cz-4,cx+4,24,cz+4,"minecraft:dark_oak_log[axis=x]")
    b.set(cx,22,cz,"minecraft:bell[attachment=ceiling,facing=north,powered=false]")
    # Four-sided tapered roof and a lantern spire.
    for rise in range(6):
        r=4-rise
        y=25+rise
        b.fill(cx-r,y,cz-r,cx+r,y,cz+r,"minecraft:spruce_planks")
        if rise in (0,2,4):
            b.fill(cx-r,y+1,cz-r,cx+r,y+1,cz-r,"minecraft:snow")
            b.fill(cx-r,y+1,cz+r,cx+r,y+1,cz+r,"minecraft:snow")
    b.fill(cx-1,31,cz-1,cx+1,34,cz+1,"minecraft:dark_oak_fence")
    b.set(cx,35,cz,"minecraft:lantern[hanging=false]")
    for dx,dz in [(-6,0),(6,0),(0,-6),(0,6)]:
        b.fill(cx+dx,4,cz+dz,cx+dx,7,cz+dz,"minecraft:spruce_fence")
        b.set(cx+dx,8,cz+dz,"minecraft:lantern[hanging=false]")


def sleigh_display(b, cx=74, cz=132):
    """Decorative red winter sleigh with gift cargo and lantern runners."""
    b.fill(cx-8,2,cz-4,cx+8,2,cz+4,"minecraft:stone_bricks")
    b.fill(cx-7,3,cz-3,cx+7,3,cz+3,"minecraft:snow_block")
    # Curved sleigh runners and raised red body.
    for x in (cx-5,cx+5):
        b.fill(x,3,cz-4,x,4,cz+4,"minecraft:dark_oak_fence")
        b.set(x,5,cz-4,"minecraft:gold_block")
        b.set(x,5,cz+4,"minecraft:gold_block")
    b.fill(cx-4,4,cz-2,cx+4,5,cz+2,"minecraft:red_wool")
    b.fill(cx-3,6,cz-2,cx+3,6,cz+2,"minecraft:dark_oak_planks")
    b.fill(cx-2,7,cz-1,cx+2,7,cz+1,"minecraft:red_wool")
    # Gift boxes in contrasting colours.
    for dx,dz,color in [(-2,-1,"minecraft:green_wool"),(1,-1,"minecraft:yellow_wool"),
                        (-1,1,"minecraft:blue_wool"),(2,1,"minecraft:white_wool")]:
        b.fill(cx+dx-1,7,cz+dz-1,cx+dx+1,8,cz+dz+1,color)
        b.set(cx+dx,9,cz+dz,"minecraft:gold_block")
    # Front shaft, reins and warm lights.
    b.fill(cx-1,4,cz-7,cx+1,4,cz-4,"minecraft:dark_oak_fence")
    for x in (cx-7,cx+7):
        b.fill(x,4,cz-2,x,7,cz-2,"minecraft:spruce_fence")
        b.set(x,8,cz-2,"minecraft:lantern[hanging=false]")



def preview_iso(b, path):
    """Render a lightweight isometric voxel preview to show building height."""
    from PIL import Image, ImageDraw

    tile_w, tile_h, vertical = 4, 2, 2.7
    margin = 96
    width = int((W+L)*tile_w/2 + margin*2)
    height = int((W+L)*tile_h/2 + H*vertical + margin*2)
    image = Image.new("RGB", (width, height), (191, 220, 239))
    draw = ImageDraw.Draw(image)

    colors = {
        "minecraft:bedrock": (70,70,76),
        "minecraft:stone_bricks": (101,111,118),
        "minecraft:polished_andesite": (132,146,155),
        "minecraft:calcite": (220,230,232),
        "minecraft:smooth_quartz": (236,236,230),
        "minecraft:snow_block": (244,249,252),
        "minecraft:snow": (251,253,255),
        "minecraft:ice": (161,214,234),
        "minecraft:packed_ice": (111,178,211),
        "minecraft:blue_ice": (68,139,194),
        "minecraft:spruce_planks": (116,83,56),
        "minecraft:dark_oak_planks": (76,51,36),
        "minecraft:stripped_spruce_log[axis=y]": (171,126,79),
        "minecraft:dark_oak_log[axis=x]": (67,44,31),
        "minecraft:spruce_leaves[persistent=true,distance=1]": (30,93,67),
        "minecraft:light_blue_stained_glass": (120,197,225),
        "minecraft:lantern[hanging=false]": (248,181,70),
        "minecraft:sea_lantern": (192,230,219),
        "minecraft:red_wool": (174,58,66),
        "minecraft:green_wool": (45,113,78),
        "minecraft:white_wool": (247,245,232),
        "minecraft:blue_wool": (65,123,180),
        "minecraft:yellow_wool": (235,194,71),
        "minecraft:bricks": (143,78,62),
        "minecraft:amethyst_block": (155,104,181),
        "minecraft:gold_block": (235,190,67),
        "minecraft:dark_oak_log[axis=x]": (66,43,32),
    }
    reverse = {idx: state for state, idx in b.palette.items()}
    heights = [[0 for _ in range(L)] for _ in range(W)]
    tops = [["minecraft:air" for _ in range(L)] for _ in range(W)]
    max_y = 0

    for x in range(W):
        for z in range(L):
            for y in range(H-1, -1, -1):
                idx = b.get(x,y,z)
                if idx:
                    heights[x][z] = y
                    tops[x][z] = reverse[idx]
                    max_y = max(max_y, y)
                    break

    offset_x = width/2
    offset_y = margin + max_y*vertical
    def shade(rgb, factor):
        return tuple(max(0,min(255,int(c*factor))) for c in rgb)

    cells = [(x+z,x,z) for x in range(W) for z in range(L)]
    cells.sort()
    for _,x,z in cells:
        y = heights[x][z]
        state = tops[x][z]
        if state == "minecraft:air":
            continue
        sx = offset_x + (x-z)*tile_w/2
        sy = offset_y + (x+z)*tile_h/2 - y*vertical
        top = (sx,sy)
        left = (sx-tile_w/2,sy+tile_h/2)
        bottom = (sx,sy+tile_h)
        right = (sx+tile_w/2,sy+tile_h/2)
        color = colors.get(state,(165,178,187))

        # Exposed right/east face.
        nh = heights[x+1][z] if x+1 < W else 0
        diff = max(0,y-nh)
        if diff:
            drop = diff*vertical
            draw.polygon([right,bottom,(bottom[0],bottom[1]+drop),(right[0],right[1]+drop)],
                         fill=shade(color,0.70))
        # Exposed left/south face.
        nh = heights[x][z+1] if z+1 < L else 0
        diff = max(0,y-nh)
        if diff:
            drop = diff*vertical
            draw.polygon([bottom,left,(left[0],left[1]+drop),(bottom[0],bottom[1]+drop)],
                         fill=shade(color,0.82))
        draw.polygon([top,right,bottom,left],fill=color)

    draw.rectangle((0,0,width-1,height-1),outline=(55,75,91),width=4)
    image.save(path)

def build():
    b = Builder()
    ground_and_roads(b)

    # Natural elevation around the village: four snowy hills and a lookout.
    ridge_specs = [
        (20,24,12,13,14,1),
        (161,24,12,13,17,2),
        (20,163,12,13,15,3),
        (161,163,12,13,16,4),
    ]
    for spec in ridge_specs:
        snowy_ridge(b,*spec)
    hilltop_lookout(b,161,24,ridge_height(161,24,12,13,17,161,24),12,13,17)

    christmas_tree(b)

    # Landmark case hall at the northern edge of the square.
    case_slots = [(74,26),(82,26),(90,26),(98,26),(106,26)]
    pavilion(b, 90, 24, 24, 10, "cases", case_slots)

    # Two long, open timber galleries for the NPC lineup.
    west_slots = [(24,72),(24,90),(24,108)]
    east_slots = [(156,72),(156,90),(156,108)]
    for x,z in west_slots:
        npc_booth(b, x, z, "west")
    for x,z in east_slots:
        npc_booth(b, x, z, "east")

    # Distinct alpine chalets arranged as a compact village, not isolated boxes.
    cabin(b, 44, 51, hw=8, hd=7, dark=False, style="inn")
    cabin(b, 136, 51, hw=8, hd=7, dark=True, style="bakery")
    cabin(b, 48, 148, hw=8, hd=7, dark=False, style="cabin")
    cabin(b, 136, 143, hw=8, hd=7, dark=True, style="cabin")
    cabin(b, 90, 158, hw=12, hd=8, dark=True, style="lodge")

    # Four lively market kiosks fill the diagonal corners of the plaza.
    market_stall(b, 57, 67, 0)
    market_stall(b, 123, 67, 1)
    market_stall(b, 57, 113, 2)
    market_stall(b, 123, 113, 3)

    # Frozen pond, bridge and small outdoor winter gathering spots.
    frozen_pond(b, 45, 122)
    ice_sculpture(b, 68, 91, "snow_golem")
    ice_sculpture(b, 112, 91, "ice_crystal")
    music_stage(b, 70, 48)
    clock_tower(b, 116, 49)
    sleigh_display(b, 74, 132)
    gift_piles(b)

    # Dense evergreen landscaping, raised planters and small benches.
    grove = [(30,17),(151,18),(164,29),(18,151),(29,164),(151,163),(165,150),
             (65,16),(115,16),(65,165),(115,165),(13,65),(13,115),(168,65),(168,115),
             (62,61),(118,61),(62,119),(118,119),(34,82),(146,82),(34,98),(146,98),
             (38,132),(31,139),(151,126),(158,133),(74,45),(106,45),(74,136),(106,136),
             (12,45),(12,90),(12,135),(45,12),(90,12),(135,12),(169,45),(169,90),(169,135),
             (45,169),(90,169),(135,169)]
    ridge_specs_for_trees = ridge_specs
    for i, (x, z) in enumerate(grove):
        tree_base = 2
        for rx0, rz0, radius_x, radius_z, peak, seed in ridge_specs_for_trees:
            if ((x-rx0)/radius_x)**2 + ((z-rz0)/radius_z)**2 < 1:
                tree_base = max(tree_base, ridge_height(rx0,rz0,radius_x,radius_z,peak,x,z))
        spruce_tree(b, x, z, 10+(i%4)*2, 3+(i%2), base_y=tree_base)

    # Formal planters and rest benches near the routes, without blocking them.
    for i, (x, z) in enumerate([(39,68),(141,68),(39,112),(141,112),(68,39),(112,39),
                                 (68,141),(112,141),(90,43),(90,137),(43,90),(137,90)]):
        planter(b, x, z, radius=3, variant=i)
    for x, z, f in [(78,49,"south"),(102,49,"south"),(78,131,"north"),(102,131,"north"),
                    (49,78,"east"),(131,78,"west"),(49,102,"east"),(131,102,"west"),
                    (76,76,"north"),(104,76,"north"),(76,104,"south"),(104,104,"south")]:
        bench(b, x, z, f)

    # Arrival rotunda with twin timber pillars and a snow-capped arch.
    b.disk(CX,132,2,12,"minecraft:stone_bricks")
    b.disk(CX,132,3,10,"minecraft:calcite")
    b.disk(CX,132,3,6,"minecraft:packed_ice")
    b.disk(CX,132,3,3,"minecraft:sea_lantern")
    for x in (CX-8,CX+8):
        b.fill(x,3,146,x,14,146,"minecraft:stripped_spruce_log[axis=y]")
        b.fill(x-1,4,145,x+1,4,147,"minecraft:stone_bricks")
        b.set(x,15,146,"minecraft:lantern[hanging=false]")
    b.fill(CX-8,13,146,CX+8,13,146,"minecraft:dark_oak_log[axis=x]")
    b.fill(CX-7,14,146,CX+7,14,146,"minecraft:spruce_planks")
    b.fill(CX-6,15,146,CX+6,15,146,"minecraft:snow_block")
    for x in range(CX-6,CX+7,3):
        b.set(x,12,146,"minecraft:lantern[hanging=false]")

    # Repeated lantern posts, wreaths, garlands and decorative flower beds.
    for angle in range(0,360,18):
        a=math.radians(angle)
        lamp(b,round(CX+34*math.cos(a)),round(CZ+34*math.sin(a)),True)
    for x,z in [(90,40),(90,140),(40,90),(140,90),(50,50),(130,50),(50,130),(130,130),
                (90,116),(90,148),(58,90),(122,90),(24,55),(156,55),(24,125),(156,125)]:
        lamp(b,x,z,True)
    # Overhead light strings frame the main approaches and the central promenade.
    garland(b, 58, 90, 122, 90, 16)
    garland(b, 90, 58, 90, 122, 16)
    garland(b, 66, 66, 114, 114, 16)
    garland(b, 114, 66, 66, 114, 16)
    for x,z in [(31,31),(55,31),(125,31),(149,31),(31,149),(55,149),(125,149),(149,149),
                (75,45),(105,45),(75,135),(105,135),(68,90),(112,90),(90,68),(90,112)]:
        b.disk(x,z,2,3,"minecraft:snow_block")
        b.set(x,3,z,"minecraft:azalea")
        b.set(x+1,3,z,"minecraft:flowering_azalea_leaves[persistent=true,distance=1]")
        b.set(x-1,3,z,"minecraft:flowering_azalea_leaves[persistent=true,distance=1]")
    metadata = {
        "name":"Snowpine Winter Hub",
        "minecraft_java":"1.21.4+",
        "world_folder":"Snowpine_Winter_Spawn",
        "dimensions":{"width":W,"height":H,"length":L},
        "world_spawn":{"x":90,"y":69,"z":132},
        "world_border":{"center_x":90,"center_z":90,"diameter":174},
        "case_positions":[{"x":x,"y":69,"z":z} for x,z in case_slots],
        "npc_positions":[{"x":x+3 if x<90 else x-3,"y":69,"z":z,"facing":"east" if x<90 else "west"} for x,z in west_slots+east_slots],
        "features":["large open plaza","giant decorated Christmas tree","five detailed alpine chalets and lodge","five case display points","six individual NPC booths","six individual covered NPC chalets","frozen pond and bridge","spruce groves","four raised snowy ridges with exposed rock shelves","hilltop timber lookout","uneven stepped terrain","wide icy promenades","warm lantern lighting and dense street decor","four striped market kiosks","benches, formal planters, ice sculptures, gift piles, stage, clock tower, sleigh and overhead garlands"],
        "notes":["Vanilla blocks only","No sign spam","No exit to the ordinary survival world","NPC and case mechanics are connected separately through server plugins"],
        "palette_entries":len(b.palette),
        "non_air_blocks":sum(value != 0 for value in b.blocks),
    }
    archive = export_world(b, OUT)
    metadata["archive"] = archive.name
    (OUT/"spawn_points.json").write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    preview(b,OUT/"winter_spawn_preview.png")
    preview_iso(b,OUT/"winter_spawn_preview_iso.png")
    return metadata,archive


if __name__ == "__main__":
    meta, archive = build()
    print(json.dumps({**meta,"archive_bytes":archive.stat().st_size},ensure_ascii=False))
