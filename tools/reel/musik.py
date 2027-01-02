#!/usr/bin/env python3
"""House-Musik fuer Reels, selbst erzeugt (Instrumente: FluidR3, MIT-Lizenz).

Einmalig: apt-get install -y fluidsynth fluid-soundfont-gm
          pip install --break-system-packages mido pedalboard scipy
Aufruf:   python3 musik.py ausgabe.wav DAUER_S DROP_S TON BPM FOLGE
          DROP_S = Ende des Hooks (Beat setzt ein), TON = Halbtoene (-4..4), FOLGE = 0..3 Akkordfolge
"""
import sys
import mido,subprocess,numpy as np,random
from scipy.io import wavfile
from pedalboard import *
SR=44100;DUR=float(sys.argv[2]);SF='/usr/share/sounds/sf2/FluidR3_GM.sf2'; random.seed(int(float(sys.argv[3])*10)+int(sys.argv[4]))
def stem(name,prog,notes,bpm,drum=False):
    m=mido.MidiFile(ticks_per_beat=480); t=mido.MidiTrack(); m.tracks.append(t); ch=9 if drum else 0
    t.append(mido.MetaMessage('set_tempo',tempo=mido.bpm2tempo(bpm))); t.append(mido.Message('program_change',program=prog,channel=ch))
    ev=[]
    for b,l,n,v in notes:
        h=random.uniform(-.006,.006) if not drum else 0
        ev+=[(max(0,b+h),1,n,int(max(1,min(127,v+random.uniform(-5,5))))),(b+h+l,0,n,0)]
    ev.sort(key=lambda e:(e[0],e[1])); last=0
    for b,on,n,v in ev:
        k=int(b*480); t.append(mido.Message('note_on' if on else 'note_off',note=n,velocity=v,channel=ch,time=max(0,k-last))); last=max(k,last)
    m.save('m.mid'); subprocess.run(['fluidsynth','-ni','-q','-R','0','-C','0','-g','0.8','-r',str(SR),'-F','m.wav',SF,'m.mid'],check=True,capture_output=True)
    _,a=wavfile.read('m.wav'); a=a.astype(np.float32).T/32768; n=int(SR*DUR); o=np.zeros((2,n),np.float32); k=min(n,a.shape[1]); o[:,:k]=a[:,:k]; return o
def fx(a,*p): return Pedalboard(list(p))(a,SR)[:,:int(SR*DUR)]
def duck(a,bpm,every=1,amt=.6,start=0):
    t=np.arange(a.shape[1])/SR*bpm/60; p=(t%every)/every; g=1-amt*np.exp(-p*6)*(t>=start); return a*g.astype(np.float32)
def kick808(beats,bpm):
    n=int(SR*DUR);o=np.zeros(n); x=np.arange(int(SR*.4))/SR; k=np.sin(2*np.pi*(46*x+7.5*(1-np.exp(-x*35))))*np.exp(-x*8)+.25*np.exp(-x*400)
    for b in beats:
        i=int(b*60/bpm*SR)
        if i<n: o[i:i+len(k)]+=k[:n-i]
    return np.stack([o,o]).astype(np.float32)
def sub(notes,bpm):
    n=int(SR*DUR);o=np.zeros(n)
    for b,l,m,g in notes:
        i=int(b*60/bpm*SR); L=int(l*60/bpm*SR); x=np.arange(L)/SR; f=440*2**((m-69)/12); s=np.tanh(1.6*np.sin(2*np.pi*f*x))*np.minimum(1,x/.008)*np.minimum(1,(L-np.arange(L))/(SR*.04))*g
        if i<n: o[i:i+L]+=s[:n-i]
    return np.stack([o,o]).astype(np.float32)
def riser(t0,t1):
    n=int(SR*DUR);o=np.zeros((2,n),np.float32);a,b=int(t0*SR),int(t1*SR); x=np.linspace(0,1,b-a); o[:,a:b]=np.random.default_rng(3).standard_normal((2,b-a))*x**2.5*.12; return fx(o,HighpassFilter(1800),Reverb(room_size=.5,wet_level=.3))
def master(parts,name):
    m=sum(parts); n=m.shape[1]; f=np.minimum(1,(n-np.arange(n))/(SR*1.2)); m=(m*f).astype(np.float32)
    m=Pedalboard([HighpassFilter(30),Compressor(-16,2.5,10,120),Limiter(-1.2,100)])(m/np.abs(m).max()*.9,SR); m*=.84/np.abs(m).max(); wavfile.write(name,SR,(m.T*32767).astype(np.int16)); print(name,'RMS',round(20*np.log10(np.sqrt((m**2).mean())),1))
R=lambda s,w:Reverb(room_size=s,wet_level=w,dry_level=1-w*.5)
# Schnitte im Video: 3.1, 6.1, 8.7, 11.3 s
def house(out,drop,ton,bpm,folge):
    B=int(DUR*bpm/60)+1; bars=B//4+1; d0=max(2,round(drop*bpm/60)); b0=max(1,d0//4)
    Am,F,Dm,E,C,G,Em=([57,60,64,67,71],45),([53,57,60,64,67],41),([50,53,57,60,64],38),([52,56,59,62,67],40),([55,60,64,67,71],36),([55,59,62,65,69],43),([52,55,59,62,67],40)
    prog=[[Am,F,Dm,E],[Dm,G,C,Am],[F,G,Em,Am],[Am,C,G,Dm]][folge%4]
    ch=[[n+ton for n in c] for c,_ in prog]
    pat=[0,.75,1.5,2.5,3.25]; rh=[(b*4+p,.35,n,74 if p else 88) for b in range(bars) for p in pat for n in ch[b%4]]
    pad=[(b*4,4,n,60) for b in range(bars) for n in ch[b%4][1:]]; ba=[b+ton for _,b in prog]
    bs=[(b*4+p,.42,ba[b%4]+o,.5) for b in range(b0+1,bars) for p,o in((.5,0),(1.5,0),(2.25,12),(2.75,0),(3.5,0))]
    k=list(range(d0,B)); dr=[(x+.5,.2,42,70) for x in range(d0,B)]+[(x+.25,.1,42,35) for x in range(d0,B)]+[(x+.75,.1,42,42) for x in range(d0,B)]+[(x+.5,.3,46,50) for x in range(d0+6,B)]+[(x,.2,39,88) for x in range(d0+1,B,2)]
    lead=[(b*4+p,.5,ch[b%4][n]+12,62) for b in range(b0+2,bars) for p,n in((0,2),(.75,3),(1.5,4),(3,3))]
    return master([duck(fx(stem('r',4,rh,bpm),HighpassFilter(180),Chorus(.8,.2),Delay(.363,.25,.18),R(.5,.22)),bpm,1,.55,d0)*.9, duck(fx(stem('p',89,pad,bpm),HighpassFilter(250),LowpassFilter(3500),R(.8,.35)),bpm,1,.7,d0)*.55, kick808(k,bpm)*.5, duck(sub(bs,bpm),bpm,1,.5)*.30, fx(stem('d',0,dr,bpm,True),HighpassFilter(300),R(.2,.08))*.75, fx(stem('l',11,lead,bpm),Delay(.363,.35,.3),R(.7,.3))*.5, riser(max(0,d0*60/bpm-1.6),d0*60/bpm)],out)

if __name__=='__main__':
    house(sys.argv[1],float(sys.argv[3]),int(sys.argv[4]),float(sys.argv[5]),int(sys.argv[6]))
