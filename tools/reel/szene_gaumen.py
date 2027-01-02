# 3D-Szene "Greater palatine artery" fuer @oralsurgery.knowledge
# Aufruf: blender -b -P palate_scene.py -- <ausgabeordner> [start ende schritt breite samples]
import bpy, math, json, sys, os, time
import numpy as np
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view as w2c
FPS=30; N=450; A=17.0; B=37.0; PW=2.6
def ease(t,a,b):
    x=max(0,min(1,(t-a)/(b-a))); return x*x*(3-2*x)
def mixv(t): # Gewoelbe: Hoehe und Abstand
    e1=ease(t,5.9,6.9); e2=ease(t,8.5,9.5); e3=ease(t,11.1,12.1)
    H=9+5*e1+5*e2-10*e3; D=7+5*e1+5*e2-10*e3
    return H,D
def profile(H):
    """monotone x; Spalten: x (Mitte->aussen), z. r<=1: Gaumen, danach Kamm und Aussenwand"""
    th=np.linspace(np.pi/2,0,150)
    x=A*np.cos(th)**(2/PW); z=H*np.sin(th)**(2/PW)
    d=np.linspace(0,10.5,46)[1:]; zr=-1.3*np.sin(np.pi*d/10.5)**.8
    d2=np.linspace(0,1,50)[1:]; xo=A+10.5+1.9*np.sin(d2*np.pi*.5)**1.2; zo=23*d2
    return np.r_[x,A+d,xo],np.r_[z,zr,zo]
def normals(x,z): # ins Gewebe (nach oben/aussen)
    tx=np.gradient(x); tz=np.gradient(z); l=np.hypot(tx,tz)+1e-9
    return -tz/l, tx/l
def thick(x): # Schleimhautdicke
    return np.interp(x,[0,6,10,14,A-.8,A,A+1.5,A+3,A+9,A+12],[1.5,2.6,4.4,4.5,3.8,3.0,2.3,2.0,1.6,1.3])
def bundle(H,D):
    x,z=profile(H); i0=149; s=np.r_[0,np.cumsum(np.hypot(np.diff(x[:150]),np.diff(z[:150])))]; arc=s[-1]-s
    i=int(np.argmin(abs(arc-D))); nx,nz=normals(x,z); return i,x,z,nx,nz,i0
def reset(): bpy.ops.wm.read_factory_settings(use_empty=True)
def mat(name,col,rough,**k):
    m=bpy.data.materials.new(name); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*col,1); b.inputs['Roughness'].default_value=rough
    for a,v in k.items(): b.inputs[a.replace('_',' ')].default_value=v
    return m,b
def grid_mesh(name,nu,nv):
    f=[(i*nv+j,i*nv+j+1,(i+1)*nv+j+1,(i+1)*nv+j) for i in range(nu-1) for j in range(nv-1)]
    me=bpy.data.meshes.new(name); me.from_pydata([(0,0,0)]*(nu*nv),[],f); me.polygons.foreach_set('use_smooth',[True]*len(f)); return me
def setco(me,co): me.vertices.foreach_set('co',np.asarray(co,dtype=np.float32).ravel()); me.update()
NPHI=110; PHI=np.linspace(0,np.pi,NPHI)
def sweep(x,z):
    """Profil um den Zahnbogen: innen elliptisch skaliert, aussen konstant versetzt"""
    rho=np.minimum(x/A,1); d=np.maximum(x-A,0)
    c=np.cos(PHI)[:,None]; s=np.sin(PHI)[:,None]
    X=(rho*A+d)*c; Y=(rho*B+d)*s; Z=np.broadcast_to(z,X.shape)
    return np.stack([X,Y,Z],-1)
def crown(md,bl,h,cusps,inc=False,soft=1):
    nt=64;nz=26;vs=[];
    for i in range(nz+1):
        t=i/nz
        if t<.8:
            q=t/.8; r=.80+.20*math.sin(min(1,q*1.5)*math.pi/2)-.13*max(0,q-.55)/.45; zz=-h*.82*q; k=1
        else:
            q=(t-.8)/.2; r=.87*(1-q)**.55 ; zz=-h*.82; k=q
        for j in range(nt):
            a=2*math.pi*j/nt; c,s=math.cos(a),math.sin(a); e=2/2.7
            px=math.copysign(abs(c)**e,c)*r; py=math.copysign(abs(s)**e,s)*r
            z=zz
            for (cx,cy) in cusps:
                z-=h*.24*soft**.5*math.exp(-((px-cx)**2+(py-cy)**2)/(.11/soft**2))*min(1,max(0,(t-.45)/.3))
            X=px*md/2;Y=py*bl/2
            if inc: Y*=1-.72*min(1,t/.85)**1.4; Y+=bl*.16*min(1,t)
            vs.append((X,Y,z))
    fs=[(i*nt+j,(i+1)*nt+j,(i+1)*nt+(j+1)%nt,i*nt+(j+1)%nt) for i in range(nz) for j in range(nt)]
    me=bpy.data.meshes.new('crown'); me.from_pydata(vs,[],fs); me.polygons.foreach_set('use_smooth',[True]*len(fs)); return me
def tube(n,m=20): 
    f=[(i*m+j,i*m+(j+1)%m,(i+1)*m+(j+1)%m,(i+1)*m+j) for i in range(n-1) for j in range(m)]+[tuple(range(m))]
    me=bpy.data.meshes.new('tube'); me.from_pydata([(0,0,0)]*(n*m),[],f); me.polygons.foreach_set('use_smooth',[True]*(len(f)-1)+[False]); return me
def tubeco(P,R,m=20):
    T=np.gradient(P,axis=0); T/=np.linalg.norm(T,axis=1)[:,None]; T[0]=(0,1,0); up=np.array([0,0,1.]); S=np.cross(T,up); S/=np.linalg.norm(S,axis=1)[:,None]; U=np.cross(S,T)
    a=np.linspace(0,2*np.pi,m,endpoint=False); return P[:,None]+R[:,None,None]*(np.cos(a)[None,:,None]*S[:,None]+np.sin(a)[None,:,None]*U[:,None])
def lin(c): c/=255; return c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4
ROWS=90
def build(W,samples):
    reset(); sc=bpy.context.scene; col=sc.collection; O={}
    def add(n,me,*ms):
        for m in ms: me.materials.append(m)
        o=bpy.data.objects.new(n,me); col.objects.link(o); O[n]=o; return o
    gum,gb=mat('gum',(.72,.27,.25),.38,Subsurface_Weight=.25,Subsurface_Scale=.8,Coat_Weight=.35,Coat_Roughness=.2)
    nt=gum.node_tree; no=nt.nodes.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value=1.6; no.inputs['Detail'].default_value=5; bu=nt.nodes.new('ShaderNodeBump'); bu.inputs['Strength'].default_value=.25; bu.inputs['Distance'].default_value=.3
    tc=nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(tc.outputs['Object'],no.inputs['Vector']); nt.links.new(no.outputs['Fac'],bu.inputs['Height']); nt.links.new(bu.outputs['Normal'],gb.inputs['Normal'])
    bone,_=mat('bone',(.86,.78,.62),.6)
    # Schnittflaeche: Farbe nach Abstand zur Oberflaeche
    cut,cb=mat('cut',(1,1,1),.55); nt=cut.node_tree; L=nt.links; at=nt.nodes.new('ShaderNodeAttribute'); at.attribute_name='lay'
    tc=nt.nodes.new('ShaderNodeTexCoord'); vo=nt.nodes.new('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value=.95; no=nt.nodes.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value=.8
    ma=nt.nodes.new('ShaderNodeVectorMath'); ma.operation='MULTIPLY_ADD'; ma.inputs[1].default_value=(1.4,1.4,1.4); L.new(tc.outputs['Object'],no.inputs['Vector']); L.new(no.outputs['Color'],ma.inputs[0]); L.new(tc.outputs['Object'],ma.inputs[2]); L.new(ma.outputs[0],vo.inputs['Vector'])
    ra=nt.nodes.new('ShaderNodeValToRGB'); e=ra.color_ramp.elements; e[0].position=.16;e[0].color=(.33,.15,.08,1); e[1].position=.45; e[1].color=(.88,.78,.60,1); L.new(vo.outputs['Distance'],ra.inputs['Fac'])
    def ramp(a,b):
        m=nt.nodes.new('ShaderNodeMapRange'); m.inputs['From Min'].default_value=a; m.inputs['From Max'].default_value=b; L.new(at.outputs['Fac'],m.inputs['Value']); return m.outputs['Result']
    def mx(f,c1,c2):
        m=nt.nodes.new('ShaderNodeMix'); m.data_type='RGBA'; L.new(f,m.inputs[0])
        for s,c in((6,c1),(7,c2)):
            if isinstance(c,tuple): m.inputs[s].default_value=c
            else: L.new(c,m.inputs[s])
        return m.outputs[2]
    sp=mx(ramp(1.9,2.1),(.90,.82,.66,1),ra.outputs['Color']); gg=mx(ramp(.0,.25),(.62,.17,.16,1),(.80,.36,.33,1)); L.new(mx(ramp(.97,1.03),gg,sp),cb.inputs['Base Color'])
    enamel,_=mat('enamel',(.90,.86,.76),.18,Coat_Weight=.5,Subsurface_Weight=.15,Subsurface_Scale=.6)
    art,ab=mat('art',(.80,.01,.01),.65); ab.inputs['Emission Color'].default_value=(1,.02,.01,1)
    vein,_=mat('vein',(.05,.10,.45),.65); ner,_=mat('nerve',(.95,.70,.12),.65)
    nprof=len(profile(9)[0])
    add('gum',grid_mesh('gum',NPHI,nprof),gum); add('bone',grid_mesh('bone',NPHI,nprof),bone)
    for s in('L','R'):
        me=grid_mesh('cap'+s,nprof,ROWS); me.polygons.foreach_set('use_smooth',[False]*len(me.polygons)); me.attributes.new('lay','FLOAT','POINT'); add('cap'+s,me,cut)
    for side in('l','r'):
        for n,m in(('art',art),('vein',vein),('nerve',ner)): add(n+side,tube(70),m)
    M=crown(10.2,11,7.2,[(-.45,-.45),(.45,-.45),(-.45,.45),(.45,.45)]); P=crown(7,9,8,[(0,-.5),(0,.5)]); C=crown(7.6,8,9.6,[(0,.1)],soft=.4); I2=crown(6.8,7,9.6,[],True); I1=crown(8.6,7.4,10.6,[],True)
    for me in(M,P,C,I2,I1): me.materials.append(enamel)
    # Zaehne entlang der Kammlinie
    ph=np.linspace(0,np.pi/2,4000); px=(A+5.2)*np.cos(ph); py=(B+5.2)*np.sin(ph); s=np.r_[0,np.cumsum(np.hypot(np.diff(px),np.diff(py)))]
    seq=[(M,10.2),(M,10.2),(P,7),(P,7),(C,7.6),(I2,6.8),(I1,8.6)]; tot=sum(w for _,w in seq); k=s[-1]/tot; pos=0
    for me,w in seq:
        c=(pos+w/2)*k; pos+=w; i=int(np.searchsorted(s,c)); i=min(i,len(ph)-2); tx,ty=px[i+1]-px[i],py[i+1]-py[i]; an=math.atan2(ty,tx)
        for sg in(1,-1):
            o=bpy.data.objects.new('t',me); col.objects.link(o); o.location=(sg*px[i],py[i],-.2); o.scale=(k*.985*(1 if sg>0 else 1),1,1)
            # lokale x-Achse entlang Bogen, +y nach innen
            o.rotation_euler=(0,0,an if sg>0 else math.pi-an+math.pi)
    def area(loc,size,e,tgt=(0,8,6),c=(1,1,1)):
        l=bpy.data.lights.new('l','AREA'); l.energy=e; l.size=size; l.color=c; o=bpy.data.objects.new('l',l); o.location=loc; o.rotation_euler=(Vector(tgt)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); col.objects.link(o)
    area((-38,-55,30),22,19000); area((42,-45,-8),26,8500,c=(1,.95,.88)); area((0,-14,-46),18,8500,(0,18,8)); area((0,75,-10),20,5000)
    w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; nt=w.node_tree; bg=nt.nodes['Background']; bg.inputs[0].default_value=(1,.95,.85,1); bg.inputs[1].default_value=.38
    b2=nt.nodes.new('ShaderNodeBackground'); b2.inputs[0].default_value=(lin(255),lin(214),0,1); lp=nt.nodes.new('ShaderNodeLightPath'); ms=nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(lp.outputs['Is Camera Ray'],ms.inputs[0]); nt.links.new(bg.outputs[0],ms.inputs[1]); nt.links.new(b2.outputs[0],ms.inputs[2]); nt.links.new(ms.outputs[0],nt.nodes['World Output'].inputs[0])
    c=bpy.data.cameras.new('c'); c.lens=70; c.sensor_fit='HORIZONTAL'; cam=bpy.data.objects.new('c',c); col.objects.link(cam); sc.camera=cam
    sc.render.engine='CYCLES'; cy=sc.cycles; dev='CPU'
    try:
        pr=bpy.context.preferences.addons['cycles'].preferences
        for ty in('OPTIX','CUDA'):
            try: pr.compute_device_type=ty
            except TypeError: continue
            pr.get_devices(); g=[d for d in pr.devices if d.type==ty]
            if g:
                for d in pr.devices: d.use=d.type==ty
                cy.device='GPU'; dev=g[0].name+' '+ty; break
    except Exception as ex: print('GPU',ex)
    cy.samples=samples; cy.use_denoising=True; cy.denoiser='OPENIMAGEDENOISE'; cy.max_bounces=6; cy.transparent_max_bounces=12; cy.use_adaptive_sampling=True
    sc.render.resolution_x=W; sc.render.resolution_y=W; sc.render.fps=FPS; sc.render.use_persistent_data=True
    sc.view_settings.view_transform='Standard'; sc.render.image_settings.file_format='PNG'; sc.render.image_settings.compression=15
    O['_gum']=gb; O['_art']=ab; return sc,cam,O,dev
def pose(sc,cam,O,t,W):
    H,D=mixv(t); i,x,z,nx,nz,i0=bundle(H,D); th=thick(x)
    setco(O['gum'].data,sweep(x,z))
    bx=np.maximum.accumulate(np.maximum(x+nx*th*(x>2),0)); bz=z+np.where(x<=A,nz,np.abs(nz))*th; bx[:5]=x[:5]
    setco(O['bone'].data,sweep(np.minimum(bx,x+4),bz+.05))
    # Schnittflaeche
    top=H+5+np.maximum(0,23-H-5)*np.clip((x-9)/6,0,1)**2*(3-2*np.clip((x-9)/6,0,1)); top=np.maximum(top,z+.01)
    v=np.linspace(0,1,ROWS)**1.35; Z=z[:,None]+(top-z)[:,None]*v; X=np.broadcast_to(x[:,None],Z.shape)
    q=np.stack([X,Z],-1).reshape(-1,2); best=np.full(len(q),1e9); idx=np.zeros(len(q),int)
    for a in range(0,len(x),48):
        d=np.hypot(q[:,None,0]-x[None,a:a+48],q[:,None,1]-z[None,a:a+48]); j=d.argmin(1); m=d[np.arange(len(q)),j]; b=m<best; best[b]=m[b]; idx[b]=j[b]+a
    tt=th[idx]; lay=np.where(best<tt,best/tt,1+(best-tt)/.9).astype(np.float32)
    for s,sg in(('R',1),('L',-1)):
        me=O['cap'+s].data; setco(me,np.stack([sg*X,np.zeros_like(X),Z],-1)); me.attributes['lay'].data.foreach_set('value',lay)
    # Gefaess-Nerven-Buendel
    beat=(t*1.5)%1; pulse=math.exp(-((beat-.08)/.05)**2)+.55*math.exp(-((beat-.27)/.06)**2)
    off=2.55; tx_,tz_=nz[i],-nx[i]; bxp,bzp=x[i]+nx[i]*off,z[i]+nz[i]*off
    ph=np.linspace(0,np.pi*.40,70); ta=np.linspace(0,1,70)
    def path(dx,dz,sg):
        rr=(bxp+dx)/A; w=.35*np.sin(ta*9)*ta
        P=np.stack([sg*(rr*A*np.cos(ph)+w),rr*B*np.sin(ph),bzp+dz-.7*ta+0*ta],-1); P[:,1]-=.18*(1-ta)**8; return P
    for side,sg in(('r',1),('l',-1)):
        setco(O['art'+side].data,tubeco(path(0,0,sg),(1.0+.13*pulse)*(1-.6*ta)))
        setco(O['vein'+side].data,tubeco(path(1.72*tx_+.25*nx[i],1.72*tz_+.25*nz[i],sg),.68*(1-.6*ta)))
        setco(O['nerve'+side].data,tubeco(path(-1.5*tx_+.3*nx[i],-1.5*tz_+.3*nz[i],sg),.46*(1-.6*ta)))
    O['_art'].inputs['Emission Strength'].default_value=.25+.9*pulse
    clear=ease(t,11.0,12.2); O['_gum'].inputs['Alpha'].default_value=1-.66*clear
    # Kamera
    k=ease(t,0,2.7); tgt=Vector((-bxp,0,bzp))*(1-k)+Vector((0,4,6.3))*k; tgt+=Vector((0,7,-.5))*clear
    dist=44*(1-k)+128*k+2*clear; az=math.radians(-34*(1-k)+ 4*math.sin(max(0,t-2.7)*.55)*(1-clear)+ 13*clear*math.sin((t-11.5)*.5)); el=math.radians(-26*(1-k)-13*k-27*clear)
    cam.location=tgt+Vector((math.sin(az)*math.cos(el),-math.cos(az)*math.cos(el),math.sin(el)))*dist
    cam.rotation_euler=(tgt-cam.location).to_track_quat('-Z','Y').to_euler(); bpy.context.view_layer.update()
    Pj=lambda p:(lambda v:[v.x*1080,(1-v.y)*1080])(w2c(sc,cam,Vector(p)))
    return dict(H=H,D=D,path=[Pj((-x[j],-.3,z[j])) for j in range(i0,i-1,-2)]+[Pj((-x[i],-.3,z[i]))],art=Pj((-bxp,-.3,bzp)),clear=clear)
def main():
    a=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:]
    out=a[0]; s,e,st,W,sm=[int(v) for v in a[1:6]] if len(a)>1 else (0,N,1,1080,96)
    os.makedirs(out,exist_ok=True); sc,cam,O,dev=build(W,sm); meta={}; t0=time.time(); fr=list(range(s,e,st))
    for n,f in enumerate(fr):
        meta[f]=pose(sc,cam,O,f/FPS,W); sc.render.filepath=os.path.join(out,f'{f:04d}.png'); bpy.ops.render.render(write_still=True)
        with open(os.path.join(out,'status.txt'),'w') as h: h.write(f'{n+1}/{len(fr)} Bilder, {time.time()-t0:.0f} s, Geraet: {dev}\n')
    json.dump(meta,open(os.path.join(out,'meta.json'),'w'))
    if st==1 and len(fr)>10: video(out,s,len(fr))
    with open(os.path.join(out,'status.txt'),'a') as h: h.write('FERTIG\n')
def video(out,s,n):
    sc=bpy.data.scenes.new('v')
    se=sc.sequence_editor_create(); col=se.strips if hasattr(se,'strips') else se.sequences
    st=col.new_image('i',os.path.join(out,f'{s:04d}.png'),1,1)
    for f in range(s+1,s+n): st.elements.append(f'{f:04d}.png')
    sc.render.resolution_x=sc.render.resolution_y=1080; sc.render.fps=FPS; sc.frame_start=1; sc.frame_end=n; sc.view_settings.view_transform='Standard'
    im=sc.render.image_settings
    try: im.media_type='VIDEO'
    except AttributeError: pass
    im.file_format='FFMPEG'; ff=sc.render.ffmpeg; ff.format='MPEG4'; ff.codec='H264'; ff.constant_rate_factor='PERC_LOSSLESS'; ff.gopsize=15
    sc.render.filepath=os.path.join(out,'szene.mp4'); sc.render.use_file_extension=False; bpy.ops.render.render(animation=True,scene='v')
if __name__=='__main__':
    try: main()
    except Exception:
        import traceback; o=(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:])[0]; os.makedirs(o,exist_ok=True)
        open(os.path.join(o,'fehler.txt'),'w').write(traceback.format_exc()); raise
