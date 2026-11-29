* SPDX-FileCopyrightText: 2026 Thomas Mohaupt
* SPDX-License-Identifier: MIT
* Fitted by hand, NOT manufacturer models. Vth/Kp are set by .param in the caller.
* AO4407A targets (AOS datasheet Rev 11, June 2013, typical): Vth -2.3 V (-1.7 to -3),
* Rds 8.5 mOhm @-20V, 10 mOhm @-10V, 12.7 mOhm @-6V, gFS 21 S @-10A,
* Ciss 2060 pF, Coss 370 pF, Crss 295 pF, Rg 2.4 Ohm.
.model AO4407A VDMOS pchan Vto={vth} Kp=22 mtriode=2.36 Rd=3.75m Rs=3.75m Rg=2.4
+ Cgs=1.76n Cgdmax=1.2n Cgdmin=295p a=0.5 Cjo=500p m=0.4 vj=0.7 Is=1e-11 N=1.1 Rb=5m lambda=0.005 ksubthres=0.1
* 2N7002: generic estimate, not fitted to a specific datasheet.
.model N7002 VDMOS nchan Vto={vthn} Kp=0.25 Rd=1 Rs=0.2 Rg=10 Cgs=25p Cgdmax=20p Cgdmin=5p a=0.5 Cjo=15p Is=1e-11 lambda=0.01 ksubthres=0.1
.model JPSW SW(VT=0.5 VH=0.01 RON=0.05 ROFF=1G)
