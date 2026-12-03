import random, math
random.seed(7)
S=0.9; h=S/2; pt=0.022; fb=0.075; ft=0.032
ph=(S-0.06)/5
L=[]
L.append("# Weathered wooden cargo crate (generated): plank walls with gaps, framed edges, braces, steel corner caps, nails")
L.append(f'inner = box({S-0.06:.4f}, {S-0.06:.4f}, {S-0.06:.4f}, z0=0.03) | mat("crate_inner", color=(0.18, 0.13, 0.08), metallic=0.0, roughness=0.95)')
po=h-0.03-pt/2+0.002
parts=[]
for side in range(4):
    for i in range(5):
        z=0.03+ph*(i+0.5)+random.uniform(-0.003,0.003)
        tilt=random.uniform(-0.6,0.6); bow=random.uniform(-0.002,0.002)
        hh=ph-0.012+random.uniform(-0.004,0.002)
        if side==0: parts.append(f"box({pt}, {S-0.07:.4f}, {hh:.4f}) | rot({tilt:.2f}, 0, 0) | move({po+bow:.4f}, 0, {z:.4f})")
        if side==1: parts.append(f"box({pt}, {S-0.07:.4f}, {hh:.4f}) | rot({tilt:.2f}, 0, 0) | move({-po+bow:.4f}, 0, {z:.4f})")
        if side==2: parts.append(f"box({S-0.07:.4f}, {pt}, {hh:.4f}) | rot(0, {tilt:.2f}, 0) | move(0, {po+bow:.4f}, {z:.4f})")
        if side==3: parts.append(f"box({S-0.07:.4f}, {pt}, {hh:.4f}) | rot(0, {tilt:.2f}, 0) | move(0, {-po+bow:.4f}, {z:.4f})")
for i in range(5):
    y=-2*ph+ph*i+random.uniform(-0.003,0.003); hh=ph-0.012+random.uniform(-0.004,0.002)
    tilt=random.uniform(-0.6,0.6)
    parts.append(f"box({S-0.07:.4f}, {hh:.4f}, {pt}) | rot({tilt:.2f}, 0, 0) | move(0, {y:.4f}, {S-0.03-pt/2+0.002:.4f})")
L.append("planks = "+parts[0])
for p in parts[1:]: L.append(f"  | add({p})")
L.append('  | mat("crate_planks", color=(0.45, 0.33, 0.20), metallic=0.0, roughness=0.85)')
e=h-fb/2+0.004
L.append(f"frame = box({fb}, {fb}, {S}, at=[({e:.4f}, {e:.4f}, {h}), ({-e:.4f}, {e:.4f}, {h}), ({e:.4f}, {-e:.4f}, {h}), ({-e:.4f}, {-e:.4f}, {h})])")
L.append(f"  | add(box({S}, {fb}, {fb}, at=[(0, {e:.4f}, {fb/2}), (0, {-e:.4f}, {fb/2}), (0, {e:.4f}, {S-fb/2}), (0, {-e:.4f}, {S-fb/2})]))")
L.append(f"  | add(box({fb}, {S-2*fb+0.01:.4f}, {fb}, at=[({e:.4f}, 0, {fb/2}), ({-e:.4f}, 0, {fb/2}), ({e:.4f}, 0, {S-fb/2}), ({-e:.4f}, 0, {S-fb/2})]))")
L.append("  | bevel(sharp, 0.005)")
L.append('  | mat("crate_frame", color=(0.40, 0.29, 0.17), metallic=0.0, roughness=0.85)')
dl=math.sqrt(2)*(S-2*fb)-0.05
bo=h-0.03+ft/2
L.append(f"braces = box({ft}, {dl:.4f}, {fb*0.9:.4f}) | rot(45, 0, 0) | move({bo:.4f}, 0, {h})")
L.append(f"  | add(box({ft}, {dl:.4f}, {fb*0.9:.4f}) | rot(-45, 0, 0) | move({-bo:.4f}, 0, {h}))")
L.append(f"  | add(box({dl:.4f}, {ft}, {fb*0.9:.4f}) | rot(0, 45, 0) | move(0, {bo:.4f}, {h}))")
L.append(f"  | add(box({dl:.4f}, {ft}, {fb*0.9:.4f}) | rot(0, -45, 0) | move(0, {-bo:.4f}, {h}))")
L.append('  | mat("crate_frame", color=(0.40, 0.29, 0.17), metallic=0.0, roughness=0.85)')
cw=0.13; ct=0.006; o=h+0.004; q=o+ct-cw/2
caps=[]
for z in (cw/2-ct, S+ct-cw/2):
    for sx in (1,-1):
        for sy in (1,-1):
            caps.append(f"box({cw}, {cw}, {cw}, at=({sx*q:.4f}, {sy*q:.4f}, {z:.4f}))")
L.append("caps = "+caps[0])
for c in caps[1:]: L.append(f"  | add({c})")
L.append(f"  | cut(box({2*o:.4f}, {2*o:.4f}, {S}, z0=0))")
L.append('  | mat("crate_steel", color=(0.25, 0.25, 0.26), metallic=0.9, roughness=0.5)')
nx=[]; ny=[]; nz=[]
for i in range(5):
    z=0.03+ph*(i+0.5)
    if z<0.13 or z>S-0.13: continue
    for s in (1,-1):
        for t in (1,-1):
            nx.append(f"({s*(o+0.001):.4f}, {t*e:.4f}, {z:.4f})")
            ny.append(f"({t*e:.4f}, {s*(o+0.001):.4f}, {z:.4f})")
for z in (0.045, S-0.045):
    for s in (1,-1):
        for t in (1,-1):
            nx.append(f"({s*(o+ct+0.001):.4f}, {t*(o-0.045):.4f}, {z:.4f})")
            ny.append(f"({t*(o-0.045):.4f}, {s*(o+ct+0.001):.4f}, {z:.4f})")
for s in (1,-1):
    for t in (1,-1):
        nz.append(f"({s*(o-0.045):.4f}, {t*(o-0.045):.4f}, {S+ct+0.001:.4f})")
L.append(f"nails = cyl(0.0085, 0.006, segs=10, axis=x, at=[{', '.join(nx)}])")
L.append(f"  | add(cyl(0.0085, 0.006, segs=10, axis=y, at=[{', '.join(ny)}]))")
L.append(f"  | add(cyl(0.0085, 0.006, segs=10, at=[{', '.join(nz)}]))")
L.append('  | mat("crate_nails", color=(0.2, 0.2, 0.2), metallic=0.9, roughness=0.5)')
open('crate.forma','w').write("\n".join(L)+"\n")
