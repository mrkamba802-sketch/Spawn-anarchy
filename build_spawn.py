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
W = L = 224
H = 64
CX = CZ = 90
BASE_Y = 64
WORLD_OFFSET = 22


class Builder:
    def __init__(self):
        self.W, self.H, self.L = W, H, L
        self.palette = {"minecraft:air": 0}
        self.blocks = array("I", [0]) * (W * H * L)
        self.spawn = (CX + WORLD_OFFSET, BASE_Y + 9, 162 + WORLD_OFFSET)
        self.border_center = (W//2 + WORLD_OFFSET, L//2 + WORLD_OFFSET)
        self.border_size = 224.0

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





class PlacedBuilder:
    """Place a structure using local design coordinates and an elevation offset."""
    def __init__(self,base,dx=0,dz=0,dy=0):
        self.base=base
        self.dx=dx
        self.dz=dz
        self.dy=dy
    def set(self,x,y,z,block):
        self.base.set(x+self.dx,y+self.dy,z+self.dz,block)
    def fill(self,x1,y1,z1,x2,y2,z2,block):
        self.base.fill(x1+self.dx,y1+self.dy,z1+self.dz,
                       x2+self.dx,y2+self.dy,z2+self.dz,block)
    def disk(self,cx,cz,y,radius,block,inner=0):
        self.base.disk(cx+self.dx,cz+self.dz,y+self.dy,radius,block,inner)
    def path(self,x1,z1,x2,z2,width=11,block="minecraft:calcite"):
        self.base.path(x1+self.dx,z1+self.dz,x2+self.dx,z2+self.dz,width,block)


TERRACES = [
    (90,24,27,15,12,18),
    (114,52,8,8,12,18),
    (24,90,9,38,8,14),
    (168,90,9,38,11,18),
    (42,46,11,11,12,20),
    (138,46,11,11,13,22),
    (42,137,11,11,10,16),
    (138,137,11,11,15,25),
    (68,157,10,9,9,14),
    (112,157,13,9,12,20),
    (90,170,15,8,6,12),
]
MOUNTAINS = [
    (18,18,26,28,34,1),
    (174,18,27,29,36,2),
    (18,174,26,27,33,3),
    (174,174,27,28,35,4),
]


def terrain_height_at(x,z):
    height=2
    for cx,cz,hw,hd,level,runout in TERRACES:
        outside=max(abs(x-cx)-hw,abs(z-cz)-hd)
        if outside<=0:
            level_here=level
        elif outside<runout:
            level_here=level-max(1,math.ceil(outside*(level-2)/runout))
        else:
            level_here=2
        height=max(height,level_here)
    for cx,cz,rx,rz,peak,seed in MOUNTAINS:
        nx=(x-cx)/rx
        nz=(z-cz)/rz
        radius=math.sqrt(nx*nx+nz*nz)
        if radius<1:
            ripple=.07*math.sin(x*.37+seed)+.06*math.cos(z*.31-seed)+.035*math.sin((x+z)*.22)
            profile=max(0.0,1-radius+ripple)
            height=max(height,2+int(peak*(profile**.78)))

    # Continuous high alpine walls around the valley; peaks vary along each ridge.
    ridge_lines=[
        ("north",-16,38,34,0.2),
        ("south",196,38,33,2.1),
        ("west",-16,38,32,1.3),
        ("east",196,38,35,2.8)
    ]
    for side,centre,width,peak,phase in ridge_lines:
        if side in ("north","south"):
            distance=abs(z-centre)
            along=x
        else:
            distance=abs(x-centre)
            along=z
        if distance<width:
            ridge_peak=peak+6*math.sin(along*.052+phase)+3*math.cos(along*.11-phase)
            strength=max(0.0,1-distance/width)**.78
            height=max(height,2+int(ridge_peak*strength))

    for cx,cz,rx,rz,peak in [(90,8,34,13,8),(8,94,12,42,7),(183,94,12,42,8),(90,183,34,12,7)]:
        radius=math.sqrt(((x-cx)/rx)**2+((z-cz)/rz)**2)
        if radius<1:
            height=max(height,2+int(peak*((1-radius)**1.35)))
    return min(height,48)


def build_terrain(b):
    """Create real solid terrain: a low town square, high terraces and snowy ridges."""
    for z in range(L):
        for x in range(W):
            top=terrain_height_at(x,z)
            b.set(x,0,z,"minecraft:bedrock")
            b.set(x,1,z,"minecraft:stone")
            for y in range(2,top+1):
                if y==top:
                    block="minecraft:snow_block"
                elif y>=top-2:
                    block="minecraft:dirt"
                elif y>=top-5:
                    block="minecraft:andesite"
                else:
                    block="minecraft:stone"
                b.set(x,y,z,block)
            if top>=8 and (x*7+z*13)%17==0:
                b.set(x,top+1,z,"minecraft:snow")


def retaining_walls(b):
    """Stone-faced terrace lips with buttresses, making elevation changes legible."""
    for cx,cz,hw,hd,level,runout in TERRACES:
        for x in range(cx-hw,cx+hw+1):
            for z in (cz-hd,cz+hd):
                outside=terrain_height_at(x,z+(-1 if z<cz else 1))
                if outside<level-1:
                    b.fill(x,outside+1,z,x,level,z,"minecraft:stone_bricks")
                    if (x-cx)%4==0:
                        b.fill(x,outside+1,z-1,x,level-1,z+1,"minecraft:stone_bricks")
                    b.set(x,level+1,z,"minecraft:stone_brick_slab[type=top,waterlogged=false]")
        for z in range(cz-hd,cz+hd+1):
            for x in (cx-hw,cx+hw):
                outside=terrain_height_at(x+(-1 if x<cx else 1),z)
                if outside<level-1:
                    b.fill(x,outside+1,z,x,level,z,"minecraft:stone_bricks")
                    if (z-cz)%4==0:
                        b.fill(x-1,outside+1,z,x+1,level-1,z,"minecraft:stone_bricks")
                    b.set(x,level+1,z,"minecraft:stone_brick_slab[type=top,waterlogged=false]")


def terrain_path(b,x1,z1,x2,z2,width=7,material="minecraft:stone_bricks"):
    """Follow the actual heightmap, laying a paved, stepped road between town levels."""
    dx,dz=x2-x1,z2-z1
    steps=max(abs(dx),abs(dz),1)
    previous_height=None
    for i in range(steps+1):
        x=round(x1+dx*i/steps)
        z=round(z1+dz*i/steps)
        h=terrain_height_at(x,z)
        for oz in range(-width//2-1,width//2+2):
            for ox in range(-width//2-1,width//2+2):
                if ox*ox+oz*oz <= (width/2+0.7)**2:
                    tx,tz=x+ox,z+oz
                    th=terrain_height_at(tx,tz)
                    b.set(tx,th,tz,material)
        b.set(x,h,z,"minecraft:packed_ice")
        if previous_height is not None and h!=previous_height:
            if h>previous_height:
                facing="south" if dz>0 else "north" if dz<0 else "east" if dx>0 else "west"
            else:
                facing="north" if dz>0 else "south" if dz<0 else "west" if dx>0 else "east"
            b.set(x,h,z,f"minecraft:stone_brick_stairs[facing={facing},half=bottom,shape=straight,waterlogged=false]")
        previous_height=h


def connect_town_roads(b):
    """Link the lower plaza to every raised district and its building entrance."""
    terrain_path(b,90,54,90,39,9,"minecraft:polished_andesite")
    terrain_path(b,90,90,42,90,9,"minecraft:calcite")
    for z in (70,90,110):
        terrain_path(b,42,90,29,z,7,"minecraft:stone_bricks")
    terrain_path(b,90,90,138,90,9,"minecraft:calcite")
    for z in (70,90,110):
        terrain_path(b,138,90,163,z,7,"minecraft:stone_bricks")
    for p in [(42,55),(138,55),(42,128),(138,128),(68,149),(112,149)]:
        terrain_path(b,90,90,p[0],p[1],7,"minecraft:calcite")
    terrain_path(b,90,90,90,162,9,"minecraft:polished_andesite")
    terrain_path(b,90,162,90,170,9,"minecraft:stone_bricks")
    terrain_path(b,42,65,138,65,5,"minecraft:stone_bricks")
    terrain_path(b,42,129,138,129,5,"minecraft:stone_bricks")


def terrace_level(cx,cz):
    return terrain_height_at(cx,cz)


def terrain_height_at(x,z):
    height=2
    for cx,cz,hw,hd,level,runout in TERRACES:
        outside=max(abs(x-cx)-hw,abs(z-cz)-hd)
        if outside<=0:
            level_here=level
        elif outside<runout:
            level_here=level-max(1,math.ceil(outside*(level-2)/runout))
        else:
            level_here=2
        height=max(height,level_here)
    for cx,cz,rx,rz,peak,seed in MOUNTAINS:
        nx=(x-cx)/rx
        nz=(z-cz)/rz
        radius=math.sqrt(nx*nx+nz*nz)
        if radius<1:
            ripple=.07*math.sin(x*.37+seed)+.06*math.cos(z*.31-seed)+.035*math.sin((x+z)*.22)
            profile=max(0.0,1-radius+ripple)
            height=max(height,2+int(peak*(profile**.78)))
    for cx,cz,rx,rz,peak in [(90,8,34,13,8),(8,94,12,42,7),(183,94,12,42,8),(90,183,34,12,7)]:
        radius=math.sqrt(((x-cx)/rx)**2+((z-cz)/rz)**2)
        if radius<1:
            height=max(height,2+int(peak*((1-radius)**1.35)))
    # A softly rolling forest apron extends beyond the town's build footprint.
    outside=max(-x,x-180,-z,z-180,0)
    if outside>0:
        height=max(height,2+int(4*max(0,1-outside/22)))
    return min(height,48)


def build_terrain(b):
    """Build solid terrain over the full chunk-aligned world footprint."""
    for wz in range(L):
        for wx in range(W):
            x=wx-WORLD_OFFSET
            z=wz-WORLD_OFFSET
            top=terrain_height_at(x,z)
            b.set(wx,0,wz,"minecraft:bedrock")
            b.set(wx,1,wz,"minecraft:stone")
            for y in range(2,top+1):
                if y==top:
                    block="minecraft:snow_block"
                elif y>=top-2:
                    block="minecraft:dirt"
                elif y>=top-5:
                    block="minecraft:andesite"
                else:
                    block="minecraft:stone"
                b.set(wx,y,wz,block)
            if top>=8 and (x*7+z*13)%17==0:
                b.set(wx,top+1,wz,"minecraft:snow")


def retaining_walls(b):
    """Stone-faced retaining walls and buttresses around raised civic terraces."""
    for cx,cz,hw,hd,level,runout in TERRACES:
        # North and south edges.
        for x in range(cx-hw,cx+hw+1):
            for z,outer_z in ((cz-hd,cz-hd-1),(cz+hd,cz+hd+1)):
                outside=terrain_height_at(x,outer_z)
                if outside<level-1:
                    b.fill(x,outside+1,z,x,level,z,"minecraft:stone_bricks")
                    if (x-cx)%4==0:
                        b.fill(x,outside+1,z-1,x,level-1,z+1,"minecraft:stone_bricks")
                    b.set(x,level+1,z,"minecraft:stone_brick_slab[type=top,waterlogged=false]")
        # East and west edges.
        for z in range(cz-hd,cz+hd+1):
            for x,outer_x in ((cx-hw,cx-hw-1),(cx+hw,cx+hw+1)):
                outside=terrain_height_at(outer_x,z)
                if outside<level-1:
                    b.fill(x,outside+1,z,x,level,z,"minecraft:stone_bricks")
                    if (z-cz)%4==0:
                        b.fill(x-1,outside+1,z,x+1,level-1,z,"minecraft:stone_bricks")
                    b.set(x,level+1,z,"minecraft:stone_brick_slab[type=top,waterlogged=false]")


def terrain_path(b,x1,z1,x2,z2,width=7,material="minecraft:stone_bricks"):
    """Pave a path that follows the actual heightmap from the lower square to a terrace."""
    dx,dz=x2-x1,z2-z1
    steps=max(abs(dx),abs(dz),1)
    previous_height=None
    for i in range(steps+1):
        x=round(x1+dx*i/steps)
        z=round(z1+dz*i/steps)
        h=terrain_height_at(x,z)
        for oz in range(-width//2-1,width//2+2):
            for ox in range(-width//2-1,width//2+2):
                if ox*ox+oz*oz<=(width/2+0.7)**2:
                    tx,tz=x+ox,z+oz
                    th=terrain_height_at(tx,tz)
                    b.set(tx,th,tz,material)
        b.set(x,h,z,"minecraft:packed_ice")
        if previous_height is not None and h!=previous_height:
            if h>previous_height:
                facing="south" if dz>0 else "north" if dz<0 else "east" if dx>0 else "west"
            else:
                facing="north" if dz>0 else "south" if dz<0 else "west" if dx>0 else "east"
            b.set(x,h,z,f"minecraft:stone_brick_stairs[facing={facing},half=bottom,shape=straight,waterlogged=false]")
        previous_height=h


def connect_town_roads(b):
    """Connect every raised district to the lower civic square."""
    terrain_path(b,90,54,90,39,9,"minecraft:polished_andesite")
    terrain_path(b,90,90,42,90,9,"minecraft:calcite")
    for z in (70,90,110):
        terrain_path(b,42,90,29,z,7,"minecraft:stone_bricks")
    terrain_path(b,90,90,138,90,9,"minecraft:calcite")
    for z in (70,90,110):
        terrain_path(b,138,90,163,z,7,"minecraft:stone_bricks")
    for point in [(42,55),(138,55),(42,128),(138,128),(68,149),(112,149)]:
        terrain_path(b,90,90,point[0],point[1],7,"minecraft:calcite")
    terrain_path(b,90,90,90,162,9,"minecraft:polished_andesite")
    terrain_path(b,90,162,90,170,9,"minecraft:stone_bricks")
    terrain_path(b,42,65,138,65,5,"minecraft:stone_bricks")
    terrain_path(b,42,129,138,129,5,"minecraft:stone_bricks")


def terrace_level(cx,cz):
    return terrain_height_at(cx,cz)


def ground_and_roads(b):
    build_terrain(b)


def ridge_height(cx,cz,rx,rz,peak,x,z):
    nx=(x-cx)/rx
    nz=(z-cz)/rz
    r=math.sqrt(nx*nx+nz*nz)
    if r>=1: return 2
    ripple=.08*math.sin(x*.61)+.06*math.cos(z*.52)+.04*math.sin((x+z)*.27)
    profile=max(0.0,1-r+ripple)
    return 2+max(1,int(peak*(profile**.78)))


def snowy_ridge(b,cx,cz,rx=15,rz=16,peak=18,seed=0):
    for z in range(max(1,cz-rz-1),min(L-1,cz+rz+2)):
        for x in range(max(1,cx-rx-1),min(W-1,cx+rx+2)):
            top=ridge_height(cx,cz,rx,rz,peak,x,z)
            if top<=2: continue
            r=math.sqrt(((x-cx)/rx)**2+((z-cz)/rz)**2)
            for y in range(3,top):
                if y<top-4: block="minecraft:stone"
                elif y<top-2: block="minecraft:andesite"
                else: block="minecraft:dirt"
                b.set(x,y,z,block)
            cap="minecraft:snow_block"
            if r>.78 and (x+z+seed)%4==0: cap="minecraft:stone"
            b.set(x,top,z,cap)
            if (x*7+z*11+seed)%4==0:
                b.set(x,top+1,z,"minecraft:snow")
    # Exposed stone ribs break up smooth mound silhouettes.
    for angle in range(0,360,16):
        a=math.radians(angle)
        for band in (.62,.82):
            x=round(cx+rx*band*math.cos(a))
            z=round(cz+rz*band*math.sin(a))
            y=ridge_height(cx,cz,rx,rz,peak,x,z)
            if (angle+seed)%3:
                b.fill(x-1,y-1,z-1,x+1,y,z+1,"minecraft:stone")
                b.set(x,y+1,z,"minecraft:snow_block")


def fir_tree(b,cx,cz,height=12,radius=4,base_y=2):
    b.fill(cx,base_y,cz,cx,base_y+height,cz,"minecraft:spruce_log[axis=y]")
    for layer in range(2,height,2):
        r=max(1,radius-(layer//3))
        for z in range(cz-r,cz+r+1):
            for x in range(cx-r,cx+r+1):
                if abs(x-cx)+abs(z-cz)<=r+1:
                    b.set(x,base_y+layer,z,"minecraft:spruce_leaves[persistent=true,distance=1]")
                    if (x+z+layer)%9==0:
                        b.set(x,base_y+layer+1,z,"minecraft:snow")
    b.set(cx,base_y+height,cz,"minecraft:spruce_leaves[persistent=true,distance=1]")


def snow_drift(b,cx,cz,rx=5,rz=4,top=3):
    for z in range(cz-rz,cz+rz+1):
        for x in range(cx-rx,cx+rx+1):
            q=((x-cx)/rx)**2+((z-cz)/rz)**2
            if q<=1:
                h=top+int((1-q)*2)
                for y in range(3,h+1):
                    block="minecraft:snow_block" if y<h else "minecraft:snow"
                    b.set(x,y,z,block)


def lamp_post(b,x,z,tall=False):
    height=7 if tall else 5
    b.fill(x-1,2,z-1,x+1,2,z+1,"minecraft:stone_bricks")
    b.fill(x,3,z,x,height+1,z,"minecraft:stripped_spruce_log[axis=y]")
    b.set(x-1,height,z,"minecraft:chain")
    b.set(x+1,height,z,"minecraft:chain")
    b.set(x,height+1,z,"minecraft:lantern[hanging=false]")
    b.set(x,height+2,z,"minecraft:snow")


def bench(b,x,z,facing="north"):
    state=f"minecraft:spruce_stairs[facing={facing},half=bottom,shape=straight,waterlogged=false]"
    b.set(x-1,3,z,state)
    b.set(x,3,z,"minecraft:spruce_slab[type=top,waterlogged=false]")
    b.set(x+1,3,z,state)
    b.set(x-1,2,z,"minecraft:stone_bricks")
    b.set(x+1,2,z,"minecraft:stone_bricks")


def flower_planter(b,cx,cz,r=3,variant=0):
    b.disk(cx,cz,2,r+1,"minecraft:stone_bricks",inner=r)
    b.disk(cx,cz,3,r,"minecraft:snow_block")
    if variant%2==0:
        fir_tree(b,cx,cz,6,2,base_y=3)
    else:
        for dx,dz in [(-2,0),(2,0),(0,-2),(0,2),(-1,-1),(1,1)]:
            b.set(cx+dx,4,cz+dz,"minecraft:flowering_azalea_leaves[persistent=true,distance=1]")
        b.set(cx,4,cz,"minecraft:lantern[hanging=false]")


def alpine_building(b,cx,cz,hw=8,hd=8,style="inn",front="south"):
    """A detailed, open-roofed alpine building with a different facade per role."""
    styles={
        "inn":("minecraft:spruce_planks","minecraft:dark_oak_stairs","minecraft:yellow_stained_glass","minecraft:red_wool"),
        "bakery":("minecraft:calcite","minecraft:spruce_stairs","minecraft:light_blue_stained_glass","minecraft:red_wool"),
        "forge":("minecraft:stone_bricks","minecraft:dark_oak_stairs","minecraft:orange_stained_glass","minecraft:orange_wool"),
        "chapel":("minecraft:calcite","minecraft:spruce_stairs","minecraft:light_blue_stained_glass","minecraft:blue_wool"),
        "library":("minecraft:dark_oak_planks","minecraft:dark_oak_stairs","minecraft:yellow_stained_glass","minecraft:purple_wool"),
        "lodge":("minecraft:spruce_planks","minecraft:dark_oak_stairs","minecraft:yellow_stained_glass","minecraft:green_wool")
    }
    wall,roof,glass,accent=styles[style]
    x1,x2,z1,z2=cx-hw,cx+hw,cz-hd,cz+hd

    # Stone plinth, broad timber floor, and hollow wall shell.
    b.fill(x1-2,2,z1-2,x2+2,3,z2+2,"minecraft:stone_bricks")
    b.fill(x1-1,4,z1-1,x2+1,4,z2+1,"minecraft:spruce_planks")
    for y in range(5,12):
        b.fill(x1,y,z1,x2,y,z1,wall)
        b.fill(x1,y,z2,x2,y,z2,wall)
        b.fill(x1,y,z1,x1,y,z2,wall)
        b.fill(x2,y,z1,x2,y,z2,wall)

    # Timber frame posts and contrasting foundation band.
    for x in (x1,x1+3,cx,x2-3,x2):
        for z in (z1,z2):
            b.fill(x,5,z,x,12,z,"minecraft:stripped_spruce_log[axis=y]")
    for z in (z1,z2):
        b.fill(x1,5,z,x2,5,z,"minecraft:stone_bricks")
        b.fill(x1,10,z,x2,10,z,"minecraft:dark_oak_planks")
    for x in (x1,x2):
        b.fill(x,5,z1,x,5,z2,"minecraft:stone_bricks")

    # Window bays, mullions and shutters, repeated with a deliberate rhythm.
    for z in (z1,z2):
        for wx in (cx-5,cx+5):
            b.fill(wx,7,z,wx,9,z,glass)
            b.set(wx-1,8,z,"minecraft:spruce_trapdoor")
            b.set(wx+1,8,z,"minecraft:spruce_trapdoor")
            b.set(wx,6,z,"minecraft:spruce_slab[type=top,waterlogged=false]")
            b.set(wx,10,z,"minecraft:spruce_slab[type=bottom,waterlogged=false]")
    for x in (x1,x2):
        for wz in (cz-4,cz+4):
            b.fill(x,7,wz,x,9,wz,glass)
            b.set(x,8,wz-1,"minecraft:spruce_trapdoor")
            b.set(x,8,wz+1,"minecraft:spruce_trapdoor")

    # Triangular gable walls and a continuous, fully filled pitched roof.
    for rise in range(hw+1):
        left,right=cx-hw+rise,cx+hw-rise
        y=12+rise
        for x in range(left,right+1):
            b.set(x,y,z1,wall)
            b.set(x,y,z2,wall)
        if rise in (2,4,6):
            b.set(cx,y,z1,glass)
            b.set(cx,y,z2,glass)

    # Every x-slice of the gable roof is filled across the full building depth.
    for x in range(x1-1,x2+2):
        rise=hw+1-abs(x-cx)
        roof_y=12+rise
        facing="east" if x<cx else "west"
        roof_state=f"{roof}[facing={facing},half=bottom,shape=straight,waterlogged=false]"
        for z in range(z1-2,z2+3):
            b.set(x,roof_y,z,roof_state)
            if rise in (0,3,6,9):
                b.set(x,roof_y+1,z,"minecraft:snow")
    # Dark timber eaves and a broad ridge beam finish the roof silhouette.
    b.fill(x1-1,12,z1-2,x1-1,12,z2+2,"minecraft:dark_oak_planks")
    b.fill(x2+1,12,z1-2,x2+1,12,z2+2,"minecraft:dark_oak_planks")
    b.fill(cx-1,13+hw,cz-2,cx+1,13+hw,cz+2,"minecraft:dark_oak_log[axis=z]")

    # Dormer windows and a decorative ridge cap.
    for dx in (-5,5):
        b.fill(cx+dx-1,13,z2+1,cx+dx+1,15,z2+2,"minecraft:dark_oak_planks")
        b.fill(cx+dx,14,z2+2,cx+dx,15,z2+2,glass)
        b.fill(cx+dx-2,16,z2,cx+dx+2,16,z2+3,roof)
        b.set(cx+dx,17,z2+1,"minecraft:snow_block")

    if front=="north":
        door_z=z1
        direction=-1
        door_state="facing=north"
    else:
        door_z=z2
        direction=1
        door_state="facing=south"
    # Tall recessed entrance, timber porch, snowy canopy and stairs.
    b.fill(cx-1,5,door_z,cx+1,8,door_z,"minecraft:air")
    b.set(cx,5,door_z,f"minecraft:spruce_door[{door_state},half=lower,hinge=left,open=false,powered=false]")
    b.set(cx,6,door_z,f"minecraft:spruce_door[{door_state},half=upper,hinge=left,open=false,powered=false]")
    pz=door_z+direction
    b.fill(cx-4,4,pz,cx+4,4,pz+direction*3,"minecraft:spruce_planks")
    b.fill(cx-4,9,pz,cx+4,9,pz+direction*2,"minecraft:spruce_planks")
    b.fill(cx-5,10,pz,cx+5,10,pz+direction*2,accent)
    b.fill(cx-5,11,pz,cx+5,11,pz,"minecraft:snow")
    for px in (cx-4,cx+4):
        b.fill(px,5,pz,px,9,pz+direction,"minecraft:spruce_fence")
        b.set(px,10,pz+direction,"minecraft:lantern[hanging=false]")
    stair=f"minecraft:stone_brick_stairs[facing={'north' if direction<0 else 'south'},half=bottom,shape=straight,waterlogged=false]"
    b.fill(cx-2,3,pz+direction,cx+2,3,pz+direction*2,stair)

    # Two tall brick chimneys and a warm hearth.
    for qx,qz in ((cx+hw-3,cz-2),(cx-hw+2,cz+2)):
        b.fill(qx,12,qz,qx+1,18,qz+1,"minecraft:bricks")
        b.fill(qx,19,qz,qx+1,19,qz+1,"minecraft:stone_bricks")
    b.set(cx+hw-2,20,cz-2,"minecraft:campfire[lit=true,signal_fire=false,waterlogged=false,facing=north]")

    # Role-specific facade details and interior props.
    if style in ("inn","lodge"):
        b.fill(cx-hw+2,9,door_z+direction*2,cx+hw-2,9,door_z+direction*2,"minecraft:spruce_slab[type=top,waterlogged=false]")
        b.fill(cx-hw+2,10,door_z+direction*2,cx+hw-2,11,door_z+direction*2,"minecraft:spruce_fence")
        b.fill(cx-2,5,cz-2,cx+2,5,cz-2,"minecraft:spruce_slab[type=top,waterlogged=false]")
        b.set(cx,6,cz-2,"minecraft:lantern[hanging=false]")
        b.fill(cx-hw+1,5,cz-1,cx-hw+2,8,cz+1,"minecraft:bookshelf")
    elif style=="bakery":
        b.set(cx-3,5,cz-3,"minecraft:smoker[facing=south]")
        b.set(cx-2,5,cz-3,"minecraft:barrel[facing=up,open=false]")
        b.fill(cx-5,10,door_z+direction,cx+5,10,door_z+direction,"minecraft:red_wool")
        for dx in (-3,3):
            b.set(cx+dx,11,door_z+direction,"minecraft:lantern[hanging=false]")
    elif style=="forge":
        b.set(cx-3,5,cz-3,"minecraft:blast_furnace[facing=south]")
        b.set(cx-2,5,cz-3,"minecraft:anvil")
        b.fill(x1-2,4,cz-2,x1-2,5,cz+2,"minecraft:oak_log[axis=x]")
        b.set(x1-2,6,cz,"minecraft:lantern[hanging=false]")
    elif style=="chapel":
        b.fill(cx-2,12,cz,cx+2,12,cz,"minecraft:quartz_block")
        b.set(cx,13,cz,"minecraft:bell")
        b.fill(cx-2,5,cz+2,cx+2,5,cz+2,"minecraft:blue_wool")
    elif style=="library":
        b.fill(cx-hw+1,5,cz-2,cx-hw+2,9,cz+2,"minecraft:bookshelf")
        b.set(cx+2,5,cz-2,"minecraft:lectern")
        b.set(cx+3,5,cz-2,"minecraft:lantern[hanging=false]")
    elif style=="fisher":
        b.set(cx-3,5,cz-3,"minecraft:barrel[facing=up,open=false]")
        b.set(cx-2,5,cz-3,"minecraft:barrel[facing=up,open=false]")
        b.fill(cx-3,4,door_z+direction*3,cx+3,4,door_z+direction*3,"minecraft:blue_ice")

    # Designer facade pass: corner buttresses, window boxes and a proper side balcony.
    for fx in (x1-1,x2+1):
        for fz in (z1-1,z2+1):
            b.fill(fx,5,fz,fx,9,fz,"minecraft:stone_bricks")
            b.set(fx,10,fz,"minecraft:stone_brick_wall")
    for wz in (cz-4,cz+4):
        b.fill(x1-1,6,wz,x1-1,6,wz+1,"minecraft:spruce_slab[type=top,waterlogged=false]")
        b.fill(x2+1,6,wz,x2+1,6,wz+1,"minecraft:spruce_slab[type=top,waterlogged=false]")
    # Balcony faces the town centre; it is supported by dark timber brackets.
    balcony_x=x2 if cx<CX else x1
    balcony_dir=1 if cx<CX else -1
    b.fill(balcony_x+min(0,balcony_dir*4),9,cz-4,
           balcony_x+max(0,balcony_dir*4),9,cz+4,"minecraft:spruce_slab[type=top,waterlogged=false]")
    for bz in (cz-4,cz+4):
        b.fill(balcony_x+balcony_dir*2,5,bz,balcony_x+balcony_dir*2,8,bz,"minecraft:dark_oak_fence")
        b.set(balcony_x+balcony_dir*2,9,bz,"minecraft:lantern[hanging=false]")
    b.fill(balcony_x+balcony_dir*4,10,cz-4,
           balcony_x+balcony_dir*4,10,cz+4,"minecraft:spruce_fence")
    b.fill(balcony_x+balcony_dir*2,10,cz-4,
           balcony_x+balcony_dir*2,10,cz+4,"minecraft:spruce_fence")
    for wz in (cz-3,cz+3):
        b.set(balcony_x+balcony_dir*1,8,wz,"minecraft:flower_pot")
    # Decorative gable crest and snow guard along the roof ridge.
    for offset in (-2,0,2):
        b.set(cx+offset,14+hw,cz,"minecraft:lantern[hanging=false]")
    for x in range(x1-1,x2+2,2):
        b.set(x,13,z1-2,"minecraft:snow")
        b.set(x,13,z2+2,"minecraft:snow")


def npc_shop(b,cx,cz,side="west",accent="minecraft:red_wool"):
    """Six individual NPC shops with open counters, display alcoves and pitched roofs."""
    x1,x2,z1,z2=cx-6,cx+6,cz-5,cz+5
    b.fill(x1-1,2,z1-1,x2+1,3,z2+1,"minecraft:stone_bricks")
    b.fill(x1,4,z1,x2,4,z2,"minecraft:spruce_planks")
    back=x1 if side=="west" else x2
    front=x2 if side=="west" else x1
    b.fill(back,5,z1,back,9,z2,"minecraft:dark_oak_planks")
    for x in (x1,x2):
        for z in (z1,z2):
            b.fill(x,5,z,x,11,z,"minecraft:stripped_spruce_log[axis=y]")
    for z in (cz-3,cz+3):
        b.fill(back,7,z,back,9,z,"minecraft:light_blue_stained_glass")
    counter=front-1 if side=="west" else front+1
    b.fill(counter,5,cz-3,counter,6,cz+3,"minecraft:dark_oak_planks")
    b.fill(front,5,cz-2,front,8,cz+2,"minecraft:air")
    stand_x=cx+3 if side=="west" else cx-3
    b.disk(stand_x,cz,5,3,"minecraft:stone_bricks")
    b.disk(stand_x,cz,6,2,"minecraft:calcite")
    b.set(stand_x,6,cz,"minecraft:gold_block")
    # Deep striped awning and steep roof.
    if side=="west":
        b.fill(x2,9,cz-4,x2+3,9,cz+4,"minecraft:spruce_planks")
        b.fill(x2+1,10,cz-4,x2+3,10,cz+4,accent)
    else:
        b.fill(x1-3,9,cz-4,x1,9,cz+4,"minecraft:spruce_planks")
        b.fill(x1-3,10,cz-4,x1-1,10,cz+4,accent)
    # Continuous pitched roof over the full footprint, not separated roof ribs.
    for x in range(cx-7,cx+8):
        rise=6-abs(x-cx)
        y=12+rise
        facing="east" if x<cx else "west"
        stair=f"minecraft:spruce_stairs[facing={facing},half=bottom,shape=straight,waterlogged=false]"
        for z in range(z1-1,z2+2):
            b.set(x,y,z,stair)
            if rise in (0,2,4,6):
                b.set(x,y+1,z,"minecraft:snow")
    b.fill(cx-1,18,z1-1,cx+1,18,z2+1,"minecraft:dark_oak_log[axis=z]")
    for x in (x1,x2):
        b.set(x,10,z1-1,"minecraft:lantern[hanging=false]")
        b.set(x,10,z2+1,"minecraft:lantern[hanging=false]")


def crystal_hall(b,cx,cz,slots):
    """A grand timber-and-glass hall with a high gabled roof and individual case plinths."""
    hw,hd=24,14
    x1,x2,z1,z2=cx-hw,cx+hw,cz-hd,cz+hd
    b.fill(x1-2,2,z1-2,x2+2,3,z2+2,"minecraft:stone_bricks")
    b.fill(x1,4,z1,x2,4,z2,"minecraft:polished_andesite")
    b.fill(x1+2,4,z1+2,x2-2,4,z2-2,"minecraft:calcite")
    # Massive stone piers and glass bays.
    for x in range(x1,x2+1,8):
        for z in (z1,z2):
            b.fill(x-1,5,z-1,x+1,5,z+1,"minecraft:stone_bricks")
            b.fill(x,6,z,x,13,z,"minecraft:stripped_spruce_log[axis=y]")
            b.set(x,14,z,"minecraft:lantern[hanging=false]")
    for z in range(z1+7,z2,7):
        for x in (x1,x2):
            b.fill(x,6,z,x,13,z,"minecraft:stripped_spruce_log[axis=y]")
    for z in (z1,z2):
        for x in range(x1+2,x2-1,4):
            b.fill(x,8,z,x+1,11,z,"minecraft:light_blue_stained_glass")
            b.set(x,7,z,"minecraft:spruce_trapdoor")
            b.set(x,12,z,"minecraft:spruce_trapdoor")
    for x in (x1,x2):
        for z in range(z1+3,z2-2,5):
            b.fill(x,8,z,x,11,z+1,"minecraft:light_blue_stained_glass")
    # Front entrance arch.
    b.fill(cx-5,5,z2,cx+5,11,z2,"minecraft:air")
    for x in (cx-8,cx+8):
        b.fill(x,5,z2,x,15,z2,"minecraft:stone_bricks")
        b.set(x,16,z2,"minecraft:lantern[hanging=false]")
    b.fill(cx-9,15,z2,cx+9,15,z2,"minecraft:dark_oak_log[axis=x]")
    b.fill(cx-8,16,z2,cx+8,16,z2,"minecraft:quartz_block")
    # A complete gabled roof: each z-slice spans the full width of the hall.
    for z in range(cz-hd-1,cz+hd+2):
        rise=hd+1-abs(z-cz)
        y=14+rise
        facing="north" if z<cz else "south"
        stair=f"minecraft:spruce_stairs[facing={facing},half=bottom,shape=straight,waterlogged=false]"
        b.fill(x1-2,y,z,x2+2,y,z,stair)
        if rise in (0,3,6,9,12):
            b.fill(x1-2,y+1,z,x2+2,y+1,z,"minecraft:snow")
    b.fill(cx-1,15+hd,cz-2,cx+1,15+hd,cz+2,"minecraft:dark_oak_log[axis=x]")
    # Stone gable ends with a big rose window.
    for rise in range(hd+1):
        zf,zb=cz-hd+rise,cz+hd-rise
        y=14+rise
        for z in range(zf,zb+1):
            b.set(x1,y,z,"minecraft:calcite")
            b.set(x2,y,z,"minecraft:calcite")
        if rise in (3,5,7,9):
            b.set(x1,y,cz,"minecraft:light_blue_stained_glass")
            b.set(x2,y,cz,"minecraft:light_blue_stained_glass")
    # Five display plinths and floating crystal lighting.
    for sx,sz in slots:
        b.fill(sx-3,5,sz-3,sx+3,5,sz+3,"minecraft:stone_bricks")
        b.fill(sx-2,6,sz-2,sx+2,6,sz+2,"minecraft:polished_blackstone")
        b.fill(sx-1,7,sz-1,sx+1,7,sz+1,"minecraft:amethyst_block")
        b.set(sx,8,sz,"minecraft:sea_lantern")
        b.set(sx,9,sz,"minecraft:amethyst_block")
        for dx in (-2,2):
            b.set(sx+dx,7,sz,"minecraft:lantern[hanging=false]")
    # Four chandeliers and benches along the walls.
    for x in (cx-15,cx-5,cx+5,cx+15):
        b.fill(x,12,cz-2,x,12,cz+2,"minecraft:chain")
        b.set(x,11,cz,"minecraft:lantern[hanging=false]")
    b.fill(cx-hw+3,5,z1+3,cx-hw+3,5,z2-3,"minecraft:spruce_slab[type=top,waterlogged=false]")
    b.fill(cx+hw-3,5,z1+3,cx+hw-3,5,z2-3,"minecraft:spruce_slab[type=top,waterlogged=false]")


def clock_tower(b,cx,cz):
    """An alpine civic clock tower with four illuminated faces and a steep lantern roof."""
    b.fill(cx-6,2,cz-6,cx+6,3,cz+6,"minecraft:stone_bricks")
    b.fill(cx-5,4,cz-5,cx+5,21,cz+5,"minecraft:spruce_planks")
    for x in (cx-5,cx+5):
        for z in (cz-5,cz+5):
            b.fill(x,4,z,x,24,z,"minecraft:stripped_spruce_log[axis=y]")
    for y in (8,14,20):
        for x in range(cx-5,cx+6):
            b.set(x,y,cz-5,"minecraft:stone_bricks")
            b.set(x,y,cz+5,"minecraft:stone_bricks")
        for z in range(cz-5,cz+6):
            b.set(cx-5,y,z,"minecraft:stone_bricks")
            b.set(cx+5,y,z,"minecraft:stone_bricks")
    # Four clock faces.
    for z in (cz-5,cz+5):
        b.fill(cx-2,15,z,cx+2,19,z,"minecraft:quartz_block")
        b.set(cx,17,z,"minecraft:gold_block")
        b.set(cx,18,z,"minecraft:gold_block")
        b.set(cx-1,17,z,"minecraft:gold_block")
    for x in (cx-5,cx+5):
        b.fill(x,15,cz-2,x,19,cz+2,"minecraft:quartz_block")
        b.set(x,17,cz,"minecraft:gold_block")
        b.set(x,18,cz,"minecraft:gold_block")
    b.fill(cx-4,22,cz-4,cx+4,22,cz+4,"minecraft:dark_oak_planks")
    for x in (cx-3,cx+3):
        for z in (cz-3,cz+3):
            b.fill(x,23,z,x,26,z,"minecraft:spruce_fence")
    b.fill(cx-4,26,cz-4,cx+4,26,cz+4,"minecraft:dark_oak_log[axis=x]")
    for rise in range(6):
        r=4-rise
        y=27+rise
        b.fill(cx-r,y,cz-r,cx+r,y,cz+r,"minecraft:spruce_stairs[facing=north,half=bottom,shape=straight,waterlogged=false]")
        if rise in (0,2,4):
            b.fill(cx-r,y+1,cz-r,cx+r,y+1,cz+r,"minecraft:snow")
    b.fill(cx-1,33,cz-1,cx+1,37,cz+1,"minecraft:dark_oak_fence")
    b.set(cx,38,cz,"minecraft:lantern[hanging=false]")


def christmas_tree(b,cx=90,cz=90):
    # Broad stone and packed-ice base.
    b.disk(cx,cz,3,18,"minecraft:stone_bricks")
    b.disk(cx,cz,4,15,"minecraft:packed_ice")
    b.disk(cx,cz,4,12,"minecraft:snow_block")
    b.fill(cx-2,5,cz-2,cx+2,44,cz+2,"minecraft:spruce_log[axis=y]")
    tiers=[(8,12),(12,14),(16,13),(20,12),(24,11),(28,10),(32,9),(36,8),(40,6),(44,4)]
    for y,radius in tiers:
        for z in range(cz-radius,cz+radius+1):
            for x in range(cx-radius,cx+radius+1):
                dx,dz=x-cx,z-cz
                if dx*dx+dz*dz<=radius*radius and abs(dx)+abs(dz)<=radius*1.72:
                    b.set(x,y,z,"minecraft:spruce_leaves[persistent=true,distance=1]")
                    if (x*3+z*7+y)%13==0:
                        b.set(x,y+1,z,"minecraft:snow")
    # Hanging ornaments in a regular but not monotonous rhythm.
    ornaments=[
        (-10,12),(10,12),(-8,17),(8,17),(-11,22),(11,22),
        (-7,27),(7,27),(-6,32),(6,32),(-4,37),(4,37),
        (0,15),(0,25),(0,35)
    ]
    colors=["minecraft:red_wool","minecraft:yellow_wool","minecraft:blue_wool","minecraft:magenta_wool"]
    for i,(dx,y) in enumerate(ornaments):
        rz=int(math.sqrt(max(0,13**2-dx**2)))
        for side in (-1,1):
            z=cz+side*rz
            b.set(cx+dx,y,z,colors[i%len(colors)])
            if i%2==0:
                b.set(cx+dx,y-1,z,"minecraft:glowstone")
    b.set(cx,45,cz,"minecraft:sea_lantern")
    b.set(cx,46,cz,"minecraft:gold_block")
    b.set(cx,47,cz,"minecraft:lightning_rod[facing=up,waterlogged=false]")
    # Presents around the foot of the tree.
    presents=[
        (-20,-4,"minecraft:red_wool"),(-17,9,"minecraft:green_wool"),
        (-11,-18,"minecraft:blue_wool"),(-3,-21,"minecraft:yellow_wool"),
        (8,-19,"minecraft:red_wool"),(18,-10,"minecraft:green_wool"),
        (20,6,"minecraft:blue_wool"),(13,17,"minecraft:yellow_wool"),
        (2,21,"minecraft:red_wool"),(-10,18,"minecraft:green_wool"),
        (-21,2,"minecraft:blue_wool"),(10,-14,"minecraft:yellow_wool")
    ]
    for i,(dx,dz,color) in enumerate(presents):
        x,z=cx+dx,cz+dz
        b.fill(x-1,5,z-1,x+1,6,z+1,color)
        b.fill(x,5,z-2,x,7,z+2,"minecraft:snow_block")
        b.fill(x-2,5,z,x+2,5,z,"minecraft:snow_block")
        b.set(x,7,z,"minecraft:gold_block" if i%2 else "minecraft:lantern[hanging=false]")


def market_stall(b,cx,cz,accent="minecraft:red_wool"):
    x1,x2,z1,z2=cx-5,cx+5,cz-4,cz+4
    b.fill(x1-1,2,z1-1,x2+1,3,z2+1,"minecraft:stone_bricks")
    b.fill(x1,4,z1,x2,4,z2,"minecraft:spruce_planks")
    for x in (x1,x2):
        for z in (z1,z2):
            b.fill(x,5,z,x,9,z,"minecraft:stripped_spruce_log[axis=y]")
    b.fill(x1,8,z1,x2,8,z2,"minecraft:dark_oak_planks")
    for x in range(x1,x2+1):
        block=accent if ((x-x1)//2)%2==0 else "minecraft:white_wool"
        b.fill(x,9,z1,x,9,z2,block)
        b.set(x,10,z1,"minecraft:snow")
        b.set(x,10,z2,"minecraft:snow")
    b.fill(cx-4,5,cz+2,cx+4,6,cz+2,"minecraft:dark_oak_planks")
    b.set(cx-3,5,cz-2,"minecraft:barrel[facing=up,open=false]")
    b.set(cx+3,5,cz-2,"minecraft:barrel[facing=up,open=false]")
    b.set(cx,5,cz-2,"minecraft:campfire[lit=true,signal_fire=false,waterlogged=false,facing=north]")
    for x in (x1,x2):
        b.set(x,10,cz,"minecraft:lantern[hanging=false]")


def frozen_pond(b,cx=90,cz=137):
    for z in range(cz-11,cz+12):
        for x in range(cx-16,cx+17):
            q=((x-cx)/16)**2+((z-cz)/11)**2
            if q<=1:
                # Cut through the hillside to expose the frozen lake surface at Y=2.
                for y in range(3,30):
                    b.set(x,y,z,"minecraft:air")
                if q>.9: block="minecraft:stone_bricks"
                elif q>.78: block="minecraft:packed_ice"
                elif (x*7+z*11)%6==0: block="minecraft:ice"
                else: block="minecraft:blue_ice"
                b.set(x,2,z,block)
    # Snowy banks, reeds and stone stepping stones.
    for a in range(0,360,30):
        angle=math.radians(a)
        x=round(cx+16*math.cos(angle))
        z=round(cz+11*math.sin(angle))
        b.set(x,3,z,"minecraft:snow_block")
        b.set(x+1,3,z,"minecraft:dead_bush")


def wooden_bridge(b,cx,cz,length=17):
    x1,x2=cx-length//2,cx+length//2
    b.fill(x1-2,2,cz-3,x2+2,2,cz+3,"minecraft:stone_bricks")
    b.fill(x1,3,cz-2,x2,3,cz+2,"minecraft:spruce_planks")
    for z in (cz-2,cz+2):
        b.fill(x1,4,z,x2,4,z,"minecraft:spruce_fence")
    for x in range(x1,x2+1,4):
        for z in (cz-3,cz+3):
            b.fill(x,4,z,x,7,z,"minecraft:stripped_spruce_log[axis=y]")
            b.set(x,8,z,"minecraft:lantern[hanging=false]")
    for x in (x1-1,x2+1):
        b.fill(x,2,cz-3,x,5,cz+3,"minecraft:stone_bricks")


def arrival_gate(b,cx=90,cz=170):
    b.disk(cx,cz,2,13,"minecraft:stone_bricks")
    b.disk(cx,cz,3,10,"minecraft:calcite")
    b.disk(cx,cz,3,6,"minecraft:packed_ice")
    b.disk(cx,cz,3,3,"minecraft:sea_lantern")
    # Two timber towers and a heavy snow-capped arch.
    for x in (cx-9,cx+9):
        b.fill(x,3,cz-3,x,19,cz+3,"minecraft:spruce_planks")
        for z in (cz-3,cz+3):
            b.fill(x,3,z,x,20,z,"minecraft:stripped_spruce_log[axis=y]")
        b.fill(x-1,20,cz-4,x+1,21,cz+4,"minecraft:dark_oak_planks")
        b.fill(x-2,22,cz-5,x+2,22,cz+5,"minecraft:spruce_stairs[facing=north,half=bottom,shape=straight,waterlogged=false]")
        b.set(x,23,cz,"minecraft:lantern[hanging=false]")
    b.fill(cx-9,18,cz-2,cx+9,18,cz+2,"minecraft:dark_oak_log[axis=x]")
    b.fill(cx-8,19,cz-2,cx+8,19,cz+2,"minecraft:spruce_planks")
    b.fill(cx-8,20,cz-2,cx+8,20,cz+2,"minecraft:snow_block")
    for x in range(cx-7,cx+8,3):
        b.set(x,17,cz-2,"minecraft:lantern[hanging=false]")


def winter_garden(b,cx,cz):
    b.disk(cx,cz,2,8,"minecraft:stone_bricks",inner=7)
    b.disk(cx,cz,3,7,"minecraft:snow_block",inner=1)
    for dx,dz in [(-4,-3),(4,-3),(-4,3),(4,3)]:
        fir_tree(b,cx+dx,cz+dz,7,2,base_y=3)
    for dx,dz in [(-1,0),(1,0),(0,-1),(0,1)]:
        b.set(cx+dx,4,cz+dz,"minecraft:flowering_azalea_leaves[persistent=true,distance=1]")
    b.set(cx,4,cz,"minecraft:lantern[hanging=false]")


def preview_top(b,path):
    scale=4
    image=Image.new("RGB",(W*scale,L*scale),(203,225,239))
    pixels=image.load()
    colors={
        "minecraft:snow_block":(239,247,252),"minecraft:calcite":(220,230,235),
        "minecraft:polished_andesite":(125,142,153),"minecraft:stone_bricks":(88,99,110),
        "minecraft:packed_ice":(122,184,218),"minecraft:blue_ice":(68,143,194),
        "minecraft:spruce_planks":(119,82,55),"minecraft:dark_oak_planks":(73,47,34),
        "minecraft:spruce_leaves":(28,85,61),"minecraft:light_blue_stained_glass":(104,185,222),
        "minecraft:sea_lantern":(184,226,217),"minecraft:quartz_block":(239,238,226),
        "minecraft:red_wool":(174,58,66),"minecraft:green_wool":(48,112,76),
        "minecraft:yellow_wool":(235,190,69),"minecraft:blue_wool":(65,118,180)
    }
    reverse={v:k for k,v in b.palette.items()}
    for z in range(L):
        for x in range(W):
            for y in range(H-1,-1,-1):
                idx=b.get(x,y,z)
                if idx:
                    state=reverse[idx]
                    col=colors.get(state.split("[",1)[0],colors.get(state,(163,177,188)))
                    for py in range(z*scale,(z+1)*scale):
                        for px in range(x*scale,(x+1)*scale):
                            pixels[px,py]=col
                    break
    ImageDraw.Draw(image).rectangle((0,0,image.width-1,image.height-1),outline=(42,61,78),width=4)
    image.save(path)


def preview_iso(b,path):
    """True isometric voxel preview showing visible walls, roofs and terrain."""
    tw,th,vertical=5,2.5,3.8
    margin=100
    width=int((W+L)*tw/2+margin*2)
    height=int((W+L)*th/2+H*vertical+margin*2)
    image=Image.new("RGB",(width,height),(177,207,230))
    draw=ImageDraw.Draw(image)
    colors={
        "minecraft:bedrock":(65,67,72),"minecraft:stone_bricks":(101,108,112),
        "minecraft:polished_andesite":(133,145,151),"minecraft:calcite":(226,233,235),
        "minecraft:quartz_block":(245,242,230),"minecraft:snow_block":(246,250,252),
        "minecraft:snow":(250,253,255),"minecraft:ice":(159,216,238),
        "minecraft:packed_ice":(113,181,214),"minecraft:blue_ice":(68,144,195),
        "minecraft:spruce_planks":(119,83,55),"minecraft:dark_oak_planks":(73,48,34),
        "minecraft:dark_oak_log":(58,39,29),"minecraft:stripped_spruce_log":(171,126,79),
        "minecraft:spruce_stairs":(91,62,41),"minecraft:spruce_leaves":(28,88,64),
        "minecraft:light_blue_stained_glass":(110,189,220),"minecraft:yellow_stained_glass":(229,178,70),
        "minecraft:orange_stained_glass":(207,122,53),"minecraft:blue_wool":(62,115,174),
        "minecraft:red_wool":(175,58,66),"minecraft:green_wool":(48,112,76),
        "minecraft:yellow_wool":(232,190,69),"minecraft:purple_wool":(124,67,159),
        "minecraft:cyan_wool":(41,148,158),"minecraft:white_wool":(246,244,233),
        "minecraft:amethyst_block":(149,99,177),"minecraft:sea_lantern":(193,229,218),
        "minecraft:gold_block":(239,193,65),"minecraft:bricks":(144,75,60),
        "minecraft:stone":(91,100,107),"minecraft:andesite":(116,126,132)
    }
    reverse={idx:state for state,idx in b.palette.items()}
    blocks=[]
    for idx,value in enumerate(b.blocks):
        if value:
            x=idx%W
            z=(idx//W)%L
            y=idx//(W*L)
            blocks.append((x+z,y,x,z,value))
    blocks.sort()
    ox=width/2
    oy=margin+H*vertical
    def shade(rgb,factor):
        return tuple(max(0,min(255,int(c*factor))) for c in rgb)
    for _,y,x,z,value in blocks:
        state=reverse[value]
        material=state.split("[",1)[0]
        color=colors.get(material,(157,170,181))
        sx=ox+(x-z)*tw/2
        sy=oy+(x+z)*th/2-y*vertical
        top=(sx,sy)
        right=(sx+tw/2,sy+th/2)
        bottom=(sx,sy+th)
        left=(sx-tw/2,sy+th/2)
        if x+1>=W or b.get(x+1,y,z)==0:
            drop=vertical
            draw.polygon([right,bottom,(bottom[0],bottom[1]+drop),(right[0],right[1]+drop)],fill=shade(color,.66))
        if z+1>=L or b.get(x,y,z+1)==0:
            drop=vertical
            draw.polygon([bottom,left,(left[0],left[1]+drop),(bottom[0],bottom[1]+drop)],fill=shade(color,.79))
        if y+1>=H or b.get(x,y+1,z)==0:
            draw.polygon([top,right,bottom,left],fill=color)
    draw.rectangle((0,0,width-1,height-1),outline=(42,61,78),width=4)
    image.save(path)



def glacier_waterfall(b,cx=165,cz=132):
    """Frozen cascade, sculpted cliff, blue-ice pool and a walk-in crystal cave."""
    lake_y=8
    rx,rz=14,10

    # Cut a shallow oval basin into the eastern foothill.
    for z in range(cz-rz-2,cz+rz+3):
        for x in range(cx-rx-2,cx+rx+3):
            q=((x-cx)/rx)**2+((z-cz)/rz)**2
            if q<=1.18:
                for y in range(lake_y+1,40):
                    b.set(x,y,z,"minecraft:air")
            if q<=1.0:
                b.set(x,lake_y-1,z,"minecraft:stone_bricks")
                if q>.82:
                    top="minecraft:packed_ice"
                elif (x*7+z*11)%7==0:
                    top="minecraft:ice"
                else:
                    top="minecraft:blue_ice"
                b.set(x,lake_y,z,top)
            elif q<=1.18:
                b.set(x,lake_y,z,"minecraft:snow_block")

    # Grow a rugged dark-stone escarpment behind the lake.
    for z in range(cz-19,cz+20):
        for x in range(cx+7,cx+31):
            ground=terrain_height_at(x,z)
            shape=max(0.0,1-abs(z-cz)/21)
            crest=22+int(5*shape)+int(2*math.sin(z*.43+x*.12))
            crest=max(ground,crest)
            for y in range(ground+1,crest+1):
                if y==crest:
                    block="minecraft:snow_block"
                elif y>=crest-2:
                    block="minecraft:andesite"
                elif (x+z+y)%11==0:
                    block="minecraft:packed_ice"
                else:
                    block="minecraft:stone"
                b.set(x,y,z,block)

    # A dramatic frozen curtain descending from the rock lip into the lake.
    face_x=cx+8
    for z in range(cz-8,cz+9):
        for y in range(lake_y+1,27):
            distance=abs(z-cz)
            if distance<=3:
                block="minecraft:blue_ice" if (y+z)%4 else "minecraft:ice"
            elif distance<=6:
                block="minecraft:packed_ice" if (y+z)%3 else "minecraft:blue_ice"
            else:
                block="minecraft:stone"
            b.set(face_x,y,z,block)
            if distance<=5 and (y+z)%5==0:
                b.set(face_x-1,y,z,"minecraft:ice")

    # The upper lip is irregular, with long icicles and frozen side channels.
    for z in range(cz-10,cz+11):
        b.set(face_x,27,z,"minecraft:snow_block")
        if abs(z-cz) in (4,7,9):
            b.fill(face_x-1,22-(abs(z-cz)%3),z,face_x,26,z,"minecraft:packed_ice")
        if z%3==0:
            b.set(face_x-1,25,z,"minecraft:sea_lantern")

    # Fan-shaped ice apron spreads the waterfall into the frozen lake.
    for step in range(1,9):
        x=face_x-step
        width=3+step
        for z in range(cz-width,cz+width+1):
            if abs(z-cz)<=width:
                b.set(x,lake_y,z,"minecraft:blue_ice" if (x+z)%4 else "minecraft:packed_ice")
    # Snowy boulders and pine clusters frame both banks.
    for x,z in [(cx-15,cz-8),(cx-15,cz+8),(cx+13,cz-13),(cx+16,cz+12)]:
        b.fill(x-2,lake_y+1,z-2,x+2,lake_y+3,z+2,"minecraft:stone")
        b.set(x,lake_y+4,z,"minecraft:snow_block")
        fir_tree(b,x,z,8,2,base_y=lake_y+4)

    # Carve a real chamber behind the eastern cliff, reached from a framed cave mouth.
    cave_cx=face_x+10
    cave_cz=cz+9
    for x in range(cave_cx-7,cave_cx+8):
        for z in range(cave_cz-7,cave_cz+8):
            for y in range(lake_y+1,20):
                q=((x-cave_cx)/7.0)**2+((z-cave_cz)/7.0)**2+((y-14)/5.0)**2
                if q<=1:
                    b.set(x,y,z,"minecraft:air")
    # Smooth frozen floor, crystal pillars, wall ribs and a soft light ceiling.
    b.fill(cave_cx-5,lake_y,cave_cz-5,cave_cx+5,lake_y,cave_cz+5,"minecraft:packed_ice")
    for x,z in [(cave_cx-4,cave_cz-3),(cave_cx+4,cave_cz-3),
                (cave_cx-4,cave_cz+3),(cave_cx+4,cave_cz+3)]:
        b.fill(x,lake_y+1,z,x,lake_y+4,z,"minecraft:amethyst_block")
        b.set(x,lake_y+5,z,"minecraft:sea_lantern")
    for z in range(cave_cz-5,cave_cz+6,2):
        b.set(cave_cx,lake_y+5,z,"minecraft:glowstone")
    # West-facing entrance arch framed in calcite and blue ice.
    entrance_x=face_x
    for z in (cave_cz-7,cave_cz+7):
        b.fill(entrance_x,lake_y+1,z,entrance_x,lake_y+8,z,"minecraft:calcite")
        b.set(entrance_x,lake_y+9,z,"minecraft:packed_ice")
    b.fill(entrance_x,lake_y+9,cave_cz-6,entrance_x,lake_y+9,cave_cz+6,"minecraft:packed_ice")
    b.fill(entrance_x,lake_y+10,cave_cz-4,entrance_x,lake_y+10,cave_cz+4,"minecraft:blue_ice")
    b.set(entrance_x-1,lake_y+5,cave_cz,"minecraft:sea_lantern")
    # A small crystal cluster makes the chamber a destination, not an empty hole.
    b.fill(cave_cx-1,lake_y+1,cave_cz,cave_cx+1,lake_y+1,cave_cz,"minecraft:amethyst_block")
    b.fill(cave_cx,lake_y+2,cave_cz-1,cave_cx,lake_y+6,cave_cz-1,"minecraft:amethyst_block")
    b.fill(cave_cx+2,lake_y+2,cave_cz+1,cave_cx+2,lake_y+5,cave_cz+1,"minecraft:amethyst_block")


def case_palace_approach(b,cx=90,cz=24):
    """Grand broad staircase, side buttresses and crystal lanterns for the case palace."""
    # The hall front is at z=cz+14. Descend from its raised floor toward the plaza.
    for z in range(cz+15,cz+39):
        desired=max(terrain_height_at(cx,z)+1,14-(z-(cz+15))//2)
        for x in range(cx-14,cx+15):
            ground=terrain_height_at(x,z)
            if desired>ground+1:
                b.fill(x,ground+1,z,x,desired-1,z,"minecraft:stone_bricks")
            state="minecraft:stone_brick_stairs[facing=north,half=bottom,shape=straight,waterlogged=false]"
            if (x-cx)%7==0:
                state="minecraft:polished_andesite"
            b.set(x,desired,z,state)
        # Side retaining walls with regular buttresses.
        for x in (cx-15,cx+15):
            ground=terrain_height_at(x,z)
            b.fill(x,ground+1,z,x,desired+1,z,"minecraft:stone_bricks")
            if z%4==0:
                b.fill(x-1,ground+1,z,x+1,desired,z,"minecraft:stone_bricks")
        if z%5==0:
            for x in (cx-16,cx+16):
                ground=terrain_height_at(x,z)
                b.fill(x,ground+1,z,x,ground+6,z,"minecraft:stripped_spruce_log[axis=y]")
                b.set(x,ground+7,z,"minecraft:lantern[hanging=false]")

    # Two monumental ice-crystal columns flank the upper landing.
    for x in (cx-18,cx+18):
        for z in (cz+17,cz+23):
            ground=terrain_height_at(x,z)
            b.fill(x-1,ground+1,z-1,x+1,ground+7,z+1,"minecraft:stone_bricks")
            b.fill(x,ground+8,z,x,ground+10,z,"minecraft:amethyst_block")
            b.set(x,ground+11,z,"minecraft:sea_lantern")
            b.fill(x-2,ground+1,z-2,x+2,ground+1,z+2,"minecraft:polished_andesite")


def street_cart(b,cx,cz,accent="minecraft:red_wool"):
    """Small timber market cart with crates, awning, barrels and lanterns."""
    b.fill(cx-4,2,cz-2,cx+4,2,cz+2,"minecraft:stone_bricks")
    b.fill(cx-3,3,cz-1,cx+3,4,cz+1,"minecraft:spruce_planks")
    # Wheels and axle.
    for x in (cx-3,cx+3):
        b.fill(x,3,cz-2,x,4,cz-2,"minecraft:dark_oak_fence")
        b.fill(x,3,cz+2,x,4,cz+2,"minecraft:dark_oak_fence")
        b.set(x,5,cz,"minecraft:lantern[hanging=false]")
    # Goods, counter and striped canopy.
    b.set(cx-2,5,cz,"minecraft:barrel[facing=up,open=false]")
    b.set(cx,5,cz,"minecraft:barrel[facing=up,open=false]")
    b.set(cx+2,5,cz,"minecraft:barrel[facing=up,open=false]")
    b.fill(cx-4,6,cz-2,cx+4,6,cz+2,accent)
    b.fill(cx-3,7,cz-1,cx+3,7,cz+1,"minecraft:snow")
    b.set(cx,8,cz,"minecraft:lantern[hanging=false]")


def lively_streets(b):
    """Small details that make the town feel inhabited without adding text signs."""
    # Two loaded timber carts, away from the widest walking lines.
    for x,z,accent in [(53,82,"minecraft:red_wool"),(127,98,"minecraft:green_wool")]:
        h=terrain_height_at(x,z)
        street_cart(PlacedBuilder(b,WORLD_OFFSET,WORLD_OFFSET,h-2),x,z,accent)

    # Firewood, barrels and warm window-side details beside the six homes.
    woodpiles=[(29,48),(151,48),(29,139),(151,139),(61,168),(123,168)]
    for i,(x,z) in enumerate(woodpiles):
        h=terrain_height_at(x,z)
        p=PlacedBuilder(b,WORLD_OFFSET,WORLD_OFFSET,h-2)
        p.fill(x-2,3,z-1,x+1,3,z+1,"minecraft:spruce_log[axis=x]")
        p.fill(x-2,4,z-1,x+1,4,z-1,"minecraft:spruce_log[axis=x]")
        p.set(x+2,3,z,"minecraft:barrel[facing=up,open=false]")
        p.set(x+2,4,z,"minecraft:lantern[hanging=false]")
        if i%2==0:
            p.set(x-3,3,z+2,"minecraft:flower_pot")
            p.set(x-3,4,z+2,"minecraft:flowering_azalea_leaves[persistent=true,distance=1]")

    # Raised timber arches over the two side streets, with warm hanging lanterns.
    for x in (34,168):
        for z in (78,102):
            h=terrain_height_at(x,z)
            p=PlacedBuilder(b,WORLD_OFFSET,WORLD_OFFSET,h-2)
            for dx in (-5,5):
                p.fill(x+dx,3,z-1,x+dx,12,z+1,"minecraft:stripped_spruce_log[axis=y]")
                p.set(x+dx,13,z,"minecraft:lantern[hanging=false]")
            p.fill(x-5,11,z-1,x+5,11,z+1,"minecraft:dark_oak_log[axis=x]")
            p.fill(x-4,12,z-1,x+4,12,z+1,"minecraft:spruce_planks")
            p.fill(x-3,13,z-1,x+3,13,z+1,"minecraft:snow_block")
            p.set(x,12,z,"minecraft:glowstone")



def frozen_fountain(b,cx=126,cz=58):
    """Ornate four-tier frozen fountain with an ice crown and lantern-lit basin."""
    # Lower octagonal basin and raised rim.
    b.disk(cx,cz,2,9,"minecraft:stone_bricks",inner=7)
    b.disk(cx,cz,3,7,"minecraft:packed_ice",inner=5)
    b.disk(cx,cz,3,5,"minecraft:blue_ice",inner=3)
    b.disk(cx,cz,4,3,"minecraft:sea_lantern",inner=1)
    # Four curved shoulders and stair-like rim details.
    for angle in range(0,360,45):
        a=math.radians(angle)
        x,z=round(cx+7*math.cos(a)),round(cz+7*math.sin(a))
        b.fill(x-1,4,z-1,x+1,5,z+1,"minecraft:stone_bricks")
        b.set(x,6,z,"minecraft:snow_block")
        lx,lz=round(cx+10*math.cos(a)),round(cz+10*math.sin(a))
        b.fill(lx,3,lz,lx,5,lz,"minecraft:polished_andesite")
        b.set(lx,6,lz,"minecraft:lantern[hanging=false]")
    # Tapered central ice column with quartz bands.
    for y,r in [(4,3),(5,3),(6,2),(7,2),(8,1),(9,1)]:
        b.disk(cx,cz,y,r,"minecraft:packed_ice")
    b.disk(cx,cz,10,2,"minecraft:quartz_block",inner=1)
    b.disk(cx,cz,11,1,"minecraft:blue_ice")
    b.set(cx,12,cz,"minecraft:sea_lantern")
    b.set(cx,13,cz,"minecraft:amethyst_block")
    # Four thin ice streams fall from the crown into the basin.
    for dx,dz in [(-2,0),(2,0),(0,-2),(0,2)]:
        b.fill(cx+dx,5,cz+dz,cx+dx,9,cz+dz,"minecraft:ice")
        b.set(cx+dx,10,cz+dz,"minecraft:packed_ice")
    # Snowy decorative rim and low crystal finials.
    for angle in range(0,360,30):
        a=math.radians(angle)
        x,z=round(cx+8*math.cos(a)),round(cz+8*math.sin(a))
        b.set(x,4,z,"minecraft:snow")
    b.set(cx-5,7,cz,"minecraft:amethyst_block")
    b.set(cx+5,7,cz,"minecraft:amethyst_block")
    b.set(cx,7,cz-5,"minecraft:amethyst_block")
    b.set(cx,7,cz+5,"minecraft:amethyst_block")


def glacier_bridge(b,cx=165,cz=132,length=19,deck_y=10):
    """Elevated timber-and-stone bridge across the frozen waterfall pool."""
    x1,x2=cx-length//2,cx+length//2
    # Stone abutments rise from the frozen banks.
    for x in (x1-1,x2+1):
        b.fill(x,3,cz-5,x,deck_y+1,cz+5,"minecraft:stone_bricks")
        b.fill(x-1,deck_y,cz-4,x+1,deck_y,cz+4,"minecraft:polished_andesite")
    b.fill(x1,deck_y,cz-2,x2,deck_y,cz+2,"minecraft:spruce_planks")
    b.fill(x1,deck_y+1,cz-2,x2,deck_y+1,cz-2,"minecraft:spruce_slab[type=top,waterlogged=false]")
    b.fill(x1,deck_y+1,cz+2,x2,deck_y+1,cz+2,"minecraft:spruce_slab[type=top,waterlogged=false]")
    # Curved-looking rail rhythm using posts, rails and hanging lanterns.
    for x in range(x1,x2+1,3):
        for z in (cz-3,cz+3):
            b.fill(x,deck_y+1,z,x,deck_y+4,z,"minecraft:stripped_spruce_log[axis=y]")
            b.set(x,deck_y+5,z,"minecraft:lantern[hanging=false]")
    b.fill(x1,deck_y+3,cz-3,x2,deck_y+3,cz-3,"minecraft:spruce_fence")
    b.fill(x1,deck_y+3,cz+3,x2,deck_y+3,cz+3,"minecraft:spruce_fence")
    # Stone midpoint pier and a blue-ice arch beneath the bridge.
    b.fill(cx-1,3,cz-1,cx+1,deck_y-1,cz+1,"minecraft:stone_bricks")
    b.fill(cx-2,deck_y-2,cz-2,cx+2,deck_y-2,cz+2,"minecraft:blue_ice")
    for x in (cx-2,cx+2):
        b.set(x,deck_y+4,cz,"minecraft:glowstone")


def crystal_hall_interior(b,cx=90,cz=24):
    """Finishing pass for the case palace: banners, wall ribs and ceiling chandeliers."""
    # Repeated timber ribs under the roof, with pale glass between them.
    for x in range(cx-20,cx+21,8):
        b.fill(x,7,cz-10,x,13,cz-10,"minecraft:dark_oak_log[axis=y]")
        b.fill(x,7,cz+10,x,13,cz+10,"minecraft:dark_oak_log[axis=y]")
        b.set(x,14,cz-10,"minecraft:lantern[hanging=false]")
        b.set(x,14,cz+10,"minecraft:lantern[hanging=false]")
    # High stained-glass rosette in the gable, visible from the entrance.
    for dx,dy,block in [
        (0,0,"minecraft:sea_lantern"),(-2,0,"minecraft:light_blue_stained_glass"),
        (2,0,"minecraft:light_blue_stained_glass"),(0,2,"minecraft:amethyst_block"),
        (0,-2,"minecraft:amethyst_block"),(-2,2,"minecraft:blue_ice"),
        (2,2,"minecraft:blue_ice"),(-2,-2,"minecraft:blue_ice"),
        (2,-2,"minecraft:blue_ice")
    ]:
        b.set(cx+dx,25+dy,cz+14,block)
    # Deep blue banners represented by vertical wool panels (no text).
    for x in (cx-21,cx-14,cx+14,cx+21):
        b.fill(x,8,cz+14,x,11,cz+14,"minecraft:blue_wool")
        b.set(x,12,cz+14,"minecraft:gold_block")
    # Five display bays get matching floor inlays and a soft halo.
    for sx in (cx-20,cx-10,cx,cx+10,cx+20):
        b.disk(sx,cz,4,4,"minecraft:calcite",inner=3)
        b.disk(sx,cz,5,2,"minecraft:polished_blackstone")
        b.set(sx,10,cz,"minecraft:sea_lantern")
    # Entry carpet-like path is deliberately block-based, with no unsupported carpet IDs.
    for z in range(cz+15,cz+22):
        for x in range(cx-3,cx+4):
            if (x+z)%2==0:
                b.set(x,5,z,"minecraft:blue_ice")


def sculpted_cliff_accents(b):
    """Rock strata, snow cornices and ice spikes on the four outer ridgelines."""
    for side in range(4):
        for n in range(8):
            t=n/7
            if side==0:
                x,z=24+round(t*132),20+round(2*math.sin(t*math.pi))
            elif side==1:
                x,z=24+round(t*132),203-round(3*math.sin(t*math.pi))
            elif side==2:
                x,z=20+round(3*math.sin(t*math.pi)),24+round(t*132)
            else:
                x,z=203-round(3*math.sin(t*math.pi)),24+round(t*132)
            base=terrain_height_at(x,z)
            # Stratified rock outcrops grow out of the slope.
            for j in range(3):
                px=x+(j-1)*2
                pz=z+((j%2)*2-1)
                h=terrain_height_at(px,pz)
                b.fill(px-1,max(2,h-2),pz-1,px+1,h,pz+1,
                       "minecraft:stone" if j%2==0 else "minecraft:andesite")
                b.set(px,h+1,pz,"minecraft:snow_block")
            # Long snow cornice and a few hanging icicles on the north/east faces.
            if side in (0,3):
                for dx in range(-2,3):
                    b.set(x+dx,base+1,z,"minecraft:snow_block")
                if n%2==0:
                    b.fill(x,base-3,z,x,base,z,"minecraft:packed_ice")
                    b.set(x,base+2,z,"minecraft:snow")



def build():
    b=Builder()
    build_terrain(b)
    local=PlacedBuilder(b,WORLD_OFFSET,WORLD_OFFSET,0)
    retaining_walls(local)
    connect_town_roads(local)

    # High mountain shoulders around the settlement, not detached corner decorations.
    ridges=MOUNTAINS
    sculpted_cliff_accents(local)
    for cx,cz,rx,rz,peak,seed in ridges:
        for i in range(12):
            t=i/11
            x=round(cx-rx*.82+rx*1.6*t)
            z=round(cz+rz*.42-((i%6)/5)*rz*.65 if i<6 else cz-rz*.23+((i-6)/5)*rz*.46)
            y=terrain_height_at(x,z)
            local.set(x,y+1,z,"minecraft:stone_brick_stairs[facing=north,half=bottom,shape=straight,waterlogged=false]")
            if i%4==0:
                local.set(x+2,y+2,z,"minecraft:lantern[hanging=false]")

    # Secondary focal point: a formal frozen fountain on the clock-tower terrace.

    # The ceremonial centre remains broad and mostly level; the town rises around it.
    christmas_tree(local)
    # A clear lower plaza ring with a star compass and decorative gift circle.
    local.disk(CX,CZ,2,21,"minecraft:polished_andesite")
    local.disk(CX,CZ,2,18,"minecraft:calcite",inner=17)
    local.disk(CX,CZ,2,14,"minecraft:packed_ice",inner=13)
    for direction in range(4):
        for step in range(8,28):
            if direction==0: x,z=CX,CZ-step
            elif direction==1: x,z=CX+step,CZ
            elif direction==2: x,z=CX,CZ+step
            else: x,z=CX-step,CZ
            local.set(x,2,z,"minecraft:quartz_block")
            if step%3==0:
                local.set(x,3,z,"minecraft:sea_lantern")

    # Case hall occupies its own raised north terrace.
    case_slots=[(70,24),(80,24),(90,24),(100,24),(110,24)]
    hall_level=terrace_level(90,24)
    crystal_hall(PlacedBuilder(b,WORLD_OFFSET,WORLD_OFFSET,hall_level-2),90,24,case_slots)
    crystal_hall_interior(PlacedBuilder(b,WORLD_OFFSET,WORLD_OFFSET,hall_level-2),90,24)
    case_palace_approach(local,90,24)

    # Six NPC shops each stand on a different raised side terrace.
    npc_slots=[(22,70),(22,90),(22,110),(159,70),(159,90),(159,110)]
    accents=["minecraft:red_wool","minecraft:green_wool","minecraft:blue_wool",
             "minecraft:yellow_wool","minecraft:purple_wool","minecraft:cyan_wool"]
    for i,(x,z) in enumerate(npc_slots):
        level=terrace_level(x,z)
        npc_shop(PlacedBuilder(b,WORLD_OFFSET,WORLD_OFFSET,level-2),
                 x,z,"west" if x<90 else "east",accents[i])

    # Distinct homes occupy stepped terraces at different elevations.
    homes=[
        (42,46,8,8,"inn","south"),
        (138,46,8,8,"bakery","south"),
        (42,137,8,8,"forge","north"),
        (138,137,8,8,"chapel","north"),
        (68,157,7,7,"library","north"),
        (112,157,10,8,"lodge","north")
    ]
    for x,z,hw,hd,style,front in homes:
        level=terrace_level(x,z)
        alpine_building(PlacedBuilder(b,WORLD_OFFSET,WORLD_OFFSET,level-2),
                        x,z,hw,hd,style,front)

    # The clock tower is placed on a separate shoulder above the main square.
    tower_level=terrace_level(114,52)
    clock_tower(PlacedBuilder(b,WORLD_OFFSET,WORLD_OFFSET,tower_level-2),114,52)

    # Four small winter market stalls on the lower plaza, separated from the main routes.
    for x,z,accent in [(60,64,"minecraft:red_wool"),(120,64,"minecraft:green_wool"),
                       (60,116,"minecraft:blue_wool"),(120,116,"minecraft:yellow_wool")]:
        market_stall(local,x,z,accent)

    # Frozen pond and timber bridge sit in the lower southern valley.
    frozen_pond(local,90,137)
    wooden_bridge(local,90,128,19)
    frozen_fountain(local,90,137)
    # Eastern glacier landmark: frozen waterfall, lake and walk-in crystal cave.
    glacier_waterfall(local,165,132)
    glacier_bridge(local,165,122,29,10)
    terrain_path(local,145,126,151,131,5,"minecraft:packed_ice")

    # Main arrival gate stands on its own raised landing; the spawn point is directly beyond it.
    gate_level=terrace_level(90,170)
    arrival_gate(PlacedBuilder(b,WORLD_OFFSET,WORLD_OFFSET,gate_level-2),90,170)

    # Stone terraces, gardens and benches give the plaza a human scale.
    for x,z in [(57,66),(123,66),(57,114),(123,114)]:
        winter_garden(local,x,z)
    for x,z,face in [
        (72,51,"south"),(108,51,"south"),(72,129,"north"),(108,129,"north"),
        (51,72,"east"),(129,72,"west"),(51,108,"east"),(129,108,"west"),
        (76,76,"north"),(104,76,"north"),(76,104,"south"),(104,104,"south")
    ]:
        bench(local,x,z,face)

    # Dense spruce groves grow on the true terrain surface and the forest apron.
    tree_positions=[
        (34,16,14),(48,18,12),(133,17,14),(148,16,12),
        (16,42,13),(165,42,14),(16,136,14),
        (34,164,13),(48,163,11),(133,164,12),(148,163,13),
        (34,84,12),(34,99,13),(147,84,12),(147,99,13),
        (61,43,9),(119,43,10),(61,137,9),(119,137,10),
        (15,90,13),(166,90,13),(90,15,12),(90,166,12),
        (-15,28,12),(-7,68,13),(-14,117,11),(-7,166,13),
        (188,28,13),(196,68,12),(188,117,14),(196,166,11),
        (30,-14,12),(78,-8,13),(126,-14,12),(170,-7,14),
        (30,188,12),(78,196,11),(126,188,13),(170,196,12)
    ]
    for i,(x,z,height) in enumerate(tree_positions):
        base_y=terrain_height_at(x,z)+1
        fir_tree(local,x,z,height,3+(i%2),base_y=base_y)

    # Snow drifts at the foot of the slopes, kept away from the playable roads.
    for x,z,rx,rz in [(29,48,4,3),(151,48,4,3),(29,135,4,3),(151,135,4,3),
                      (60,148,5,3),(121,148,5,3),(53,30,4,3),(128,30,4,3)]:
        h=terrain_height_at(x,z)
        snow_drift(PlacedBuilder(b,WORLD_OFFSET,WORLD_OFFSET,h-2),x,z,rx,rz,3)

    # Lived-in market details and timber arches along the side streets.
    lively_streets(local)

    # Lighting on low plaza level and on the stepped entrances to the raised quarters.
    for angle in range(0,360,15):
        a=math.radians(angle)
        lamp_post(local,round(CX+34*math.cos(a)),round(CZ+34*math.sin(a)),True)
    for x,z in [(42,58),(138,58),(42,126),(138,126),(90,151),(90,179)]:
        h=terrain_height_at(x,z)
        lamp_post(PlacedBuilder(b,WORLD_OFFSET,WORLD_OFFSET,h-2),x,z,True)
    for x in range(58,123,2):
        local.set(x,18,90,"minecraft:glowstone" if x%8==0 else "minecraft:chain")
    for z in range(57,124,2):
        local.set(90,18,z,"minecraft:glowstone" if z%8==0 else "minecraft:chain")

    metadata={
        "name":"Snowpine Winter Town",
        "minecraft_java":"1.21.4+",
        "world_folder":"Snowpine_Winter_Spawn",
        "dimensions":{"width":W,"height":H,"length":L},
        "world_spawn":{"x":90+WORLD_OFFSET,"y":BASE_Y+9,"z":162+WORLD_OFFSET},
        "world_border":{"center_x":W//2+WORLD_OFFSET,"center_z":L//2+WORLD_OFFSET,"diameter":224},
        "case_positions":[{"x":x+WORLD_OFFSET,"y":BASE_Y+20,"z":z+WORLD_OFFSET} for x,z in case_slots],
        "npc_positions":[
            {"x":(x+3 if x<90 else x-3)+WORLD_OFFSET,
             "y":BASE_Y+terrace_level(x,z)+5,
             "z":z+WORLD_OFFSET,
             "facing":"east" if x<90 else "west"} for x,z in npc_slots
        ],
        "features":[
            "multi-level alpine winter town with a lower civic square and raised residential terraces",
            "four large snowy mountain ridges with exposed stone faces and spruce forest",
            "six distinct homes on different elevation platforms",
            "separate raised glass-and-timber case hall with five display bays",
            "six individually decorated NPC shops on raised side streets",
            "market carts, timber street arches, firewood stacks, barrels and garden details",
            "architectural balconies, stone facade buttresses, roof finials and flower boxes",
            "glacier bridge, sculpted cliff strata, snow cornices and polished crystal hall interior",
            "glacier bridge, sculpted cliff strata, snow cornices and enhanced crystal hall interior",
            "stair roads, retaining walls, monumental case-hall staircase and terraced approaches",
            "house balconies, window boxes, timber buttresses and decorated gable crests",
            "clock tower, formal frozen fountain, frozen pond, eastern glacier waterfall and ice cave, timber bridge and grand arrival gate",
            "chunk-aligned 224x224 world footprint with snowy forest apron",
            "vanilla Overworld, Nether and End world generation outside the built-up hub"
        ],
        "notes":[
            "Vanilla blocks only; no resource pack required",
            "No text signs or exits to the ordinary survival world",
            "Keep this as a separate hub world; do not overwrite world, world_nether or world_the_end",
            "NPC and case interactions must be connected by server plugins"
        ],
        "palette_entries":len(b.palette),
        "non_air_blocks":sum(value!=0 for value in b.blocks)
    }
    archive=export_world(b,OUT)
    (OUT/"spawn_points.json").write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    preview_top(b,OUT/"winter_spawn_preview.png")
    preview_iso(b,OUT/"winter_spawn_preview_iso.png")
    return metadata,archive


if __name__=="__main__":
    meta,archive=build()
    print(json.dumps({**meta,"archive_bytes":archive.stat().st_size},ensure_ascii=False))
