import bpy, math, json, sys
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view as w2c
FPS=30; N=390
def ease(t,a,b):
    x=max(0,min(1,(t-a)/(b-a))); return x*x*(3-2*x)
# t: Abstand 4 -> 2.5 mm; Verlust 0 -> .45, zurueck, 0 -> 1.04
def state(t):
    gap=4.2-1.9*ease(t,6.4,7.5)
    a=ease(t,3.6,5.0); back=ease(t,6.3,7.0); b=ease(t,7.9,9.3)
    near=a*(1-back)+b
    loss=.45*a*(1-back)+1.04*b
    return gap,loss,near
R=2.0; BH=13.0; HW=9.5; D=5.0
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
def mat(name,col,rough,metal=0):
    m=bpy.data.materials.new(name); m.use_nodes=True
    b=m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*col,1); b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal
    return m,b
def implant():
    vs=[];fs=[];nt=72;nz=260;L=10.5
    for i in range(nz+1):
        z=-L*i/nz; p=-z
        core=1.72 if p<6 else 1.72-.75*((p-6)/(L-6))**1.3
        if p>L-.5: core*=math.sqrt(max(0.02,1-((p-(L-.5))/.5)**2))
        amp=.30*min(1,max(0,(p-1.1)/.5))*min(1,max(0,(L-.4-p)/.8))
        for j in range(nt):
            th=2*math.pi*j/nt; ph=(p/.85-j/nt)%1
            tri=max(0,1-abs(ph-.5)/.36)
            r=core+amp*tri
            if p<1.1: r=R-.02-(.28*max(0,(p-.8)/.3)) if p>.08 else R-.08+p
            vs.append((r*math.cos(th),r*math.sin(th),z))
    for i in range(nz):
        for j in range(nt):
            a=i*nt+j;b=i*nt+(j+1)%nt; fs.append((a,a+nt,b+nt,b))
    fs.append(tuple(range(nt))); fs.append(tuple(reversed(range(nz*nt,nz*nt+nt))))
    me=bpy.data.meshes.new('imp'); me.from_pydata(vs,[],fs); me.polygons.foreach_set('use_smooth',[True]*(len(fs)-2)+[False]*2)
    return me
def abut():
    prof=[(0,0),(1.45,0),(1.5,.5),(1.75,1.5),(1.6,1.75),(1.25,4.6),(1.1,4.8),(0,4.8)]
    vs=[];fs=[];nt=72
    for r,z in prof:
        for j in range(nt): vs.append((max(r,.001)*math.cos(2*math.pi*j/nt),max(r,.001)*math.sin(2*math.pi*j/nt),z))
    for i in range(len(prof)-1):
        for j in range(nt):
            a=i*nt+j;b=i*nt+(j+1)%nt; fs.append((a,b,b+nt,a+nt))
    me=bpy.data.meshes.new('ab'); me.from_pydata(vs,[],fs); me.polygons.foreach_set('use_smooth',[True]*len(fs)); return me
def crest(x,y,gap,loss,near):
    xi=gap/2+R; z=0
    # Krater seitlich ca. 1,35 mm, Kuppe zwischen den Implantaten = gemessener Verlust
    d=math.hypot(abs(x)-xi,y)-R
    depth=1.75*near
    k=max(0,1-max(0,d)/1.45); z=-depth*k*k*(3-2*k)
    u=max(0,min(1,(abs(x)-gap/2)/2.6)); z=min(z,-loss*(1-u*u*(3-2*u)))
    return z
NX=190;NY=36
def bone_co(gap,loss,near):
    co=[]
    for j in range(NY+1):
        y=D*j/NY
        for i in range(NX+1):
            x=-HW+2*HW*i/NX
            edge=min(1,(HW-abs(x))/.6); rr=-.35*(1-math.sqrt(max(0,1-(1-edge)**2)))
            co.append((x,y,crest(x,y,gap,loss,near)+rr+.03*math.sin(x*2.1+y)*math.cos(y*1.7)))
    n=len(co)
    for j in range(NY+1):
        y=D*j/NY
        for i in range(NX+1): co.append((-HW+2*HW*i/NX,y,-BH))
    return co
def bone_mesh():
    w=NX+1;n=w*(NY+1);f=[];mi=[]
    for j in range(NY):
        for i in range(NX):
            a=j*w+i; f.append((a,a+1,a+1+w,a+w)); mi.append(1)
    for i in range(NX):
        f.append((n+i,n+i+1,i+1,i)); mi.append(0)
        k=NY*w+i; f.append((k,k+1,n+k+1,n+k)); mi.append(1)
    for j in range(NY):
        a=j*w; f.append((a,a+w,n+a+w,n+a)); mi.append(0)
        a+=NX; f.append((a+w,a,n+a,n+a+w)); mi.append(0)
    me=bpy.data.meshes.new('bone'); me.from_pydata(bone_co(4.2,0,0),[],f); me.polygons.foreach_set('material_index',mi); 
    return me
def build():
    reset(); sc=bpy.context.scene; col=sc.collection
    spong,b=mat('spong',(.86,.77,.62),.75); nt=spong.node_tree; L=nt.links
    tc=nt.nodes.new('ShaderNodeTexCoord'); 
    no=nt.nodes.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value=1.1; no.inputs['Detail'].default_value=3
    mix=nt.nodes.new('ShaderNodeVectorMath'); mix.operation='MULTIPLY_ADD'; mix.inputs[1].default_value=(.9,.9,.9)
    L.new(tc.outputs['Object'],no.inputs['Vector']); L.new(no.outputs['Color'],mix.inputs[0]); L.new(tc.outputs['Object'],mix.inputs[2])
    vo=nt.nodes.new('ShaderNodeTexVoronoi'); vo.feature='F1'; vo.inputs['Scale'].default_value=1.75; L.new(mix.outputs[0],vo.inputs['Vector'])
    ra=nt.nodes.new('ShaderNodeValToRGB'); ra.color_ramp.elements[0].position=.16; ra.color_ramp.elements[0].color=(.30,.17,.09,1); ra.color_ramp.elements[1].position=.44; ra.color_ramp.elements[1].color=(.90,.82,.67,1)
    L.new(vo.outputs['Distance'],ra.inputs['Fac']); L.new(ra.outputs['Color'],b.inputs['Base Color'])
    bu=nt.nodes.new('ShaderNodeBump'); bu.inputs['Strength'].default_value=.8; bu.inputs['Distance'].default_value=.35
    L.new(vo.outputs['Distance'],bu.inputs['Height']); L.new(bu.outputs['Normal'],b.inputs['Normal'])
    cort,_=mat('cort',(.93,.87,.75),.5)
    me=bone_mesh(); me.materials.append(spong); me.materials.append(cort)
    bone=bpy.data.objects.new('bone',me); col.objects.link(bone)
    ti,_=mat('ti',(.33,.34,.37),.28,1); ab,_=mat('ab',(.045,.045,.05),.3,.6)
    mi=implant(); mi.materials.append(ti); ma=abut(); ma.materials.append(ab)
    ims=[]
    for s in(-1,1):
        o=bpy.data.objects.new('i',mi); col.objects.link(o); q=bpy.data.objects.new('a',ma); col.objects.link(q); q.parent=o; ims.append((s,o))
    def area(loc,size,e):
        l=bpy.data.lights.new('l','AREA'); l.energy=e; l.size=size; o=bpy.data.objects.new('l',l); o.location=loc; o.rotation_euler=(Vector((0,0,-4))-Vector(loc)).to_track_quat('-Z','Y').to_euler(); col.objects.link(o)
    area((-16,-22,18),9,5300); area((20,-16,4),12,1300); area((4,18,16),8,2500)
    w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(1,.95,.82,1); w.node_tree.nodes['Background'].inputs[1].default_value=.5
    c=bpy.data.cameras.new('c'); c.lens=70; c.sensor_fit='HORIZONTAL'; cam=bpy.data.objects.new('c',c); col.objects.link(cam); sc.camera=cam
    sc.render.engine='CYCLES'; cy=sc.cycles; cy.samples=6; cy.use_denoising=True; cy.denoiser='OPENIMAGEDENOISE'; cy.max_bounces=2; cy.use_adaptive_sampling=True
    sc.render.film_transparent=True; sc.render.resolution_x=800; sc.render.resolution_y=800; sc.render.use_persistent_data=True
    sc.view_settings.view_transform='Standard'; sc.render.image_settings.file_format='PNG'; sc.render.image_settings.color_mode='RGBA'; sc.render.image_settings.compression=10
    return sc,cam,bone,ims
def main(frames,out):
    sc,cam,bone,ims=build(); meta={}; last=None; lp=None
    for f in frames:
        t=f/FPS; gap,loss,near=state(t)
        for s,o in ims: o.location=(s*(gap/2+R),0,0); o.rotation_euler=(0,0,.4*s)
        co=bone_co(gap,loss,near); bone.data.vertices.foreach_set('co',[v for p in co for v in p]); bone.data.update()
        ang=math.radians(-24+ 24*ease(t,0,3.4))
        zoom=ease(t,2.4,3.8); dist=62-17*zoom; el=math.radians(17-3*zoom); tgt=Vector((0,1,-3.6+1.5*zoom))
        cam.location=tgt+Vector((math.sin(ang)*math.cos(el)*dist,-math.cos(ang)*math.cos(el)*dist,math.sin(el)*dist))
        cam.rotation_euler=(tgt-cam.location).to_track_quat('-Z','Y').to_euler()
        bpy.context.view_layer.update()
        P=lambda x,y,z:(lambda v:(v.x*1080,(1-v.y)*1080))(w2c(sc,cam,Vector((x,y,z))))
        g=gap/2
        meta[f]=dict(gap=gap,loss=loss,l=P(-g,-.1,0),r=P(g,-.1,0),lt=P(-g,-2.05,1.1),rt=P(g,-2.05,1.1),c0=P(0,-.05,0),c1=P(0,-.05,-loss),bl=P(-g-1,-.05,0),br=P(g+1,-.05,0))
        key=(gap,loss,near,ang,zoom)
        if key==last: import shutil; shutil.copy(lp,f'{out}/{f:04d}.png'); continue
        last=key; lp=f'{out}/{f:04d}.png'
        sc.render.filepath=f'{out}/{f:04d}.png'; bpy.ops.render.render(write_still=True)
    json.dump(meta,open(f'{out}/meta_{frames[0]}.json','w'))
if __name__=='__main__':
    a,b,s=map(int,sys.argv[1:4]); main(list(range(a,b,s)),sys.argv[4])
