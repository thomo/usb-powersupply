#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Thomas Mohaupt
# SPDX-License-Identifier: MIT
"""Output voltage against supply setting, using the test bench in run_sim.py."""
import os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import run_sim as m
m.CIR=m.CIR.replace("Rf rail vin1 {Rf}","Iother rail 0 {Io}\nRf rail vin1 {Rf}")
m.BASE['Io']=0
LOADS={'idle':1000,'1 A':None,'3 A':None}
def settle(v,amps,**o):
    # constant-current style load: iterate the load resistor until it draws the target current
    rl=(v-0.3)/amps if amps else 1000
    for _ in range(4):
        d=m.run(f"0 {v} 1 {v}","0 0 1 0",0.15,step='50u',Rl=f'{rl:.4f}',**o)[-1]
        if not amps: break
        rl=d['vout']/amps
    return d
print('supply  fuse  wiring  other_A  load_A  Vout  Vrail  Q101_drop_mV')
for v in (5.0,5.1,5.15,5.2,5.25):
    for rf,rw,io,a in (('60m','50m',0,0),('60m','50m',0,3),('105m','50m',0,3),('105m','50m',3,3),('60m','50m',3,3),('105m','100m',3,3)):
        d=settle(v,a,Rf=rf,Rw=rw,Io=io,vth=-2.3)
        print(f"{v:5.2f} {rf:>5} {rw:>6} {io:7} {a:7} {d['vout']:6.3f} {d['rail']:6.3f} {(d['vin']-d['vout'])*1e3:8.1f}")
print('--- soft start at 5.15 V and 5.25 V, nominal and worst Vth')
for v in (5.15,5.25):
    m.ON=f"0 {v} 1 {v}"
    print(v,'1A',m.fmt(m.turn_on(Rl='5'))); print(v,'3A, Vth -1.7, fuse 34m',m.fmt(m.turn_on(Rl='1.67',vth=-1.7,Rf='34m')))
