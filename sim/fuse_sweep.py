#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Thomas Mohaupt
# SPDX-License-Identifier: MIT
"""Output voltage and inrush with a 3.15 A cartridge fuse instead of the RG300-16."""
import os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import run_sim as m
m.CIR=m.CIR.replace("Rf rail vin1 {Rf}","Iother rail 0 {Io}\nRf rail vin1 {Rf}")
m.BASE['Io']=0
def settle(v,amps,**o):
    rl=(v-0.3)/amps if amps else 1000
    for _ in range(4):
        d=m.run(f"0 {v} 1 {v}","0 0 1 0",0.15,step='50u',Rl=f'{rl:.4f}',**o)[-1]
        if not amps: break
        rl=d['vout']/amps
    return d
# path resistance = fuse + two clip contacts (10 mOhm in total, assumed)
F={'217 cold+clips 32m':'32m','S501 cold+clips 47m':'47m','S501 hot estimate 65m':'65m'}
print('fuse, wiring, other Pi A, Vout at 3 A for supply 5.0 / 5.1 / 5.2 V')
for n,rf in F.items():
    for rw in ('50m','25m'):
        for io in (0,3):
            print(f'{n:24} {rw:>4} {io}',' '.join(f"{settle(v,3,Rf=rf,Rw=rw,Io=io)['vout']:.3f}" for v in (5.0,5.1,5.2)))
def i2t(rev,**o):
    t0=0.3; d=m.run("0 5 1 5",f"0 1 {t0} 1 {t0+1e-6} 0",t0+0.06,**rev,**o)
    a=[x for x in d if x['t']>=t0]
    # subtract nothing: total fuse I2t over the event until load current settles
    s=sum(v['i']**2*(v['t']-u['t']) for u,v in zip(a,a[1:]))
    return max(x['i'] for x in a),s,a[-1]['t']-t0
for name,rev in (('RevE',m.REVE),('RevD',m.REVD)):
    for rl,l in (('1k','no load'),('5','1 A'),('1.67','3 A')):
        p,s,T=i2t(rev,Rf='32m',Rl=rl,Rw='25m',vth=-1.7)
        print(name,l,f'peak {p:.1f} A, I2t over {T*1e3:.0f} ms {s:.3f} A2s')
