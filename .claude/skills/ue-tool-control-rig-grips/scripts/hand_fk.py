"""hand_fk.py: forward kinematics of one hand from a dumped skeleton (references/grip-design.md sections 1-2). The dump has one line per
bone: <key> <idx> <parent> lt x y z lq x y z w ct x y z cq x y z w cs s  (local and component-space translation/rotation; keys
hand, f<finger><joint> with finger 0 = thumb .. 4 = little, joint 0..2). Bend = extra rotation about the measured bend axis
(env BEND_AXIS: the local axis a positive turn about which CLOSES a finger joint, e.g. -z on 3ds Max Bip01 (the default), -x on
the UE-named CC0 mannequin; measure it, GripHand.cpp logs it). Env HANDDUMP = the dump (default handdump_example.txt beside this file).
Run it alone to print joint positions and a test bend; check them against the dump's ct before designing anything."""
import math, os, numpy as np
_AX = {'x': [1, 0, 0], 'y': [0, 1, 0], 'z': [0, 0, 1]}
def axis_env(name, default):
    v = os.environ.get(name, default).strip().lower()
    return np.array(_AX[v[-1]], float) * (-1.0 if v.startswith('-') else 1.0)
BEND = axis_env('BEND_AXIS', '-z')        # a positive turn about BEND closes a finger joint
THUMB = axis_env('THUMB_AXIS', 'z')       # the thumb's hinge axis (keypinch.py; its sign is free: the optimiser picks it)
def qmul(a,b):
    x1,y1,z1,w1=a; x2,y2,z2,w2=b
    return np.array([w1*x2+x1*w2+y1*z2-z1*y2, w1*y2-x1*z2+y1*w2+z1*x2, w1*z2+x1*y2-y1*x2+z1*w2, w1*w2-x1*x2-y1*y2-z1*z2])
def qrot(q,v):
    u=q[:3]; w=q[3]; return v+2*np.cross(u,np.cross(u,v)+w*v)
def qaxis(ax,deg):
    ax=np.asarray(ax,float); ax=ax/np.linalg.norm(ax); h=math.radians(deg)/2
    return np.append(ax*math.sin(h), math.cos(h))
def qinv(q): return np.array([-q[0],-q[1],-q[2],q[3]])
B={}
for ln in open(os.environ.get('HANDDUMP', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'handdump_example.txt'))):
    a=ln.split()
    if not a: continue
    f=lambda k,n: np.array([float(x) for x in a[a.index(k)+1:a.index(k)+1+n]])
    B[a[0]]=dict(lt=f('lt',3),lq=f('lq',4),ct=f('ct',3),cq=f('cq',4))
# hand-local FK: hand at origin, identity
def chain(d, ang, base=None):
    """d finger; ang[j] = extra bend (deg, negative closes: a turn of -ang about BEND) on top of the dumped local rot; base: quat for j0 replacing dumped"""
    pos=np.zeros(3); q=np.array([0,0,0,1.])
    out=[]
    for j in range(3):
        b=B['f%d%d'%(d,j)]
        lq=b['lq'] if not (j==0 and base is not None) else base
        pos=pos+qrot(q,b['lt']); q=qmul(q,qmul(lq,qaxis(BEND,-ang[j])))
        out.append((pos.copy(),q.copy()))
    p1,p2=out[1][0],out[2][0]
    tip=p2+(p2-p1)*0.85
    return out,tip
if __name__=='__main__':
    for d in range(5):
        o,t=chain(d,[0,0,0])
        print(d,[np.round(p,2) for p,_ in o],'tip',np.round(t,2))
    for s in (1,-1):
        o,t=chain(2,[30*s,30*s,30*s]); print('middle bend',30*s,'tip',np.round(t,2))
    o,t=chain(0,[0,-30,-30]); print('thumb -30',np.round(t,2))
