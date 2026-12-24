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
W = L = 192
H = 64
CX = CZ = 90
BASE_Y = 64


class Builder:
    def __init__(self):
        self.W, self.H, self.L = W, H, L
        self.palette = {"minecraft:air": 0}
        self.blocks = array("I", [0]) * (W * H * L)
        self.spawn = (CX, BASE_Y + 5, 162)
        self.border_center = (CX, CZ)
        self.border_size = 360.0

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




class OffsetBuilder:
    """Apply a vertical offset to a local building while writing into the same world."""
    def __init__(self, base, offset):
        self.base=base
        self.offset=offset
    def set(self,x,y,z,block):
        self.base.set(x,y+self.offset,z,block)
    def fill(self,x1,y1,z1,x2,y2,z2,block):
        self.base.fill(x1,y1+self.offset,z1,x2,y2+self.offset,z2,block)
    def disk(self,cx,cz,y,radius,block,inner=0):
        self.base.disk(cx,cz,y+self.offset,radius,block,inner)
    def path(self,x1,z1,x2,z2,width=11,block="minecraft:calcite"):
        self.base.path(x1,z1,x2,z2,width,block)


TERRACES = [
    (90,24,27,15,7,10),
    (24,90,9,38,5,8),
    (168,90,9,38,7,10),
    (42,46,11,11,8,12),
    (138,46,11,11,9,14),
    (42,137,11,11,7,10),
    (138,137,11,11,10,16),
    (68,157,10,9,6,8),
    (112,157,13,9,8,12),
    (90,170,15,8,4,7),
]
MOUNTAINS = [
    (18,18,21,22,23,1),
    (174,18,20,22,25,2),
    (18,174,21,21,22,3),
    (174,174,20,21,24,4),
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


def ground_and_roads(b):
    build_terrain(b)

    # Snowy alpine valley, a calm town centre and uneven outer terrain.
    for z in range(L):
        for x in range(W):
            edge=min(x,z,W-1-x,L-1-z)
            b.set(x,0,z,"minecraft:bedrock")
            b.set(x,1,z,"minecraft:stone_bricks")
            b.set(x,2,z,"minecraft:snow_block")
            if edge<3 and (x+z)%2==0:
                b.set(x,3,z,"minecraft:snow")

    # The civic square is an octagonal composition, not a featureless circle.
    for z in range(CZ-37,CZ+38):
        for x in range(CX-37,CX+38):
            dx,dz=abs(x-CX),abs(z-CZ)
            d=max(dx,dz)+0.23*min(dx,dz)
            if d<=36:
                if d>=33:
                    block="minecraft:stone_bricks"
                elif 27<=d<=29:
                    block="minecraft:packed_ice"
                elif 24<=d<=25:
                    block="minecraft:polished_andesite"
                elif (x//3+z//3)%2:
                    block="minecraft:calcite"
                else:
                    block="minecraft:polished_andesite"
                b.set(x,2,z,block)

    # Central medallion and four compass arms in quartz and sea lanterns.
    b.disk(CX,CZ,2,18,"minecraft:polished_andesite")
    b.disk(CX,CZ,2,15,"minecraft:calcite",inner=14)
    b.disk(CX,CZ,2,12,"minecraft:packed_ice",inner=11)
    b.disk(CX,CZ,2,8,"minecraft:stone_bricks",inner=7)
    b.disk(CX,CZ,2,5,"minecraft:sea_lantern")
    for direction in range(4):
        for step in range(8,27):
            if direction==0: x,z=CX,CZ-step
            elif direction==1: x,z=CX+step,CZ
            elif direction==2: x,z=CX,CZ+step
            else: x,z=CX-step,CZ
            b.set(x,2,z,"minecraft:quartz_block")
            if step%3==0:
                b.set(x,3,z,"minecraft:sea_lantern")

    # Broad paved avenues connect the entrance, hall, homes and NPC lanes.
    for end in [(90,40),(90,165),(40,90),(140,90)]:
        b.path(CX,CZ,end[0],end[1],11,"minecraft:calcite")
        b.path(CX,CZ,end[0],end[1],1,"minecraft:packed_ice")
    for x in (34,147):
        b.path(x,57,x,123,7,"minecraft:stone_bricks")
    for z in (70,90,110):
        b.path(29,z,34,z,5,"minecraft:calcite")
        b.path(147,z,152,z,5,"minecraft:calcite")
    for x in (42,138):
        b.path(x,58,x,65,7,"minecraft:calcite")
        b.path(x,126,x,133,7,"minecraft:calcite")
    b.path(42,65,138,65,7,"minecraft:stone_bricks")
    b.path(42,130,138,130,7,"minecraft:stone_bricks")
    b.path(72,152,108,152,7,"minecraft:stone_bricks")
    b.path(90,145,90,165,7,"minecraft:calcite")

    # A stone border and lantern plinths frame the outer village.
    for x in range(8,W-8,8):
        for z in (7,L-8):
            b.fill(x-1,3,z-1,x+1,4,z+1,"minecraft:stone_bricks")
            b.set(x,5,z,"minecraft:lantern[hanging=false]")
    for z in range(15,L-15,8):
        for x in (7,W-8):
            b.fill(x-1,3,z-1,x+1,4,z+1,"minecraft:stone_bricks")
            b.set(x,5,z,"minecraft:lantern[hanging=false]")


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

    # Triangular gable walls and steep pitched roof with snow lines.
    for rise in range(hw+1):
        left,right=cx-hw+rise,cx+hw-rise
        y=12+rise
        for x in range(left,right+1):
            b.set(x,y,z1,wall)
            b.set(x,y,z2,wall)
        if rise in (2,4,6):
            b.set(cx,y,z1,glass)
            b.set(cx,y,z2,glass)
        rx_l,rx_r=cx-hw-1+rise,cx+hw+1-rise
        roof_y=13+rise
        for z in range(z1-2,z2+3):
            block_l=f"minecraft:spruce_stairs[facing=east,half=bottom,shape=straight,waterlogged=false]"
            block_r=f"minecraft:spruce_stairs[facing=west,half=bottom,shape=straight,waterlogged=false]"
            b.set(rx_l,roof_y,z,block_l)
            b.set(rx_r,roof_y,z,block_r)
            if rise in (0,2,4,6):
                b.set(rx_l,roof_y+1,z,"minecraft:snow")
                b.set(rx_r,roof_y+1,z,"minecraft:snow")
    b.fill(cx-1,13+hw,cz-1,cx+1,13+hw,cz+1,"minecraft:dark_oak_log[axis=z]")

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
    for rise in range(6):
        y=12+rise
        lx,rx=cx-7+rise,cx+7-rise
        for z in range(z1-1,z2+2):
            b.set(lx,y,z,"minecraft:spruce_stairs[facing=east,half=bottom,shape=straight,waterlogged=false]")
            b.set(rx,y,z,"minecraft:spruce_stairs[facing=west,half=bottom,shape=straight,waterlogged=false]")
            if rise in (0,2,4):
                b.set(lx,y+1,z,"minecraft:snow")
                b.set(rx,y+1,z,"minecraft:snow")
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
    # Tall gabled roof; each side is a full continuous sloped plane.
    for rise in range(hd+1):
        y=14+rise
        front_z=cz-hd-1+rise
        back_z=cz+hd+1-rise
        b.fill(x1-2,y,front_z,x2+2,y,front_z,"minecraft:spruce_planks")
        b.fill(x1-2,y,back_z,x2+2,y,back_z,"minecraft:spruce_planks")
        if rise in (0,3,6,9,12):
            b.fill(x1-2,y+1,front_z,x2+2,y+1,front_z,"minecraft:snow")
            b.fill(x1-2,y+1,back_z,x2+2,y+1,back_z,"minecraft:snow")
    b.fill(cx-1,14+hd,cz-1,cx+1,14+hd,cz+1,"minecraft:dark_oak_log[axis=x]")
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


def build():
    b=Builder()
    ground_and_roads(b)

    # Four mountain ridges sit beyond the town blocks and give it a natural skyline.
    ridges=[(18,18,16,17,19,1),(163,18,16,17,20,2),
            (18,163,16,17,18,3),(163,163,16,17,19,4)]
    for spec in ridges:
        snowy_ridge(b,*spec)
    for i,(cx,cz,rx,rz,peak,seed) in enumerate(ridges):
        # A stepped trail and spruce lookout on each high shoulder.
        for n in range(14):
            t=n/13
            x=round(cx-rx*.82+rx*1.55*t)
            z=round(cz+rz*.42-((n%7)/6)*rz*.58 if n<7 else cz-rz*.16+((n-7)/6)*rz*.3)
            y=ridge_height(cx,cz,rx,rz,peak,x,z)
            b.set(x,y,z,"minecraft:stone_brick_stairs[facing=north,half=bottom,shape=straight,waterlogged=false]")
            if n%4==0: b.set(x+2,y+1,z,"minecraft:lantern[hanging=false]")

    # Landmark lookout on the north-east ridge.
    b.fill(159,21,14,167,21,22,"minecraft:stone_bricks")
    for x in (160,166):
        for z in (15,21):
            b.fill(x,22,z,x,27,z,"minecraft:spruce_fence")
            b.set(x,28,z,"minecraft:lantern[hanging=false]")
    b.fill(160,25,15,166,25,21,"minecraft:spruce_planks")
    b.fill(161,26,16,165,26,20,"minecraft:snow_block")

    # Four distinct residential landmarks around the square.
    alpine_building(b,42,46,8,8,"inn","south")
    alpine_building(b,138,46,8,8,"bakery","south")
    alpine_building(b,42,137,8,8,"forge","north")
    alpine_building(b,138,137,8,8,"chapel","north")
    alpine_building(b,68,157,7,7,"library","north")
    alpine_building(b,112,157,10,8,"lodge","north")

    # Glass-and-timber case hall occupies the north end of the ceremonial avenue.
    case_slots=[(70,24),(80,24),(90,24),(100,24),(110,24)]
    crystal_hall(b,90,24,case_slots)

    # Six separate NPC shops face inward to their own side street.
    npc_slots=[(22,70),(22,90),(22,110),(159,70),(159,90),(159,110)]
    accents=["minecraft:red_wool","minecraft:green_wool","minecraft:blue_wool",
             "minecraft:yellow_wool","minecraft:purple_wool","minecraft:cyan_wool"]
    for i,(x,z) in enumerate(npc_slots):
        npc_shop(b,x,z,"west" if x<90 else "east",accents[i])

    # Four market kiosks, a clock tower and a seasonal pond.
    market_stall(b,61,64,"minecraft:red_wool")
    market_stall(b,119,64,"minecraft:green_wool")
    market_stall(b,61,116,"minecraft:blue_wool")
    market_stall(b,119,116,"minecraft:yellow_wool")
    clock_tower(b,114,52)
    frozen_pond(b,90,137)
    wooden_bridge(b,90,137,19)

    # A large open-air arrival arch at the southern edge.
    arrival_gate(b,90,170)

    # Giant Christmas tree and its gift circle form the centre of the composition.
    christmas_tree(b)

    # Winter gardens and seating soften the spaces between the buildings.
    for cx,cz in [(31,64),(149,64),(31,119),(149,119),(68,43),(112,43),(68,137),(112,137)]:
        winter_garden(b,cx,cz)
    for x,z,face in [
        (72,51,"south"),(108,51,"south"),(72,129,"north"),(108,129,"north"),
        (51,72,"east"),(129,72,"west"),(51,108,"east"),(129,108,"west"),
        (75,75,"north"),(105,75,"north"),(75,105,"south"),(105,105,"south")
    ]:
        bench(b,x,z,face)

    # Layered fir groves around the town and along the foothills.
    trees=[
        (34,16,14),(48,18,12),(133,17,14),(148,16,12),
        (16,42,13),(165,42,14),(16,136,14),(165,136,12),
        (34,164,13),(48,163,11),(133,164,12),(148,163,13),
        (34,84,12),(34,99,13),(147,84,12),(147,99,13),
        (61,43,9),(119,43,10),(61,137,9),(119,137,10),
        (15,90,13),(166,90,13),(90,15,12),(90,166,12)
    ]
    for i,(x,z,h) in enumerate(trees):
        base=2
        for cx,cz,rx,rz,peak,seed in ridges:
            if ((x-cx)/rx)**2+((z-cz)/rz)**2<1:
                base=max(base,ridge_height(cx,cz,rx,rz,peak,x,z))
        fir_tree(b,x,z,h,3+(i%2),base)

    # Snow drifts, lantern lines and small decorative clusters.
    for cx,cz,rx,rz in [
        (28,48,4,3),(152,48,4,3),(29,135,4,3),(151,135,4,3),
        (60,148,5,3),(121,148,5,3),(53,30,4,3),(128,30,4,3)
    ]:
        snow_drift(b,cx,cz,rx,rz,3)

    for angle in range(0,360,15):
        a=math.radians(angle)
        lamp_post(b,round(CX+34*math.cos(a)),round(CZ+34*math.sin(a)),True)
    for x,z in [(90,41),(90,139),(41,90),(139,90),(49,49),(131,49),(49,131),(131,131),
                (34,60),(34,120),(147,60),(147,120),(90,155),(90,180)]:
        lamp_post(b,x,z,True)
    for x,z,variant in [(52,65,1),(128,65,0),(52,115,0),(128,115,1)]:
        flower_planter(b,x,z,3,variant)

    # Warm strings of lights over the two main approaches.
    for x in range(58,123,2):
        b.set(x,18,90,"minecraft:glowstone" if x%8==0 else "minecraft:chain")
    for z in range(57,124,2):
        b.set(90,18,z,"minecraft:glowstone" if z%8==0 else "minecraft:chain")

    metadata={
        "name":"Snowpine Winter Town",
        "minecraft_java":"1.21.4+",
        "world_folder":"Snowpine_Winter_Spawn",
        "dimensions":{"width":W,"height":H,"length":L},
        "world_spawn":{"x":90,"y":68,"z":162},
        "world_border":{"center_x":90,"center_z":90,"diameter":174},
        "case_positions":[{"x":x,"y":70,"z":z} for x,z in case_slots],
        "npc_positions":[{"x":x+4 if x<90 else x-4,"y":68,"z":z,
                           "facing":"east" if x<90 else "west"} for x,z in npc_slots],
        "features":[
            "large patterned alpine town square and giant decorated Christmas tree",
            "four high snowy mountain ridges and foothill spruce forests",
            "six distinct alpine buildings with individual facades",
            "grand enclosed crystal case hall with five plinth bays",
            "six individual NPC shops facing the square",
            "four colourful winter market kiosks",
            "clock tower, frozen pond, timber bridge and grand arrival gate",
            "raised gardens, benches, lantern lines and snow drifts",
            "normal vanilla terrain generation outside the hub area"
        ],
        "notes":[
            "Vanilla blocks only; no resource pack required",
            "No text signs or exits to the ordinary survival world",
            "Load this as a separate hub world; keep world, world_nether and world_the_end unchanged",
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
