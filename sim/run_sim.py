#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Thomas Mohaupt
# SPDX-License-Identifier: MIT
"""One-channel ngspice test bench for the USB power supply. Run: python3 run_sim.py"""
import subprocess, tempfile, os, sys
REVE=dict(R103='100k',R106='10k',C104='470n',C105='47n')
REVD=dict(R103='10k',R106='1k',C104='470n',C105='1p')
BASE=dict(vth=-2.3,vthn=2.1,Rw='50m',Lw='1u',Rf='60m',Rl='5',**REVE)
CIR="""* channel test
.param vth={vth} vthn={vthn}
.include models.inc
Vpsu psu 0 PWL({psu})
Lw psu ra {Lw}
Rw ra rail {Rw}
Rf rail vin1 {Rf}
Vs vin1 vin 0
M1 vout gate vin AO4407A
R103 vin gate {R103}
C104 vin gate {C104}
C105 vout gate {C105}
R106 gate q2d {R106}
M2 q2d ctrl 0 N7002
R104 rail ctrl 51k
R105 ctrl 0 100k
Vjp jpc 0 PWL({jp})
S1 ctrl 0 jpc 0 JPSW
C102 vout esr 470u
Resr esr 0 30m
C103 vout 0 100n
Rl vout 0 {Rl}
.options reltol=1e-3 abstol=1e-7 vntol=1e-5 method=gear
.control
tran {step} {T} uic
wrdata {out} v(rail) v(vin) v(vout) v(gate) i(Vs)
quit
.endc
.end
"""
def run(psu,jp,T,step='2u',**over):
    p={**BASE,**over}
    with tempfile.TemporaryDirectory() as d:
        out=os.path.join(d,'o.txt'); f=os.path.join(d,'c.cir')
        txt=CIR.format(psu=psu,jp=jp,T=T,step=step,out=out,**p).replace('.include models.inc','.include '+os.path.abspath('models.inc'))
        open(f,'w').write(txt)
        r=subprocess.run(['ngspice','-b',f],capture_output=True,text=True)
        if not os.path.exists(out): sys.exit(r.stdout[-1500:]+r.stderr[-800:])
        rows=[[float(x) for x in l.split()] for l in open(out) if l.strip()]
    # wrdata writes t,val pairs
    return [dict(t=a[0],rail=a[1],vin=a[3],vout=a[5],g=a[7],i=a[9]) for a in rows]
def energy(d):
    E=0;P=0
    for a,b in zip(d,d[1:]):
        p=(b['vin']-b['vout'])*b['i']; E+=p*(b['t']-a['t']); P=max(P,p)
    return P,E
ON="0 5 1 5"
def turn_on(**o):
    # settle off for 300 ms with the jumper closed, then open it
    t0=0.3; d=run(ON,f"0 1 {t0} 1 {t0+1e-6} 0",t0+0.06,**o)
    a=[x for x in d if x['t']>=t0-1e-4]
    ipk=max(x['i'] for x in a); rmin=min(x['rail'] for x in a)
    tr=next((x['t']-t0 for x in a if x['vout']>4.5),None); t10=next((x['t']-t0 for x in a if x['vout']>0.5),None)
    last=a[-1]; P,E=energy(a)
    return dict(ipk=ipk,rail=rmin,t_start=t10,t45=tr,vout=last['vout'],vsg=last['vin']-last['g'],vdrop=last['vin']-last['vout'],Ppk=P,E=E)
def hot(rise,closed=False,**o):
    jp="0 1 1 1" if closed else "0 0 1 0"
    d=run(f"0 0 1m 0 {1e-3+rise} 5 1 5",jp,0.08,step='0.5u',**o)
    a=[x for x in d if x['t']>=1e-3]
    early=[x for x in a if x['t']<1e-3+rise+3e-4]
    return dict(ipk=max(x['i'] for x in a),vsg_early=max(x['vin']-x['g'] for x in early),ipk_early=max(x['i'] for x in early),rail=min(x['rail'] for x in a if x['t']>1e-3+rise),vout=a[-1]['vout'],t45=next((x['t']-1e-3 for x in a if x['vout']>4.5),None))
def turn_off(**o):
    t0=0.3; d=run(ON,f"0 0 {t0} 0 {t0+1e-6} 1",t0+0.3,**o)
    a=[x for x in d if x['t']>=t0]
    P,E=energy(a); pk=[x for x in a]
    # time for which FET power is above half peak
    th=0
    for u,v in zip(a,a[1:]):
        if (v['vin']-v['vout'])*v['i']>P/2: th+=v['t']-u['t']
    t1=next((x['t']-t0 for x in a if x['vout']<4.0),None); t2=next((x['t']-t0 for x in a if x['vout']<0.5),None)
    return dict(Ppk=P,E=E,t_half=th,t_4V=t1,t_0v5=t2,end=a[-1]['vout'])
def dropout(gap,**o):
    """Pi on and settled, input opens for gap seconds, then reconnects."""
    global CIR
    t0=0.3; saved=CIR
    CIR=CIR.replace("Lw psu ra {Lw}","Vc gc 0 PWL(0 1 %g 1 %g 0 %g 0 %g 1)\n.model GAPSW SW(VT=0.5 VH=0.01 RON=1m ROFF=1G)\nSg psu psu2 gc 0 GAPSW\nLw psu2 ra {Lw}"%(t0,t0+1e-6,t0+gap,t0+gap+1e-6))
    d=run(ON,"0 0 1 0",t0+gap+0.08,step='5u',**o)
    CIR=saved
    a=[x for x in d if x['t']>=t0+gap]
    u=a[0]
    return dict(vout_at_reconnect=u['vout'],vsg_at_reconnect=u['vin']-u['g'] if False else 5-u['g'],ipk=max(x['i'] for x in a),rail=min(x['rail'] for x in a if x['t']>t0+gap+2e-5))
def fmt(r): return ' '.join(f"{k}={'none' if v is None else (f'{v*1e3:.2f}ms' if k.startswith('t_') or k=='t45' else (f'{v*1e3:.1f}mJ' if k=='E' else f'{v:.3f}'))}" for k,v in r.items())
if __name__=='__main__':
    print('--- turn-on, nominal'); 
    print('RevD 1A', fmt(turn_on(**REVD))); print('RevE 1A', fmt(turn_on())); print('RevE no load',fmt(turn_on(Rl='1k'))); print('RevE 3A',fmt(turn_on(Rl='1.67')))
    print('--- turn-on corners RevE, 3A')
    for vth in (-1.7,-3.0):
        for rf in ('34m','105m'):
            print(vth,rf,fmt(turn_on(vth=vth,Rf=rf,Rl='1.67')))
    print('tolerance: C105 -10%, R106 -5%, Vth -3:',fmt(turn_on(C105='42.3n',R106='9.5k',vth=-3.0)))
    print('tolerance: C105 -10%, R106 -5%, Vth -1.7:',fmt(turn_on(C105='42.3n',R106='9.5k',vth=-1.7)))
    print('stiff supply 10m,100n:',fmt(turn_on(Rw='10m',Lw='100n')))
    print('--- hot plug'); 
    for rise in (1e-6,1e-5,1e-4,1e-3):
        for vth in (-1.7,-2.3):
            print(f'on rise={rise:g} vth={vth}',fmt(hot(rise,vth=vth)))
    print('RevD on rise=1u',fmt(hot(1e-6,**REVD)))
    print('Pi off rise=1u vth-1.7',fmt(hot(1e-6,closed=True,vth=-1.7)))
    print('--- turn-off')
    for rl,n in (('5','1A'),('1.67','3A')):
        print('RevE',n,fmt(turn_off(Rl=rl))); print('RevD',n,fmt(turn_off(Rl=rl,**REVD)))
    print('--- Rev D sensitivity to supply resistance, 1A')
    print('RevD stiff 10m,100n, fuse 34m',fmt(turn_on(Rw='10m',Lw='100n',Rf='34m',vth=-1.7,**REVD)))
    print('RevE stiff 10m,100n, fuse 34m',fmt(turn_on(Rw='10m',Lw='100n',Rf='34m',vth=-1.7)))
    print('--- power dropout: input disconnected, then reconnected')
    for rev,cfg in (('RevE',REVE),('RevD',REVD)):
      for rl,n in (('5','1A'),('1.67','3A')):
        for gap in (1e-3,5e-3,20e-3,50e-3,100e-3,200e-3,500e-3):
            print(rev,n,f'gap={gap*1e3:g}ms',fmt(dropout(gap,Rl=rl,**cfg)))
