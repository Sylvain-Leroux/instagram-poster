import json,sys,subprocess,os,numpy as np
from PIL import Image,ImageDraw,ImageFont
FPS=30;N=450;W,H=1080,1920;Y0=560;S=2
YEL=(255,214,0);INK=(12,12,12);MUT=(70,60,20)
F=lambda n,s:ImageFont.truetype(f'/usr/share/fonts/opentype/inter/Inter-{n}.otf',s)
def e(t,a,b):
    x=max(0,min(1,(t-a)/(b-a)));return x*x*(3-2*x)
def text(im,t,a,b,lines):
    k=e(t,a,a+.22)*(1-e(t,b-.18,b))
    if k<=0: return
    lay=Image.new('RGBA',im.size,(0,0,0,0)); d=ImageDraw.Draw(lay); off=int(34*(1-e(t,a,a+.3)))
    for y,s,f,c in lines: d.text((84,y+off),s,font=f,fill=c)
    if k<1: lay.putalpha(lay.getchannel('A').point(lambda v:int(v*k)))
    im.alpha_composite(lay)
XB=lambda s:F('ExtraBold',s);M=lambda s:F('Medium',s);SB=lambda s:F('SemiBold',s); nb='\u00a0'
def frame(f,src,m):
    t=f/FPS; im=Image.new('RGBA',(W,H),YEL+(255,)); r=src.convert('RGBA').resize((1080,1080),Image.LANCZOS)
    im.paste(r,(0,Y0))
    if t<3:  # weicher Uebergang oben/unten, solange die Nahaufnahme randvoll ist
        g=np.zeros((1080,1),np.uint8); g[:60,0]=255; g[60:200,0]=np.linspace(255,0,140); g[-70:,0]=np.linspace(0,255,70)
        im.paste(Image.new('RGB',(1080,1080),YEL),(0,Y0),Image.fromarray(g).resize((1080,1080)))
    k=e(t,3.2,3.5)*(1-e(t,11,11.3))
    if k>0:
        o=Image.new('RGBA',(W*S,1080*S),(0,0,0,0)); d=ImageDraw.Draw(o); al=int(255*k); c=INK+(al,)
        P=[(x*S,y*S) for x,y in m['path']]; n=max(2,int(len(P)*e(t,3.3,4.3))); P=P[:n]
        d.line(P,fill=(255,255,255,al),width=13*S,joint='curve'); d.line(P,fill=c,width=7*S,joint='curve')
        for x,y in(P[0],P[-1]): d.ellipse([x-10*S,y-10*S,x+10*S,y+10*S],fill=c,outline=(255,255,255,al),width=3*S)
        im.alpha_composite(o.resize((W,1080),Image.LANCZOS),(0,Y0))
    d=ImageDraw.Draw(im); d.rectangle([84,262,224,276],fill=INK)
    v=7*e(t,3.3,4.3) if t<5.5 else m['D']
    text(im,t,-1,3.0,[(306,'This artery can sit',XB(92),INK),(412,f'just 7{nb}mm',XB(92),INK),(518,'from the tooth.',XB(92),INK)])
    lab=lambda a,b,s: text(im,t,a,b,[(306,s,XB(66),INK)])
    lab(3.1,6.1,'Shallow palate'); lab(6.1,8.7,'Average palate'); lab(8.7,11.1,'High palate')
    text(im,t,3.1,11.1,[(386,f'{v:.0f}{nb}mm',XB(160),INK),(576,'from CEJ to the neurovascular bundle',SB(38),INK)])
    text(im,t,11.3,99,[(306,'Flatter palate,',XB(100),INK),(418,'closer artery.',XB(100),INK),(548,'Reiser et al., 1996',M(36),MUT),(598,'Save this for your next graft harvest.',SB(36),INK)])
    d=ImageDraw.Draw(im); d.text((84,1566),'@oralsurgery.knowledge',font=M(30),fill=MUT); d.text((84,1608),'Schematic. Not a substitute for medical advice.',font=M(24),fill=MUT)
    return im.convert('RGB')
if __name__=='__main__':
    if sys.argv[1]=='test':
        m=json.load(open('t/meta.json'))
        for f in m: frame(int(f),Image.open(f't/{int(f):04d}.png'),m[f]).save(f't/c{int(f):04d}.jpg')
    else:
        d=sys.argv[2]; m=json.load(open(d+'/meta.json'))
        q=subprocess.Popen(['ffmpeg','-v','error','-i',d+'/szene.mp4','-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE)
        p=subprocess.Popen('ffmpeg -v error -y -f rawvideo -pix_fmt rgb24 -s 1080x1920 -r 30 -i - -vf scale=out_color_matrix=bt709:out_range=tv -c:v libx264 -crf 17 -preset veryfast -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 stumm.mp4'.split(),stdin=subprocess.PIPE)
        for f in range(N):
            b=q.stdout.read(1080*1080*3); assert len(b)==1080*1080*3,f
            a=np.frombuffer(b,np.uint8).reshape(1080,1080,3)
            a=np.clip(a*np.array([255/252,214/212,1]),0,255).round().astype(np.uint8)
            if f==0: print('Ecke',a[3,1070],a[1070,1070])
            p.stdin.write(frame(f,Image.fromarray(a),m[str(f)]).tobytes())
        p.stdin.close(); assert p.wait()==0
