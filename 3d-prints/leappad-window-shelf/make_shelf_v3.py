import trimesh, numpy as np
from shapely.geometry import Polygon
from trimesh.creation import cylinder, cone, extrude_polygon
D=18.0; H=57.5; LEAN=1.35
W=66.0; T=5.0; PY=90.0; LIP=3.0; LH=8.0; PX=56.0
DEPTH=2.0+PY+LIP; AT=5.0; AH=45.0
face_bot=D-LEAN*AH/H
def side(poly,x0,x1):
    # poly in (y,z); extrude along x
    m=extrude_polygon(Polygon(poly),x1-x0)  # in XY plane, height along Z
    # map: X->y, Y->z, Z->x
    m.apply_transform(np.array([[0,0,1,x0],[1,0,0,0],[0,1,0,0],[0,0,0,1]]))
    return m
parts=[]
body=[(0,0),(DEPTH,0),(DEPTH,T),(0,T)]
parts.append(side(body,-W/2,W/2))
parts.append(side([(DEPTH-LIP,T),(DEPTH,T),(DEPTH,T+LH),(DEPTH-LIP,T+LH)],-W/2,W/2))
sw=(W-PX)/2
for a,b in ((-W/2,-W/2+sw),(W/2-sw,W/2)):
    parts.append(side([(0,T),(DEPTH,T),(DEPTH,T+LH),(0,T+LH)],a,b))
parts.append(side([(D,0),(D+AT,0),(D+AT,-AH),(face_bot,-AH)],-W/2,W/2))
for gx in (-W/2+2.5, W/2-2.5):
    parts.append(side([(D+AT-0.5,0),(DEPTH,0),(D+AT-0.5,-AH+5)],gx-2.5,gx+2.5))
m=trimesh.boolean.union(parts,engine='manifold')
R=trimesh.transformations.rotation_matrix(-np.pi/2,[1,0,0])
for sx in (-15,15):
    h=cylinder(radius=2.1,height=40,sections=48); h.apply_transform(R); h.apply_translation([sx,D+AT,-25])
    cs=cone(radius=4.3,height=4.3,sections=48); cs.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[1,0,0])); cs.apply_translation([sx,D+AT+0.01,-25])
    m=trimesh.boolean.difference([m,h,cs],engine='manifold')
print(m.is_watertight, m.bounds, round(m.volume/1000,1),'cm3')
m.export('/tmp/shelf/shelf3.stl')
