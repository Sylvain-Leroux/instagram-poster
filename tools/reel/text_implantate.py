import json,sys,subprocess
from PIL import Image,ImageDraw,ImageFont
FPS=30;N=390;W,H=1080,1920;Y0=520;S=2
YEL=(255,214,0);INK=(12,12,12);MUT=(70,60,20);RED=INK
F=lambda n,s:ImageFont.truetype(f'/usr/share/fonts/opentype/inter/Inter-{n}.otf',s)
def e(t,a,b):
    x=max(0,min(1,(t-a)/(b-a)));return x*x*(3-2*x)
def fade(t,a,b): return e(t,a,a+.25)*(1-e(t,b-.2,b)) if b<13 else e(t,a,a+.25)
def text(im,t,a,b,lines):
    k=fade(t,a,b)
    if k<=0: return
    lay=Image.new('RGBA',im.size,(0,0,0,0)); d=ImageDraw.Draw(lay); off=int(30*(1-e(t,a,a+.3)))
    for y,s,f,c in lines: d.text((84,y+off),s,font=f,fill=c)
    if k<1: lay.putalpha(lay.getchannel('A').point(lambda v:int(v*k)))
    im.alpha_composite(lay)
XB=lambda s:F('ExtraBold',s);M=lambda s:F('Medium',s);SB=lambda s:F('SemiBold',s)
def frame(f,src,m):
    t=f/FPS; im=Image.new('RGBA',(W,H),YEL+(255,))
    r=Image.open(src).convert('RGBA').resize((1080,1080),Image.LANCZOS)
    # Bodenschatten
    im.alpha_composite(r,(0,Y0))
    o=Image.new('RGBA',(W*S,1080*S),(0,0,0,0)); d=ImageDraw.Draw(o)
    p=lambda q:(q[0]*S,q[1]*S); k=e(t,3.5,3.9)*(1-e(t,12.9,13.5)); al=int(255*k)
    if al:
        l,rr=p(m['lt']),p(m['rt']); y=(l[1]+rr[1])/2; c=INK+(al,)
        d.line([(l[0],y),(rr[0],y)],fill=c,width=5*S)
        for x in(l[0],rr[0]): d.line([(x,y-16*S),(x,y+16*S)],fill=c,width=5*S)
        s='> 3\u00a0mm' if m['gap']>3 else '≤ 3\u00a0mm'; fo=F('ExtraBold',34*S); tw=d.textlength(s,font=fo)
        d.text(((l[0]+rr[0]-tw)/2,y-58*S),s,font=fo,fill=c)
    if m['loss']>.05:
        a,b=p(m['bl']),p(m['br']); al=int(255*min(1,m['loss']/.3)); x=a[0]
        while x<b[0]:
            d.line([(x,a[1]),(min(x+11*S,b[0]),a[1])],fill=INK+(al,),width=3*S); x+=19*S
        c0,c1=p(m['c0']),p(m['c1'])
        d.rectangle([c0[0]-7*S,c0[1],c0[0]+7*S,c1[1]],fill=INK+(al,))
    im.alpha_composite(o.resize((W,1080),Image.LANCZOS),(0,Y0))
    d=ImageDraw.Draw(im); d.rectangle([84,262,224,276],fill=INK); d.text((246,252),'HOW CLOSE IS TOO CLOSE?  #1',font=XB(28),fill=INK)
    text(im,t,-1,3.3,[(310,'3\u00a0mm between',XB(104),INK),(430,'two implants.',XB(104),INK),(550,'Enough?',XB(104),INK)])
    L=m['loss']
    text(im,t,3.4,6.35,[(310,'More than 3\u00a0mm apart',XB(66),INK),(392,f"{min(.45,.45*e(t,3.6,5)):.2f}\u00a0mm",XB(150),INK),(572,'bone loss between them',SB(46),INK)])
    text(im,t,6.5,9.9,[(310,'3\u00a0mm or less',XB(66),INK),(392,f"{1.04*e(t,7.9,9.3):.2f}\u00a0mm",XB(150),INK),(572,'bone loss between them',SB(46),INK)])
    text(im,t,10,99,[(310,'More than twice',XB(100),INK),(422,'the bone loss.',XB(100),INK),(556,'Tarnow et al., 2000 · 36 patients',M(36),MUT),(606,'Follow for one surgical fact a day.',XB(38),INK)])
    d=ImageDraw.Draw(im); d.text((84,1560),'@oralsurgery.knowledge',font=M(30),fill=MUT)
    d.text((84,1602),'Schematic. Not a substitute for medical advice.',font=M(24),fill=MUT)
    return im.convert('RGB')
if __name__=='__main__':
    if sys.argv[1]=='test':
        m=json.load(open('t/meta_20.json'))
        for f in m: frame(int(f),f't/{int(f):04d}.png',m[f]).save(f't/c{f}.jpg')
    else:
        m=json.load(open('f/meta_0.json'))
        p=subprocess.Popen('ffmpeg -v error -y -f rawvideo -pix_fmt rgb24 -s 1080x1920 -r 30 -i - -i musik.wav -c:v libx264 -crf 17 -preset veryfast -bf 0 -g 60 -flags +cgop -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 -vf scale=out_color_matrix=bt709:out_range=tv -c:a aac -b:a 128k -ar 44100 -shortest -use_editlist 0 -movflags +faststart tmp.mp4'.split(),stdin=subprocess.PIPE)
        for f in range(N): p.stdin.write(frame(f,f'f/{f:04d}.png',m[str(f)]).tobytes())
        p.stdin.close(); assert p.wait()==0
        import os; os.rename('tmp.mp4','reel.mp4')
