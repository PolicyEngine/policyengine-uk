"""Throwaway: made-up homes, to compare three versions of the joint charge."""

import base64
import hashlib
import json
import lzma
import zlib

import numpy as np
import pytest

from policyengine_uk import Simulation

DATA = (
    "c-q~4U5_QnaovB}=lf7!nOUVb;kGa~Ah0iF0e&zDV@QptwO6x?-6agc(tr2NepF3QWMxL2I8oiQ{6f;)%dV`f%!m``<Ntp1r|;f>"
    "{NLaF&Hwnn-~9ODFW>ylH~;-_|Nig(+c&pw{`r^x?B`Ga$#>s>{P5{N_?Peh&!>O$@z;Oz=kMNs`>)^p&Cfsn^~3F(?|=CD_ka1X"
    "zy8wq-+lP>-+lV@Uwr?UPycExw{L!U|8JlE#qjC>Zr}X$<DWnMe}DV&=MO)A`03|Q|E>T1?Z<!m^q>6n=YRSB`|m#e`#*j7%U?f!"
    "{^$PVw*T7w_g`Cv-+pcV^4I>?_kY@d=;L3%`)>b{&;RB>{`l$t-Mo+Z&+otc>FZ}a{;K7-zp8AX{_pe|<)3zItk?c@zx_?Wt<(D-"
    "e)#dj$DhCb^M`L5kNNk{e|UQS!;9zq^Y?%K;XCk2AHV-~^ZMIgH!WX0X?y)E4>>fS(Y8*@*-rT8yAS{T^EYQdw7<Ok`yaE6Q{rqX"
    "&r<IXIKgXl?90{uXgBRk2e<cHdu{SK`1J38{`UQk|Mta!u)bXO|8{@=$G`vEKRmry`G5QVuOI*7JFp1rKK=e1X&4(1sapJTYo7;|"
    "h04D!)93a0%ljXk+c5c;BhSC@pE57Ww;c24ya4|2{15;5U;geN{_sEl>p%P*x_z3L!SwsnmT>@IK4C8&`zQbQ8+klCCu>*AFPo@&"
    "$o=KV_n-c0-&*CRwlmBJRQdg97XSVG`?WH;U*5j*%W5fnj9d2SfBEr)_o`XpZT2j_@y)+(>lYQHaouVs#_z9TT+u)6E>54MFMsy4"
    "*m1Z}FQ@E%Q}S#%xtsp_!w(;Rd{NTt_w`?X{Qm!ZbRI8h-0xxD*E|~Qmal&Bowz5o@3LS0_;35od;0BrWBGlnE=7G&S9WXpec7jk"
    "-S?GF2=Dlwv^!sPvupJ@DFOR)G4|Qn@KF-sfa#<d`TESr&2!k(K<cjNYH?J)sIUoT&{4m9*{3=2gD)Se*B1AW7D`Jy`^(wA7tO<D"
    "KUSVZS7oa)#;w|BPc``G^$~<ZXx;W(Z%Sq0RMwtvc2j+`KmYjt+m9bUoPdeP6;-`k6c6{s$4@9y%D$rq&yMc*d7X;+s7!t@o3`XG"
    "1JY81LR{a5qmF*S_jj(YIiVU)NJkO1J_LaFt_89`eK~*n@Uh>&DS+O}>_Aa0H!kkq)~5gQt`p}vs(!rW;?02+NJKep0RI0hmMyu)"
    "2t91Hy2Ug*gV=hKPW3gZH~(6_>xvyWZ8fb{q^;MJ`CHe)UtI2oaUMqdwmjbb;JovyyOJ=cObIM_)cs~3S6;i2pQ*6>V%EV}AfQ^g"
    "G4a$&rK`X7_?>(k16i%;U#*kRoSUGA8JmY3_RhCgC>(w3QagXKPjB&WuZ=i>H(X8CEs#g&0G>>C5MX;DpmQ^^7k8Ev1nA=->cJQF"
    "FQFcwG<n4V(u!R$xu-|d;KYeMlm}fqJQ^;WTgZ579%|z{?;?4cy<^NggPR>_UB13NtH5JfL8?LT>r=LhO`w0%m2^##)^U9%`=?Xs"
    "JJUuf@b~e<JkR*LvwP1D<?_Yn{OK?K*Ka?*|E^DuJLY&Wx8j{R0JjuC-r-F@87(AU=XK@^)@>HUc%6wY&V&_^YRYWAYrL{kB2?_X"
    "Zc9gY-TBjosXS>^)x0c5;&###CF@Ap=;g;8_w#5+hZ%$Aqhcww0>RueEQID|B~l%%b$to#7v(cL?vH)<<z@anhx6hg=VxoT1UP;y"
    "d6-J^gxk%-a;I`_w;uQ61QMlUn90p|l;`rqV|7|b_iJnqEQY!MK41H&HRe8`0H`1}RCZF{JeSD91jxiYzB4E75B_Q+D8hxie|*bE"
    "8El>&BszSc)TXtRJ{3m@B>NF!h<4ft1)#ZBdF+dQz|HvD)XdT@!T8`N3=EW_`k@f!<G8NqfD?{s-4HFiJgJs?8W{~F(Q1q`0g+fd"
    "lnvSOr!<f;FXk+AOuF;3t}ZTap&HB$izBTc-yDfMyLLy@U$6FRXbC8zyK!*O?v9o$)#h#>q?fqkZavmfN6x0O&W_Si?=>SsSf4w}"
    "gAO5)Ni^D74^~ArgL(W!A;I3oOa&(uz4P2v*K~(|F2G&=@#@&?$AB%ViGdeQle^uE9(!UCk^5Mf6dhf}A3m<+FX6tJk#Y|fmE|ji"
    "F+6)%E6;)?MAR3r?S}D$F~+$@Z5^XZQFku<=pao8(laqS#+p?Cd|5q&O^c73sb$)CDkw>a_H|dOS{GVZK4v^FIgC*8dOR!IN!|#9"
    "!%Mo+fsdMx4PEHh*VpO7FGSVs)cJb4Xh}E}FsYl<TBA04m_o7-<?T<3kJmEtpflcXABcooN^gS{FW0olQrMH;1hM?!o*53TIvTgr"
    "EsJZGvc2iyb*~w;@ooudSM3G%ipiCNOGp&J$${uuO?33o^4_#g)GrX~jzotrHIPvKT&FFFj7*uT5i6gwWzsS5cFwldQNhF6?%@%8"
    "n_VVKiN7!mJ_$JMet#Rp1PsDiCeMUdXgGOmj({8=X_Rpntd1xwws~tPI1g`$v@T}}zD|X}@hn5_FL`q#;to%w!xO#>Ny-cQ$~D$F"
    "*Rt2QuAHQ+^p;}JOz83AS@l&I@ZwoEL6veCK@;Yv8^ii;r^cf~ggBQnrO8xv&-X;K?mbV?5tohO;Stl$5Co+C>7&|tNNK4k2DV?#"
    "c-*?Qkzh2H7jVMRGT~m{+L)d&E<PqYNDK66Tbh`R7>&KKdgxp>yQiu;fdMhNrcRy-N9D6<msXDD!i0D@RothUpWPMxS`$H%<oV4{"
    "BpTeLBuPSZO~v1=bXm4<X>;EY`+VsI%EfA$nN3YsqoYJt>L2GTw1Z5&x794UUI}r*y}Ph)Wl^j--NS0nZ>j_8sqieLn4HyD$Thim"
    "raDh<9e}(&7^X43+1!cl?TrOc6kY%YG;Lo06E-8h1TR=4S4iV<b#L;*yT%B<tnDoV8K}BP?19rw8DYl^XdBh)o=6_?a|Jl&oulWJ"
    "S*4xINFk--^kJ{QkTCVx>6`?&_+w;8^?p+|xRqt<j1oad{MFtXwU&J$W{z6U$aqKR-89p0$&e<`hk6u-GcpUlu|~a<pX(=;h<-su"
    "euL9X$#~c(2%aZ+<c+h|b;a~){xCqowO+De+6b4&bKBy^9&UATuwZVs96dT_<OQuxn0s;=2tHP;Qu|Z!3vAi^Z@w|g@U}JBdjj8!"
    "?HFKb(|wVW);H5q;HkRTrs>+(e3C6l_Ie}>>EGKW-1kRoEN1lW;fYXWJ}RHZhO0fL4ARMHodcvcojGuab|J^p8|&j{Op`S-+lqHx"
    "P0E}-HY`$`WXR5b8`I#<Mvyv?$;HIjJ7t0;b4t$md2Vj6Y)mH?*Etc&#U%(RWm;o0$fv8_bQ+<Cbj_=SmTIAxs@4q~y(}ospf&?G"
    "RyAT>qVUC#goD5k*~;Uk@NcF&8)w!p6<dQ#x(WR#Y}NF>Z8J!!yRkN;?M(dNhXw3V%c)AWiNwj6#t@#8vPo*y`(|ccZuT@j+qpQT"
    "f})Zu>iwy7P%Ws$hm^0=JRaskbU)1|y&XUIP>y+hX46YGQ!duY$Zq-tA!^K_WX0AcnKWMIQmNy9jNy_yS>O`*1k;-yfQ=lOdZQ$!"
    "gDLg?A!?1YF$}L77ctGRGzM(BvhRFFl4O1yT#4p!7Dzjvb>$><pYx@(z-OAAZbS6Nl7HId^DXXqXmmS3*|qsZOqu=(GF@Gmem;x&"
    "Lu?I|3}yqD43(Hn_nzH{_Im~r$uf&C+UhCG1WveGI&Oxujx9FHQhQP+K%0Zj@+?$VjDX0@aC2eLfuuJo?%rMz;SH3sWbzaxF>Q|Y"
    "$Z(cm3o!%1n;RLf=UbIpeXSMp@YV&4Dz=^$2HjwaUAHe&!y?N_B$6kOEi*@mNgiCuNs%+gMRgRa7>m175v>Zjvnvi}@gSJl9eaDD"
    "1hI}2q1qbZ0sV~_3o!9M_GR(lsR#620>WmPii)?=9&L{NglbOVw1936SCBf3J*7NHQ93s}lpE<N(?R<nv)w$w(MVx4H;)nMtueXt"
    "foa)4Z7U<2YRSlkJeZBh`W)@&RBIWT9M_&pG9w+bxgQsTt;6JLHjmGCW|+!Rxoqa%(3p4T;)e%4X+iMywP}0nbKeh;x@lX3=9Fu2"
    "v)ZH@g&u6JcVTx=4z8hGCc;W3qH<wVnN4W%{-X~eY%1Vb_RXex#ooi9$?G071P|Z4;K7vZ{7mhOwI+gqktTA|fj^qDOVEgFBqlMV"
    "n13t1!GOK(xXIf&LzQ+w&54%O7&BZ6R*vjoW?X~SBb3@k8c)z%?co-X>ew_fOl+4U)PqHW%sBb)XbneVYiRdFrz+$#B04T@N~AH2"
    "Hmc8+6H#aQr`u3Q3hu1z>(6WT$4~$4rv>=<>$Cd$!Dck<riq4C8l3JU4C|GAMc<o^&Ksu>N#?oP0(-7$!X{$M--I-)(nsDJtk!ag"
    "F)$Pw`3fa0ABpo4N8(F#r%KKK3Q!)bjweglF;C-mw#pd5Yb}QuUf5$Ux>-2fndQSUUD7#8X_Mbux?gu#EzKsxWkao7u)H{`oS<PG"
    "!`n&@z<fL*C6M^_zS^3`e1=*#ZYcMJ2G!c;yZCSq&B9<hRz3ugVJ1Q$KHb*xrnPCASjJ%27cZoVV5Q4*M&H#<E&*(Cw|0J?Yk8|P"
    "mlfW2_l$SfCvb#jqE&I<v+wofdtZ?LMjE>V^N2t0whgt)q#6Qv*dQ~<>~RG)&aG+s&LSwetX}UzedrWbtH4{OE9MLY*KuR2HyRXO"
    "$Pq|yg*v+eE2J>0<PK{bi*?t6OU?e1P*Xh&zKu0(xZ6>oBX08$R{P21%pg(6%{;Tt5I~=gwJh$`6G^wpNFn(wSdeLWbMw<3S0Fk1"
    "ofBGGnjt9;<!Oe9b4FsuSs`NLaS4=6@@darU2R%7&cuXw^Iui3@%JJ5MwO~iOz}7_UgJVUGMwyTmB{t-CX_Ktl~>P{VhF8J0iGuc"
    ";{wi(pg`6|H}28q!RNs<VwU71UjWqph76KY=Vzg2y)G`lNqLGmX+K3*X<MRg7{E1IT>iT8o)4GnO|88}IeKwWz`bgPi@Gm7+9ir3"
    "qw-Dpv&vitpS5RMIfp{uUAgB>9_2XnEWEcFT<=q-<aQ*DRApMpS`3g|J%(=ep2yT5h|XxSr6C7FSpY7?QT7Ef9(sOQJ;@w5ymj18"
    "DTTCe?jY7~oP@GH&HlJ?IYTyiAl+!}fVmJmBT@`>*TJ&q>tSmBwVQ{Rel?F2r}!~*0>{zSqEeaaU)oHPDk)MPDrMx=eB-r4_|{3q"
    "=GiUllfKq=hRZE@WsD(q(sa&>^HTk(_n+7Ze1ZhBG+0uImdNz*pmHCZ`<qKaY21vXlfuQ$t~$ldo^E>*zY^a+n$tCnG+rQTSFUQ}"
    "didb8uoK6v)*kIDF|1-SsA6UY1v5?|P;8xaY3kvjPWr)gk>)$Od$zh{ia}`qlU2IXnPtcjQkR;OZ5=KBc^H#lZL8KD*r4Xe5qQB&"
    "7}758qD2;Zc688@X`&yED?KaQ5xy0f@SD*>SFRmmDY{szg$vAm3;V*(iGt^1uvwh)TdMhdi8nKW^DuHOtj#p@__|-(Qu&^7AV$Fe"
    "@vG63=SOQ!Wprtxnu<*f;KD{6)&~e~cJ3t40HE`Pl&X1gg(^Rb08diJ7j>a1R=FH2VJ%ZiT`|v|rsqMhoZ(HOj<ik^l@W}I6Ydse"
    "xPFA$RzI&iJC{_A9lwr$NaDe5Za`m(3!SMz3XxW&3A)m}cygJ1%rorId}A7aW)^#*4*j&>SV)4mBXRVCd2CvUkkMpQV=`#V5^f?@"
    "ciBi%>>9x3H|dR4IVis@K0sYq;!#i-ViqPWs@G=I=mvVcZpDWaaxw%ZJy&wc{(m1Y;;OetRe@r&7QSM7z1d?ts+Y}P>f+i{hYsMz"
    "L#cMV5U8rO*qqz)3wQ+zGcb2@$yxHq9R*GxZ{3F3XywH-7$Hd&*F4-48f`wY(Jfu3%%N=Wj!uJ6e{vFm(!%9ODl38Y0-Lve*y&4i"
    "EQAs623vODSfcqIs(JA@To`Be5U`_5Cm$R_b%qBR9nUh+x!w?MxY0cYnwQGL^J7qW?{wg8Tp=InNo94hQ#zri$xS1uQ1lR%7|ch$"
    "$^^h;wJX=iPez^r^M#9M;^}(XbgNsL0K3O4n)-?Oj0Tg<Q-ENujZtHV;o7BI{Y6wM6cTGr<}g+DHAUN<gidc>nIPl<8y`wJuhRu~"
    "3>vI5_^^{3Z<51#JV;3|htztj>=I#D_D~%Fa$7qmLTj?Q2MJR7=3<|Q2vIjjJ~l~gc=yV?E_FbkNp2PjOKpA3<V<#^p_JK-@mbc<"
    "oTAN1?*dqc?3QJYlC@0^<Z0jAfG2p}@KSH~sa{IK)WA+?PV<DJ482z7t|!bJL1U4NTGY`^*@_AO9k`eiRYKUv7i<b@9)hz$Fa}sB"
    "m;lBYlC}A|D_G`2L=NRWHu`gv))7pd2sAR1WO8!iAz*DQn=sbr>>uNxSzkA5NVSwvx%|w-O^-Jxt@|!KGjZA)+^}BYxx+9O9*DEA"
    "3_3VwWJqoI>fn^#*$q0#9)rN|P{>NFp3Y3)o`q+bwNk_`VQyz?+sE}HrmmDn;MI_1{W@(xHan4R<2Q6I{Cy7@B;dEqOdE5k>Ls#L"
    "W$cJSj!`fN9kyR@P)p}E{gfyo!Q!bbZ$JpR%)~ZAZ68@@$&z;tga5e@9ne<YN2@ivIh?0AUQ&>C5_hq2jt^1Zn-OP9?-Ibm%|2f|"
    "CL>gGAPJhIsery=6w1_%*nhwlom8?cKAqf}jga+KUyDlsULW<lhQLx@X1*g1V~q$NT02Tbuxzc7DG=h%1&v$bDp}m%*-nezFo(7a"
    "mMl|Jf7XHHMv=Rdo3ONN>5xR23=fwih4#Nayp2`0{Epj?xk8gg<;T%=w)A;*UWXx2p6VPmyj`+vkFB7is_#B>I20_0wYX=Dzu0BZ"
    "fjr9MwAyjZ-U&nr-WmK;;<UL3ICr7Jn>l8UJ}F<92McprC`ms3^Re0ww1azn*?vdrk;PP(Sbg-)!f30(hZj%|WIjIx8*24gXb>sq"
    "Z)UbFExswhFoT&|eB<a~Rp*fc!^s%(S)x~D{#Fk4)nPn^HKQSrIrr(em2KA?fiD5x2;8-Ai)^)VZHwPW<{^$DSKdVU^g8hXGiFQM"
    "#N050S7zg%ebP3fiFBX4BQrQJN;Jv7zz0cRWQ?vyhHD;kWP4cAtX|2v*^FO{=gx^SWQm)y&hA4@rkaux7uyF}FG?_~kH{2>E`daP"
    "MAPd9cNe5~EF70<H>>f9+Lgvoi8CGnjWcKvooW?SS)03ZVOn-@D&9oX+|5AJ^^Ixy@Wk>floaa(zPO-toW$JT4&9(k$RwDI*3a<Q"
    "wq&)8$@Fy7{pNfHw(mvDwKBEq1Vm%7_goh@IE#hWpR0+BRo;pj*e%<u5K-IVq8m7XZBfP?)}Ixx2LjlWVXH$X!!HBTh_wTKpcuqy"
    "&8KA-v|Tlcvm^7h88LeQwZbiv9~(*uIXQ3q1d$F!_%!HD?W|%<CX-TR^lpjB?LqtkYZczg6A+iTCt%HBcwUp^;n5JpJm$dDMb1P)"
    "IW0Y_YuHjz{9e(pWq;wiJMB2r?v$sf6!g_@_8F7~UE(RVw;r8G)xy?0JC`9eDt0ALprSHlmb7`)aQF6Gd^K9Ckazllv+iU|*MLmL"
    "sl%YMQsq}eaK7krBbt6h+>FKMD4j9C8@b`1>aVa~+73ipQ6A*HImbOzKi4O^Ed3#RLR?HCyLxC^C)J-NB<e)d_q0?46UDE2Ba9>$"
    "#;`kt+L(zF9c{7I<jE6&UP~f`JxYnGOZ4|(tPq~QT&$mrNx;9C085FDXt&cwiBCB8|4F*bG;*AZi@jLS&Cb$VZ^X{cD~t};daXp="
    "duNba-Je@~?KdibMRokqJM!izDd6ZN2gJ=>GiKV9n_-x~WO5LB>^q3YyCUg{J_!ZMujnl0m;!15p2Z!@K!8_l4s!~x%@N-wbw)V3"
    "Iz!op5#+iH05J#hOQo97ci9d+Y;(#C;5(+jV31^z$7ibYRVRjmtKfysRcpW5%ipbOJYz`RBy}1sP-UKJnu3Mc;WuR2ZNu)$G?V*1"
    "ld>OsRAjaEg&=6&G1twXb+pek)54t}a+!<COY^ML?Ts`Oj<INbAj!t|WZef_1TbfMO&1Z?Sb*_8lV)lXKqAB3j1lCX-AHgRO+>`T"
    "AWv9%>5oyadCy{4MGU)T*rwYpL6`=^X(UFRwV`OG&G5)JsD`^^+08=4b(ddLZqjsK_#fCEQZ^?s)ITe2+ZT?Uj8$IjLIyU1L&&Kw"
    "#c5b!-C6_R>ZdtTkgXx(z*{)d=dC7-Q5<^PWg5ytfH^A6KtG_DCy@T{;%D|gCYgH-r8G*lj1R4v;ytK)goCK&j5_v89@2rukM$&7"
    "^G4W$QXS#E`BvQ__4UN9E&wVFkI|^TBnN|Opiu%DNj2vis`~lecwg7R94aHDj)#H#bOMfE(T-0<SM}8%Hdd+(%hi4t(Wkae<?BHR"
    "Cgi<whWZFMe{J^pY#^92vh7B(cKubQ70Bi)d5)ynVRCCk@!7|XuBPw=PZ$3k{Aeafn$J&W8qGrtXJ5Q~`?pJ|1=B<qyut>gJYi1d"
    "R3h-Bjp(BdJXU#B=1W3qBx?gdqo}BRrf7%IGL!9N+8onQ6liH75=mBKsPB2H*IW5O3<$vmx28=l)B#ko==FObl$|R3#)*(M93WRc"
    "t@7Od&{S^kd1u#>ZXa)fcsh@;o|2jQJQ42*tHn&W&zk&XnSDrOu+a&mPv6^}Gxiadm7&_JDbH25PFF;&5IUVN_^>?h4J0VzSuiXz"
    "dIVfx;-ZXK*i=~!-IkwWMk)u$+whij&YRL+UFDXavO6zc+AiaA^@nhrb8$m)YJ5}Wyi&#&g{QpSr@r&RP5x0&6%V@LE9jMObV6i*"
    "7cqME!V7AnAsyMsdRCF-7>Pi{#bOSfJIZ^tG}4(bM7DF14s<?lSRzp1IpSY)Vl{7}Tk^o2dd0wO3L}zoDULgZn|01GF<KoJ_e0o<"
    "_-_9BZJS1Sa+s8mEnzIbzA>%0#Bm^x-Uw}Eov_D6(kQa;qMW33z@Ec&WCFv|0$~T~oBdkp43cc@3^`v_eY&>$tTQ4Q`jzuO+b#gK"
    "#B$Y|v#Jv}*kV%x>6jC8naTz6N|~gz*_%fcG^AA*Xcpt+9hM{vcD6T{1Dl2m6w5~C&IE$3Z-q*n-7_eQF%X8XkR{w0DDsdN^DszC"
    "1*XdY{yl-dXq7%aUOlMu=q;|09<I>+_zX99;KW0VX;jLwjdAzB(h%ON=dbepzgYh(%N5UTSPjOPg$Qt-t2s|(cb5>f+Z{<?(b5u9"
    "dZ<^6JCf~L40SHFO}MkU>ZLPIAb=7C0kl7Rwn7tlEdgc=%XNvHxJF|z8rr(y88KiRW~A^s9c0IrODP1Qgg-`8oA<xcX}sJOmRv$5"
    "Zcm1@JM@Ina7b>m6Wi(2DBU#$HR`nx3Dj;Iu|$Y7THP02RRGRM*%)96VdFb&$ou$<xp}`4%jUivlCHU4Hote#PC!LdErNRVDl5?v"
    "k@oP%Xs*|q(NV&OrrMO;nHFmRZykZSdT5cCr?VI5_<YFHwSPUc+S)eL1cT!onpwl>|0a8gS8dQYb7!n;vieqD(XNdIF4r=-F=9yo"
    "U~^v~T+)7%GG{y5SPCgtinFGAvIZm=oH)TRr5hsa;*x|6LU&-%dA1;m$->~Ufe}cRdWh-|IR#L#&q@`8dc{go-B=y6dd9FMkcr|*"
    "(^19a&c(ko=kTmb4ooz7B<BxtwlI0Nog=yLkN6fuy`9lfC9Vf4AiWu#jsz&RWt-iwx<s*p7rU9ywf*nGgd-?L15-`QD+tGrLuVu!"
    "60pQi1TVSWFbv(EY?tv$zKpAcbUXb>%W|g;B<dm20=21ff2JGS078+HLX4NZlAdX$J6sW9byy+$jBZCFJhy}aw~S^ealXd_P5FWy"
    "vT13l5t+h!GsQ?;fa0(s#iWu)3yDdO`YPEI^VC_@m_$6R*ON_}^Py*Ac#V-7SodAt7!n|S0N65m(Bcxh^I{<4yH@XyLP-sONWK*@"
    "!`|dDS6Q5Obf#Ct%S9nF<)Z~Ky5RE*xy$OEwGx?6^nnADg5x^x*iGW$DK$`(%{}Ff-n;o=RBvy_q+0er3`giCK31*@g!Htu{zhza"
    "lj512u4$m#FI=Dr)h9P1qVr41%gNg}S>@<TCL0cnM!MbJ1u>nG;GoO2>$n$5*vy3kk=ss-d$dZ(4_i&NB&BakYj<zY#*AOq!zyM`"
    "vLA=nvd?Muik<VjHM^#^h^sy4G)I>9F4u$lhq(H!SRZ0oXD#8l9J1oe&b+(HgZwWoO8VJJiZJ&o`IYMKnxpT;a6RQVJJQ~j0aEuo"
    "IaGG)X#^{xE5=U?frpf6B=ZShsvECgUdTzq6I`2Ab~QNh4WG)56b~__yWa^yz*HWYvlM!^XvEARoQ(1;oIFD^?HE+zxz?=NH`E33"
    "Kx*R7YAwD=PB^VdEQXWWTq6@XU12+p#k$Hc5zWh2`(!gTDw!&|B?WRX1kp_iuo#}e9y4s#);kK6h()KM?~ttoT<s!~M^Spax+N86"
    "LGUx%Yp{*ZB4gkdo0=!00!s^#fVcnFt46@|nz_!`A_-_{>0}f8s%cB;BHtPv5dK@w0=i<@d|8ssE>Y)pDDV~!4cY8vghVA<GF}2J"
    "8cK5)VNf_tRdUTXqWwuyYy2)uV3}(kCeD(m-C);x+iR_(*6!zIpb#<Xgq`V-#bhPn(P&`~sZ{AKrOMqW%FK%m4m79U6~;L7wb{B&"
    "epk7jlz}&2?*x`R(aI!OzuZyJ5UCxuQ>qq<J-i8KXhh&yp}OM^;Dj~Mmg%8)@YCi`962t2w&}z*&u5TnQ|5Ra`%v1u;Fc!8<TGFI"
    "jms1<@2+W1!Fb<6qc60lHq8~0Nb>L*4x0&tk1Si|$)yEcRt6dQ1gRocKYAbdwOU{hFuhdxo__F9UUs$~27ltr&!#s?L+<B@H7%#9"
    "ITwe;=o@7+*L!KD+X-ghr*m{(ysQQ~jhQ(w*yU$T!x|+M>9m(FVOIl3d%L*F%VHSGut#QCZfpUXF>66}^D>ELlr}_?dRSpK>nQV$"
    "g_ai5>}evJU=7?>kg%ufje^-J(LL98hy!{?zfrbMQkqIQL6!O&Wxmzs!~>(4+7D?|_oe5#y^C8bb1B@Pq$#7;9*Z-N2(>KqBUaf}"
    "wuCJU(8%2yqc-Sg<OG)?f>XIEd_5{Cac!!ft5>S1#o)H;JZi0iwPb(%v_Rjz|I1ImKCZHb{pFwdn~&dnNXCQJDC5R)lCoF=|N5LD"
    "M^Tvsq^*NyyIcG1n{R*mpFh0+Je>XY4SA-#RpMZELfG6Ll@m?Q&maItf`OT1U#Io@E!2={bNgA@tafl|HTXTZD8u@M=hh~b191ac"
    "7hJ$UegE^n@DW}mSh3jQaMednWQAuV_gema)&>;6Z5TmA_OSVOtm%}(M%|w4Y9O+O@$iVwvTF*h&VDm=qn-mbd!o&yW60(>4o*a3"
    "z-iavZS>!?qae|bC=bEc?9{Iq+Hd<_kqy`uu$CS=+WsqyBr!nShO(I{JKIP+X}yhi!~@dop$0p;e%UMoD=MXOGw-aB)iqp<5E4{O"
    "-ngEF0;DS1PKwd!1k-5)!E$<2{WUtO%FcK&rs(Rv=?PSV0=ot~(sohAMr|qj8H}w!yAZSAE`8RuB?lt+CgQ4Bc`uyA_)>GE9&Ium"
    "^1QI8Goyx|{OJWV6}!8O3fIYaA~;-5<V&;G*<uAqU3$>z##Eo&K=ZknKtF*-x930lWORzrfKj!GnaEiwKF4YaHyV||o`cJYc^z|t"
    "!3@DR0T|rMhvR3hkdJ%zcG&_t2nGGy8;=Y;^8t)xPG;pq)XQ~<no6fw&@QO+-FAK3T;=(|Dw5zydOIWTow%eRrocnk`MLoCB81T*"
    "TFevgh>*>^kuRZo?PSRl3&7a@#$T|F=v&=F(FVG3{b2h}P&dF<mi4TYm3|fb>rBaqaUb7YLUZ#tg>p&j%xLpq$JG>r*H!h3^}|U7"
    "Q%<V!-ISo=lf30#xrM-TaRM-V$qZl3woT=Vv>e(hYCRA1m>j{mP|=!HxGD&Vqt>Gt8rlcJP3bQDn+b99IqH;Abv?b^>+TYby@OIM"
    "Ozg6sMcklqu5)2?x2vSdvzG$Bn$jFfuc%X9ZOb9Z)iSu_i2R1_Ed?Q@QCD*@5JP}ohufon$pi9*ugGhbb+Y}=!)29JclfGa*d5;4"
    "xQtH3zwIP0HxUu|zBy2pKwyO*T+#!7kk>?!J8h8hdmkt!jzA}3>BSHRtyXvAwP~Z6s4#H^{h$-k90(KJQ$O~4j4<xM>3WDSkKv}}"
    "dv=?aF`3eYnBIM3tbl~`6(9vIp<C_9!82$xb7UJE)=gWWY8N&ja!fV7P*fka7im5~i7b#3wH7;A_9CdvU*QdrzI7C_80SkSoTq!j"
    "I1Nr$<T!hlu=I=fwk6oJh^=OLtPqg4xv)se-TkcAoa#DX92%?;{EdiI&6sxOSzz|0tW~JpAioeO1jcXo<3EqK9fAK)Ua+#`ssVcr"
    "0vk%NeAZ2$_kEa0yVg8ZWYGyVz-9Z(!0I&{!mKGY+&K<%sZPF1NV(6L5=%%D@86`a1KPi7Um!NYSjRxg0z+f4#wh0DqiREX8kb=s"
    "!|RLH&(->)3}$&yB?3)jzijq0wlN*Fl&v+M-DlRnL+Abmocnc5ajtp0`A$b(8#nuf(RnhX2i037l*Znvg=G7n10-AxoO-U>iGP#s"
    "LwI<7W$G89c4sNGSF@>(>cB6ctyv6>(>3&saoBGe#&iV!cH^0yi0FYQU5f}1rg!5LJsm+GtqTpwH>f~j3f_1=E`;z}i9a%v+HhKv"
    "q}+RIx(j8;#~+@|;w+toTH<8~_UB5~3U4FK%k{*YC8nqcGOHZLmN7CWR!9wca+xPy1U>b@V|d)ypje_|Spxw-897?eO+m0wMStzm"
    "n1z>5V}V?nK!KfWp#utZRIs>2fQEq&Hi!s7z2AvMfQ=HKcItTwu<v=g^gNh@$f7aVHk(Q(E5?TGF`lel6zW;b)$qX4yX?AIT!jb)"
    "!$Y`75#{N}F)^ES5FOyXo+<i{8@E}PNBK}3c~IyP(#Y9jZ5AJ61Laa{N5=I@I|_#1<BA58#4cJTMAZMVGf}EN4F;+9m6B?P{Z^>Q"
    "q2$X)MGu^PXFaV*$mkmn0BEz~iH@>z`b{1CFnoQM$fzwBilH3rYiQrMkPKo(C>X%3)+e3tVH-{@V@9rYRDUzg8eP|77So-TV7r6g"
    "N-4CDOMeM*xd<>nvv6URGQd3+j2w2dmyH}jfy~-AaVc&jWaG)||DjE<M~Tvyr-ct7lZ_?h+$xK1JVESHX(Z#w!)o^M_3ZNv3u;n*"
    "(z{DIBN#c}p58^n8Lh59_1<~%*q9nn-p(Hs=$yvlo6JQ0ey?j*8osVBy#O)Zfhy2$DU36rhaXuc&>?ZC(%LLV<WK+xY%5WJD`lN8"
    "u2#ZzNYM2bhGO}`bi9S9-pEcy*P~Ls$FxLlvvi+IAF{gD*5)>F<X#)6ymixCryu*nov*sK9@3AsXq~r#m}Q@e;4Y|z#xJRDw&U;_"
    "KP(9g!cn<#muCl-A>}|NG+}jg;}SgfXcEoAd!RdC4$_V(XvcNQ#7%4bLqLNTr?MtalE2de^wiDf@ZRu*n6Y@Dn0W<)v9nat!gCC;"
    ")LCmYOT~?=@N(v4qycVDcCW;aPnQRIRz*(H5pz$@TH>@3&KQ;88r_P{!-A2CVw+IBhFD?8-d}v&=134wn_%OD!M3Xb4ha%<W}Mj*"
    "ug%^}arSiu8^QZ^ne93-EH&K;60H$N`Di3-XnI`}YC{GG1plwuKDugWo+Tgz7uj_#-v<VQh{9-c>7yWex+g(j%&xTo-gv{;Lo;0r"
    "it!sAsV&6vWlbn=Mba7x{5F}!`hv9bhTQ^JD@}53_9v7qf@h)EN(u8ih)vg9A|s{D&aq9HVgnb@9t)t|d6}jGm<MXUK&9z+DDtjm"
    "NO&dzvh{j_ZaIbb=jA|6EOmjkAvJZUAfx4`{w;af4ND@hU7O|ji<MR@=j*${Oy#jyFRLP_E=d+<>Ial5Pr5+410x|1D~NXXzKtCJ"
    "YNRqtPrtNP1Z#pPKTM{`G7>h;^&ai*QDjZI72>E~o0@OIVF7397VQ&zLyg+%7u-NZ7))M1SGYNJ;GVvX&3dt!$(SW6Q>pxn8<?db"
    "G7Igr+H4iV+-Z?F)3W6wQVP+8!7(KY(Ah|L!3Z|1!j7$C%-eEfU~6qA5E~4KMxOAitg0HBcnF<DR*9qZcS4I{m{|to`wW+$_%@5-"
    "yR>Wwg-9h%1<g=bEUmgK)LG3^cSc5VfCJM4#=73xmp;RdlhP0GXT%nN?VI92n>loaWsJRVdXGO8YnFR&1vH{mXXXK^FB4uxGG~e9"
    "X<7UR!(h-e5)wp<*{8bcVuFur^$2hSF29kJ6{mz<e>M)v>NvAGk#@0^HrcnVt`2u54$_+`aayuM@$)op-031E{$=F5>l|%*W(|+y"
    "*+CD~eO@o#n%otoI0(uRr4nIPH0bFXCH?G+5l(@hn>`3rm8pCxt?y`t9zrsicu>(%J!CN7(QWjj*12twNLjYCv3?O$n_)uCbt5Qx"
    "X&>-Si_6w}bj#+Sy}KNe2vlF`jqE%+2iXGhSVvRH1#VZq^(J}J+uFxuUPiay%w2Hs^+pJ7ooRbUsUsTIkZ}r_xYx;>YyIs;@szB}"
    ";FMIU(3}?Tr@x~91MPSmEQzI1E!dxBxDi3~vwD-AUGP@3K3sh!+-BTZ7l$>gevF2hxg4E5pxGK@3!Yz1-*{_aHTo~~I44+V;XG5R"
    "&E{>dO$C{+1>c<Jkai|h=C<4fxs~(;;#`+f$ztSyQ#gJYQ!Tqj9#jon55w<y=?73DCD@h&oRS724rPc)u!d`4VkyGcnyC3g9TvTU"
    ">Q>2}57-ragUc?`Xdateg}JAU^)*0OSof>qXH~n@udA0ZS3CsJXCWEb$e=6>hnZ_BO<)-G%E2P57G};Hi<Kq4-&Zr&Jep8^Eh{S;"
    "#qFn~4=<e}WvgcUP(D#;%GlgC+ELZQ=P>035%<O%q+Ke0Lb)FoQB52Tc|lZahBS|j@cJq=<;boxD7-Ay{@YaV<WhoA<V}YnYmt+2"
    "B<>gj=*y@3@fz0}1GG17wlUE<{nXbe@EUI(97#lZpq5-~P&u_%#wPiMnMwgcvAIOVp=C6Akv`G8$QO4`m@B5y;9utj@Zt`C7Tg14"
    "Q6I0bs_2Y}e2<ke0!xHzm(>wGJi!k+gg$bw=3HOo{0oJT6hfCgMaCaxLbTLHMl)3tf*ygk>0-M^#H18+!cJ+c%zT+o$%k;u@jPzG"
    "d>p_d;?nQdf?Ys=f3g<E>Q09ij=1xvUNE2nMw7(Rku~qP4v=pgwNhds3|A&5XU%!gDpI6v{1(6oKb$+?Xhu&PI~~j&n6ASHlWGDJ"
    "dfv9dsVgz%*y)*IVc1fIZm+t>F%i=SEpc0QNXVz2F%ZwQrY!&C3y6E2D&xR?H-xqqDoBy{ZXzf?3OB>Fd8@`Vr(}ua0}%9IfX@@d"
    "5~$uY=c@@dMmIr#?$XD1TiF*e5rR$$?7cccE}*&dwGt~qy1i@JI2ySpo3C8oAS0wrzPB48CcWAcO0LzIsAr)2TyP#JY(p0g@GNd<"
    "gC}`y=(!ShF4F{}_gYw`4)e6!$>Sjz2&A-Bi(gEW;z77wRyTymq>Ai>Ny484u&%eub8g+x;Z)3tmsGTY6a}~Y4f!6UTC^$!F)^Kc"
    "(^Gfr5b2a0ErM0^4wJckk%9w{r4I&F3si!EZP0s=ehTyn@ev;kdslMOA<?!RuP47_Od>4*W(}*@nuZ#BEW@hzF<C0gh(M+RZOMUw"
    "lvxL}J5O}OjJLA9a)?SY{B8rf%F+7XH0deO?Q}^a3EeEJKyHI&;<&CRV!(%$yh_X8RV&3HOrwsJ))jm`l0~f}NxT+dMXOrk{BaEu"
    "yc2XBE1Eh%&W?7f-%UwL)e~|I)DQP`7**uVN#al=H!E?zK}B2=#aHx5KCp_4U(|K*Jp4K~PBCw?7W#tAE{<b-V7V<Y)0laN1ggH?"
    "fQQ;#MI)3{1KB={7U9f*Hx`fq-*Xi;lua9(*Z_^}cdB8EOqv-7SpBiTvvs;u{h@F7WNr<_UhG(>Ilb1iVQl}kh3SbuMNjL|t2!QS"
    "-ZFv2RRV#CO~or|0=6>6xOjT$z?7JsbYO7jsPPU8#|<;)z9)??_O-ges#fO#I57;vRqF+^6t)=ui=(0KVTC~0n>XY``tY#=g8b<*"
    "D>HY*_f*TPrn9uF`ki_V5ftwZng;?a^fOg>KnxK?VCOY=NsMZ-PYyEtpiv6euH#WRFe|3zN>|2KU=2GEc3*TI`%s&jyqfL1ui<p!"
    "wC5XBmd(`}!$ug+j3FkVk!Ey7r)KZj`5pJzVCINckL=l;dRg`NUYxEw=D99tP%zqM7%k;^B42c%255~<3b4d;=`iYL;9=Bxuy5h3"
    "g!Q1Cf^rC=v1_|Ea#DTT3z|?-_EaIsX0v%1rTS(UcU+E@F`~2GnYdFfR{m#~EZKHBmnr7H)Z*QdfD1}>yH!0aU+Dv^L*sX!=VkLK"
    "^_PLN_=P;H@*hRgl;Z^u!a|`}XN(-v6MkO(DVZ!|IJJamZ%cjq*lI9$al$K+zqDY9fF_TF;?JVjQ9V?Ciq}nL&6Z^rcc4<-GjE>D"
    ">O<r=CYBspr*8-3Rf$-iIr0roBJIZ-s~3AG3(k5yX5kArUC4<wHOAk~5v^3x5-r}SLXj2nG()ERhH70#0?Zr&U%RiVO8Hu|7po6J"
    "Y%qWvqH)}9D$!qS5b87-QtMuWE8K^l+FW7guxpvvjv)N-N`k1@<nJI3<xZZ;C0;5_fU5BQE#<NCf@X6m@u~Wm-^fHz!ndctP?V{P"
    "R_65^+LOzGDY|r^=@8gA;xg|wD5i71fIR(b><lHXxBk)S+!QyR%u~mlXN9*DaSAzeBI+XKEt9D#e!34vKzcpVQDg4ailLbe6+}W>"
    "v4+_@*&OrNFI}=-whoe@VRV~q@`gRdYuDlY#0C%Hhk*7=jGkl;R2G3AurFrN5@?z&UUoO`EYfT!-<8QRaxVy(WXg~aOnS6Xv)DSP"
    "qSG|0+3j?w7t;6AAP~C5E@4XcT%wkH3&A{R3uhfz(sb|AaGHGOW{j?zx%_>rC!$@gPQ&mB)*Lg<lA6a5@3ptO+^3ZgMQCQ?7_IN?"
    "gRJB)_#VPVj?Avy!Upvb95~}dP<O}95n*xFeGZ^;4o1a|ln2LXI;0mm$>&xb0bAN3E!0eCrvXEdWxzw7&50^PCQSQlOqH`qv#ATW"
    "b#Jd4Ra3Qi-4>@Nf{5guscBRrhjhwJ@3up&kh!Oi|9(C*?3Ty-BbSv*;Fi%G*(0>B@-Uq0AxUGwX+nA-K`T}FSvpSB7tO8qdBP9>"
    "-0uGekBvfF`QTg)Jz*;10z)<W9=ZDQ?f!j0YHV2^uS1}c2qP7t7VjYe#obbMO^|)0G!QV$GH#?kSxP2IiAFwex6D^a;XThQgv(5L"
    "AtBGo6q-HcwHmosg1-lkXeaXws@(Z<=AmT|vedr<XzH=E{fr+T*`ApD8}>luwV6KRCRtN`Hd>+pf-?rktW&|gb>^+}0xFfk%RLK&"
    "yK$gwCnRw+u>91EyO@3(sh;2ns&A{$cfRnj)|>1DBe|to0W5=i*8D803AAZoMH(n|*BE(QN<uP`MVE#!102qvee~oS-7B7PZY|$}"
    "&Pe2n_$qQ6p?qt`y%`ILW{A46%B5&CK$wcbR_Rb3T$2f&X(IFRm@781oDj(u=VHZJffn(h27fX}!*A30473C|O0~Co`nC=HwiY6("
    "MqBBZHbzPDkn1471ZvaFoWi?m7K1tFNxe7n>b<h~r+3SAh4Tppbd0R~^A^N$-rU84++le{m9I+G&#TBPI=PT`yOgXOIy=J+-2{?{"
    "Id@KDC_=U0k(2_O81`hS>NEnqi!pr20Re|uT{(@PJ<~=>5A&Ee<(dec2_&hIctVV4S9?XX09`N*cT@M_NeI0`zL6)z&sEd=LI^GQ"
    "=Tsd4O%AuIrnUQoO9Rc@HOdH)sgOZ(2U*)#UPDU}Qcnvce!2!Hfv^GJ2Dj)W(}zl#6XT%np;G29x1drVdes3Ce8z-<CZY}dO7y;+"
    "EI8ba>)e!9OvR$wsw>YXaULnj<aP^NQ(n25<Dr+zF?>&_nhW-;Tf^0A%Yn$~4A5)b+rE8@8LiD-#9}^g%FMJUZQaOI+SML8+AggT"
    "#@M?`P^tUKN{jtZ!stMtLvDVP$AQ`zMP84gp8aiaM<6gh2k@H@P<siCOWhbbeLjO?wQqKr0%E@RSGV!1zzol0bw<L7Z_i$SM+F`l"
    "ja4#v#Bv~$BP{M=_l><7pu{3{wM2d`2Y$q-1q3=Lvkh$%L{MKmO=%7B1eUeM;uqsuW0bI4b0*F~iF23(Po;{*|9Jc5f8eKIm%@zg"
    "{rg9s8^2mNzc#Vf2wT=EIsou&Nq_k358r<G%klx)C~GA8yqZVyzy9{0fB5as#totBzWu$Q9<NIf`t&k?eRH2z&n$Wv2VN8cK|qlb"
    "U?leWRrJl6R>RQj^mi+MG+X3|{`8H1G!(1SM06q~>=n!)?6MSv#FL|KYBL+Vq~Z*%uw8HuXLh*K;A9EB_J)gmmjC_zci-W*GsSwn"
    ")$WOhKJ=@yr{ue;9#wbY2#EIgU;I2yD(c)(y6_BdE#J8-HZW@O#R9ebNI&mATY>fDbEB{AzK(r>;<7!jdsf6KPg_i>_wVs@pjEH!"
    "@V&R`+`jYixuW<U8JaoEIH4Ek<k{Cf>zPWbQ)gc<EZF!pcKhbPXaL&W=RN=ViGKpf;TesCXr9HzJlN|_tUSO<AwgAVcd1dZ*#GES"
    "eZaI(pXPKg7yRIEg)8~$nBTvVjy<IDbAUCNz`4?m5|o?}hrXy?T+Ycn!qxpR$a`-~Y*#TN5N77JocI~GFPw!55wC$j-D-UJmv?%D"
    "!}V(o4Y0Thuuoe6(B4&T9H43<6}hI3PAJ<9Wn^!6E42n^{nzOaPche!rE6;5L|}lq@rIHZD*+E^A)}5gi1w$l5n0gIRv&v^pH3|d"
    "&RakR5?!(^P2I1HHvjiu7VZ7VpOFL|f*Nn)*ZwW~!Fe~Sa8~Y`9ikg?s6oGWH_e5gk*0>oYKE0wzi1SuUjeu4Xtn8<Ld=Rz@L>5-"
    "YZtE+ELlnC{G9zXdgVycMrXSb5zA+x)=2*G??!YV)SrQC(^ScmM}>)p(FW4r@78M7<%+0Q-EsSpG=WmyKxBRwPHfk&L$j``d8myJ"
    "L)ZO5S87hEiuU&T7<$p1_o}o<#h+@VqDW7U>Z)`a!JQF{AON6|nElo?(w!>E3_<|aXR_|Y8V*DWVIkHs&Pz;V#7wv5xkh!EU$%Pw"
    "**Cdoa|o$oS<ooB7SNqHl;GGpmM9aFic<<oll1R|3e7{WL_yMAT0Qjw1U|>4$S*<G+}a>@Nl-aOTRb#i3>G$!q6tFjqyI9wlxCWU"
    "7M-;B8^^wgwtXB8Ja@6lAIt>J%1=~AC|JIW9>UP<iRe}_CQEA0+4`ze?$H^!c1GHi5j{j!msb?uE&z6@#2mtDC{9li1&FlTYkIVk"
    "v}b9~y#b}wX(u&L{_qt;Z*@k10xmvTblN}TjyTULnr(M`_O5p?sq_lM#*`vR-DOe=xBPP>JYV`%dhN9^>QVxvV|J%bv6StF(Lg;a"
    "84x4bI->bk9)A38K3T{#FH3HDeLm^I<g}g4IYXj$qN~vfV#j6^<MjB=iB<44vl1p&5Smqs`rDZUcA#l7N6Wyx?+(ii;6P;(3k*x9"
    "|LWS+lPp%(*pAr>Es1Alau)+<w-1dY=K#1M7|HcAtKc=L8!Z*~DPmhlp(ivP!pXUusI`t_BBqI0>)ch-LM82^-d|utF%dnwR%4ds"
    "s*~gnylA7o#>;LmFmeYR$T86?r}paEOOm)kC)-@?6`Sz(&e25LV(QwxHBi(QBBMusz^%(#_Ax7AmM8;c@L$zmZ)TvfvT+X<S_1Gt"
    "g13vlK(7b^Bf#c|{GW;H=x0x-acfdydtJBc%Jq++x>J!>q}f9si0sVbJ!QHzsXi@v=kBZKVLvu?)dP1HRwKbpG}jij)z{V?gVlAo"
    "F5j$;5cP8l@pY;hzYT$2N0eEBR5^KYtQ%vdhH(ABaTI;>Cki0{vAhFx9>-K${b-J*w$>qi7gxJ;lu}zi5vX(0krVfFz~zjN0m#0m"
    "rsXY7o0{od?kHY$cA;v&ZS6<T+~_VMd(dG@+wObQ031}!q8{9(9^A_T8v7}C_jXK!rZL~hDoTy>-BmDSrN^*$s{zh>HJEYsi{2Hy"
    "9KLnjI-+E7+s)8RDv~E||Ge0hU|b7pGp=JSr=Eo#feii{vR>96_PcONefp3}yOQT!8}r9w?)@5`iAs{i4A;T4ch7k7oNTo<iLCST"
    "D_De|aFo>Ij(w95#|XZbt4)cfUZj--Oq57<sjZdV&iXUQk!q`RELJ-no^>1N^mPp}j9@Iy=qE?u#WWq=5Ca4i&F`F*d*W#4q%@s@"
    "XdMP1(=MHQbdYCS;x-{PdU;}Ign&(0+b*b;=Cqr-Inemd$3WDvtv3IK;^_;N9k03?P#g+2Mob82rvsyLz=T@cdoo2eXV#{8+ps?8"
    "29rH;+|sS`mo8Z-0d@s#P1THsDp*#yo<?e4VM(+#yP~xx5Gd%{hYdzAYVb~w8m9%8!6{zZnHtAd&fMijD-o{Gk|+!fk-9FPEMs(Q"
    "|JyPNQ3YMQvhrpS3+x3_fI>T!9H@;RQLPbj7aHt2>Pg~&A!ot6vCJQ}(}<^cWK!9Va{^sGv`+09@Ha1h&#4x%4u%Jwg@9oy^XKc<"
    ")0iF9hGpZcH=rPlptQSo)lveNVc`Ko6swn(XW6oC41ueO;6W%hqZ3`WE;`!=A}dS2lB@><Q<8Y`d04e|=Go#gWT<-q=-lKL;~n3a"
    "fgT#I2FN}ytCd(Roq}InNN>#y$7oBM5%Zf*HJf!6MS(y_T&3;8hxBdmgTZA1^W`|41+cXtI*sku7GZ$UEA;CyT+_h?3X*#kP`?qk"
    "LI@MhS)GnwZ@Lyw^$81ej5An8Y6^FM2UV&R!csl8G4!5WozBd0xr`3QQ+!B+4Nr1(Wx-e86t4^+Q#>e?{%YZN#h6%~ctNo`sG4OQ"
    "iCAPOK4q0$)ws1Ni!(vldhExU<>`WYZ+FY)c7E}2jXYuP*+7abrL^F`iC3Sh_d3as8m#@c?wwUp&o_lMX#k9eAL0yhIeP1TX0Wld"
    "x<=Iw+6W$8Qf~v1W#tRyr%*D2g=C996S~XmxGEZi_#(R<X<fsyFg)Gl1J~APHGYHHl}^~!Y#2=dq-ujan?dm1)lX$H=QBw(!coZ1"
    "DRT6aRY8hf0P0zq8-i(M7W#|FQf<>&&FE?7k|_^SYfg<FSAs+FSTh>+vk>so`U_XOi7VM|dUk3E%NqX(yi}cu)N#F)bJG&XXbjj}"
    "tq>UlEglQ$zqGT%4!+;#wN&{NG~ZzZweH+t{Pge}{QlyEoGr-odhhc&V`@hgQ$3%GGGpDzv6zCKR|+8^YeXrKKKg^(&V_K=FCd#J"
    "_}w@MTpjX70lf<yEEnuPC!+UxWm$sW8k(pVUr@ZQ(uv91ty$iiUWJU|*!=mcAh#d+K6=JeSGyIDM1!J-(cn`->ggOD^*h%6zZAoX"
    "Qs=C)<Jk_Ztk^Te2`Wi|x#PA{?^EBcMnid{cx0d2h-81ls*{al2EZyZBjW_5*-foVMnVZ8c-K547?<g@$gt;e2^lx66nQaiK39V)"
    "3>n*k>`EM%*J>Uvf;7y@?;SdL^EkTH2T*}r7G6>aJ^|eT6s%50up6;VVIp_)9Ju-`6So?uL(i-cfbv37E}S_SQwgeBd<_haGfY!Y"
    "Ik4CgAFE9Sf>=hq!)zZDlP|8D)^&r|0Bi)A@(?7VBp!&~=&zQr&Q-liZnN29O#Lbi4*%+iaOK3fLVu272r0#OvN!NI^Wf}{@XQ;Q"
    "f!>5l&c<G6;awc76d+Okr~%hVV&+3gC4%{%`036_e!+Udoep2NR}dyQ39-_mWpj}^r|Vhur|zTnx=c38o~x?_MTxi*5LBM7)sZQ7"
    "m>2(HzMC`aWtmOu9Y?E<6FM->(lV1y52P>aF&$QlYbRJEWQyy|6r)vwMV1}b0tiQfsTUN`qSmSm><DIk)9%p{DXm<!TB3QYq2sJ?"
    "TjGFe;Do*`9@r|5YH*C3mdGGqrhIygKxm7qNUpZ=S8F*Y_w4IIxevsAc0y0>N;zsix8GIPXQVmqxbDj|u#?hc6=lyJ(U@6#vO$X9"
    "6$CNzFuSiB2m)rP@*y0Sn1@!5r`Ofu5L@K3Ezza8COwS@f}9s>S^HeE4)l{1`auCbt8b4htRrwS5v1Sm+QCC^Gf}O2r<O-m<4^}A"
    "7nOL3qyTc~3|aKBI1tig_JvG<RmAcrK4su>yZA1nW|dWPx?Wq3H?vx1VK@Zes4ECZeQ1S2YqAZkv;m-Ik$~mei445WBP|?kcVBSW"
    "jv!Nsb~tZ0`qtr7vZ2U8Q+T=&s@KHxB<YPSYnnAQVd$)q;u?l`Nb@^UWpe>s(nQwp>t_Qd@p54)Ebp+GY#%~I=V3XsZ0?Wu$tbvx"
    "ceRrp;VM_A#dD6Gi%%SK*KVu<P#5%+y*S?r(TS*cPul~KOY)It)<&Bpgs7|3EZ%t_H9*(8(`+EBLD5thl9u$T;~9}uHS5ky4qNB?"
    "<Ko0cX&q~IjOYbO>gi{>nFg#Ew>Et>T+X;vvn9U>r{W@D<YAVkdd7&;RV$g5;kBkx;{2AV<j6yHK*;U3X)2zODbjFS9mL{bvu34-"
    "d6N(<gOWTWxF)vG^ra$`e)=?}PUR+PnM4x->kPi9XxFZ&aiU=+wA5Wp<LZ93C5&D;bPfnk9(D|O@UO19biDOM6ac;xdPl3Y6?bg4"
    "%>5ri5vCV~lgzA35dM)DFu4MiGdZL4Kmn1AbM$xuC6(UL2GQ!fmRqMiwh<8@e%CZ8%GpDmnF04gB_g3?4&mgqg=aK81Q-olgMU{B"
    "o&z#x38&wbBdzBi?Xj(<SYLfKpi_p0P5p1NE^Icw4{u1L%2sFBr+MFM_mVroh#V6aFmSRth-I|G&jM!ic@}9$@jBCk<bnRoQZPpe"
    "t_%*T42EujGM;8h?t<ft^d@nysy(`<4YL(!Srsuv=4@LWqP=e?z@tx#*?L{@5@;KoVJ(z{4(8_DnB%=HtR~ajQ~WUDJ4n^<z(egf"
    "w3>bw#%p0F{m=`gxc8`A3*aK%oLtTYw9wH~g&prW+l3PC0VKzeP?sQbw&&5n#~DnUM}_3w@#4el2J7qa9ZJC}OTNp|4P{I{^mE^{"
    "=ncD4_MD&;-s|`H6xmMU?-Tr{0{Bu^K!2h}yKZ92GPTZTqAx35XoC`#VAL*8L?xL4Ui~t=HfZK)OBQRP3{<&sHd`TrPz}OjdKR(Y"
    "lMf5Yy8f$`iga2bu0#_!=rN@n#=sN8Qm?VEd}llBqid^K@FQlx&}{AcJL79)J~#PB`f^-@GS_e%a0<0ED9krj)2(8lhIDV5u&Z|V"
    "!kM?7xu20m&AFvBZ1B(JU&uk8nJ$CySj{(Rg$W>;J`pynN<_!bCr{dafu=o!CvP&ljM~bG&XA#cd^!|2uPu0#@LNn6tJD=kJ$fHF"
    "o2)~k(-T53LUZUql;hs7@$`Bob|PF|H8({r-KQniaL^?5r5Nbd&lYH`MqM$U!N=gG;I1*bNvFW4*Ulg$kQ0IP(z2!$)OXWmbM{Da"
    ">B>^?p-)0+`t=c~gU`ZnC;2*aoVWw}$XKNn9SSWlyOHBtv-58221+AUf!FQP^5{wXG#c7ErUrf=+1fX@0An2jK6i59K~W=^L7M_?"
    "t+5#ySY(~6lbpzl-WV7i0Zu{MtO|QDc`i$RUt9aajU<qB8&T9epI~;VT;^WaTe-AaMkFt;fk5v%wsY&gv1jrjSj^@*XFHiNU)l&b"
    "|4cCWySPytq6MWeQ8i!JkzT@YP@CdbiDsJb$xk<%qs{ow()4iGm7T2ahB~?=F^9w3jWt5HS)N5{rdLeoOBkx&g-th3SU$Sl0c0Du"
    "5JE@Jp_5<lH)p^Mcw~>75SgcR+Sa$^)jk|E;ptf3Il_e(&}gD1)kzCCDud9VDremu7LHrNC#kzk_+Xk@5MAJuwz<NLz{(l$?X$EG"
    "2y_e~Da|6KiKb-lRe!@BOaLpWRDhaFY1v}#Rfq*st7i*=Q=f&okd+^P`uYoX&^;5<6d;p2W`?gc1z=nZYjlUauYDoMU9HOD%c*^&"
    "rlUK5fesc&QCr~HzxdrlixZ1^`bm{)P&3|`@~Lm$I!Zg#SI@*dE2@l7IGam3)Iucd1v%(v^E0fB3Z+_wYe@pHcI8U=l55^7!3J8k"
    "!aSf{EzI+x&%Gn*jYu)aPX<FAy-8+CHS<p9*k>T`;xp{cd`v$Jfn;(Pk&=bG4wO5J$w4$R31VC(^!8$HwE$%7D!VZv(dW^Q-tdV^"
    "`nD8mQpaYN1V+W9PAkJ=?;^v5;{#uV2rL`iTdchUBasi{GepcmP+sk^FQqBzBIGo2`TOOnfLOx#Qoa}KT~qh}=hck6OXS8s!Rskm"
    "7|7i5O(lFW%3kpFF3cp^P$&OyFdKQ`IEh?UwQCa~Ay+xTCGfJdo=?cGxY&%sO6*^CDYL5%;Zi6L=^Z&{LJ9hLZf2gjX#p7Co<*l2"
    "Rwal)z6(xpZ|ku(EHLW+=GKYJyTQ^#C}v^?iyci*jXFZNh$$xf{~NVHleW!7Gn6NT`dTOV%Vvjh-QTy6yOOgSixNjUnO$;gTl$@l"
    "6YBNF&8ou3kG)w8($&dU*#*`RJpa^Hk(PzEPcDt4ZI=TnxP>3J)01_`$PIX5W@5va%F!$@1ZzpV5wVW+w36l{2(aVRofE&^b7V-H"
    "h4Y0E&NL8w`+(?fJkxhq<C**PnCt_uw*W)+1dGdeGvvuH3r|ERwzdqdX=HyF74DQ+rdCZx3UDK>RQ*;f?P!VswOn<Dmn4C!<aakn"
    "Viec|AQ+i~gj{CY1}w`E@GU(-jDiVpj6PARL|U5&F_-1A6d9fu`@@vt1_-1Y7V?s?ry)XYYDN<5U79KC2i6s2rHp3MrM{f-nuDE)"
    "dJJFvL)af}{yI!v+G%5kzGqN(eSUyQDuy{P=TbKdW`DPTC@%mF(givVtmqUsJp!{IoMSlGg-~8+v;BEy4A)eaeJAe#We8?pDxuLC"
    "L*0329xKD)g6K%WvZoQZiwkGSn6fVcxI}GMJZ|R(+Wc2p>(yT45}OO8QFhNDHcu(p6Q-@6;?I|=q8SpwVWcM|vZ3O8@-P<KsWv4d"
    "2XCEfgl=j@rsOK9(;Fv3VCI13m)cMbgW!f1OM+v?(*`&u#K6RopEFrd{NAhwfo)O<Mf4$HHjcwF>6Ksx<;t{HbNEX{{GQUHyh$U5"
    "y{i!E3MT24S8ir2O`b(Gc|z`~zRuo2QhXilwtGPFmC%$NnbWU>^+omWt?D7ZVh*z>A40E+kYpN*)V{q#9Znd%OuhmArfdfIdqPz4"
    "s_a3m?sqPs$#CEyoQjNz*-`1aqo<<k3e6!$*@5Uzmx-)i)2V(Pc<GAXtOcRf)^lQUtw5(;ur3>e{4zG({NZaJY9<gvJc!FgWW}60"
    "0h_%Vjxeyz%~_dvWd5DZF<ES+Z(%~hg&38-g!xWqm6wD%PDvI2)r%+uU4<MS%;L8}?iF&}@S>SYE9y5$qeI|-<7PPl$e@?G{Gz|n"
    "FGJj+cZVl|g&S84YS*X5gFByYs~Cb(@qq+@Z8Gli>ee+sxy`)`$uX<ltT=7R25wkm;<mWJF4X2{S%KFxs~eXP1S2jr0W!7;#zJO$"
    "sDoBY4+<U3wF)d)dok3|qhOR;=gF$47QI^!|C)eg&DOkScY-Lqd5cG{<+`C!g<0nqtGna5FaG2yCvO3<t;Z3^6~7bj_w14)nkha#"
    "uB?`mh8s>L3=-3yNj;aKpy^8{z^{cR><h61x!PK5w`C)Lz2iibXr0Rt)hh7z$hym8vnYtzK?{>R)<dc>3Hbn(;xAcJZ?CfEsz~4#"
    "zVpNE20ET_$Kj^$m*cG5>qhsAbxpZUuT*BMycnQ^%U-(P9frw%VTY*c;6J!zsQ2~0&}N2h(W<j8s+L^0$Z#P{*C2PU0VQftiS-N;"
    "a9g?9)c&JL;jB~H11)rE(i!yh@i}|~KGCchr!64(=Mc6eQ|WK_27`~So!tm&L>_{42W4~_or`+yp-y^wSjihHTo2)HF;Vmb&jK9E"
    "1MgBcc+_@>`ZP)56@K2*&C}<@orj1PKxvQ84qR)K-C9I00+O&BUN~CkPNq)Az9g0j5r{rbnBXqTD<|tfb+t-Umr2sQ87;z855Tho"
    "Sdmo_QA?I8Hl8~po!O0to5+RU|6G2ij$KMPj}|0TzQvf@!u)r&&`u{8M<y(IU18eEW@CuEF9RX9GZ%bj$vDn1x;f?#y(h2|D!bli"
    "+H<07^8s{L&aHKA0=gQ$)dewIC+#F;lD5V;!faRp(rskc5y+$k=ItTGn3Y89tmc#^k1dj%Y%|d1ZlzQ+$v>%+)G99wx052T1zAT4"
    "G&o(VR*!{!8xq*Sfw|XY7$<V?>ZoNS@JbJO0JL?p(ydn#E838h<Q04-ym_q5g@Tf-oD`Q0wt&Pu1KQy3;9soH)lA{<$x*$x*EU%%"
    "oqz_omBoJV#d>VkK|`c|FNgtGW6Q$R!IhBEw|K$=rL^1#azk!QKELv84={PL4;}*QGTL=l*AJr2BiRm0z<RyHlTXcrB#=w?B7G$a"
    "B43zCSa-YL*bWm+N=rK9pNk%_SOV<vJG1{-TL{i63@3Qh{@ZS=AgMJm@t6aVZIhK_yoxJ6s8uxSF1VVeheui1G8V?pS#=R;$XmlO"
    "+AmVdr`P;eJuaKQ9cl)=5Q&M*JU1dqJ<p`oObH<6oEyL@y)(FL%sKJWMXF8#80}mt#j+<{!H6)mVUOlOZHY|D<K0;MvN~MDuonB5"
    "wY51$QzPV*Zp7!kb+xZ5YV2A$WW05+f2Ute8A2jD^Z|}p34K-!pm4n*zGWkA@1(JH%hBJP%G`v4Y+!<uxqyp%b_ahSsc%69z7}cE"
    "=}lN&(7vJhYsA~#VS&xors;M2Y*{VfBC@Zp96i^`YO7o|w^(X^1`Z+lJY8eXKf!sIC!JNNR&83FE4%FaS)~oM=DOjjy>fg*O>KCN"
    "BClTQpF=4h4yb4L_j&lbgDDXd56N32`_7j|JjSHbo!V?$MwM#ex5c*hA?BYBd*Dt4)<_b=8?dTVF^g&YK1&i5QF%LRi~rJejWlu`"
    "qtZF_&hz>(cRR;=F&buTJ)Ma@4$|MoUS&#!XQE}o);UCAY}G&$A1+fQU!Y=7Jq(d_N2(SEY<9Ii3q4fwVzN{rBK#vz9D`F(t*C#f"
    "h5dNIMht3jNwKqCP`P&MlzFs^&>1&dOAo&#e%i^(s6>q<1BabIPd!+3xg1ejQ;foJUOk-CeVuKrOQX@pk#(UsMAz^m<#+YVMhF@h"
    "5Q!$lVwGN*U!RTWy55BaZ)+(3OhaAF(7c+-P&O>~zR5nCq6Vj&j<nMLMI>(ZNwZBK6d4_EaL#~5C}33KQ42Z(ao-7WPG7z?W&e&7"
    "D9vmYoSVa3Be9Q;kyIIoE+C*F5$S#)>bx<;${Yv{ObWWGN)B>YyJlNFd)wfRipF*8{2OFGPHV12$TwJAvjY|MN+a(dJ;sJP1hy;`"
    "{eV=x3-n~MX2{p|h7q&ch|&f*%Ik`Y!GE>Qh1G$-4mW>y6mw81xSQ!j>@x7y`PQj}&8zv`Ryx?Bp#lyOnl~VE=yhuxjT1MXeWqWp"
    "lzH-9_}(*utF?@pFw+$R&H>gb6A|b*|7>bRZqo?48@lJxI;ca0T$nhh|2PH2kKTIm_)p}*&~R2i`4feM9c`8p2gr$2nlqYbiLJAE"
    "NuJi9rjB@d-I_;lI#QXIwhY4UIskCV1YUlt;hM-~pp%4bypBBFA)~wt`jfma#lMD)O|+<`8Ybls&CakQ`xa*Xw}WMQu!p@7hz4qU"
    "Zxa-jW|2-G<e6w~XB*qwGn{3m%j7mG9V|8mIlJ!LahVv(A(2i4X;iILMFI5U*6$WiQ=#<O@cVr)3GfFs1a%dn-M6z6mkB10xMPa1"
    "sfSFkLsB7POr@(@%`BqF3repRg5qfhhk*E!#cKUnr50pok!G@G05|JA0G0oBQjLd2(I`y>NKvz(s>oFV>OWvvaucPR4*?CYoYEOb"
    "EEiaiOHib?6b0OjUgIB<U&kS~GyFE0%eT1d%f<~o89*7z>&P?YdU%u$GbMy)8Cbb2kpFJ)d~A$!@uO!qK_ixS4`DntEgs+96ePg&"
    "JB6a@3B9^?AYFSM@!e#e613+gw=h|*Ig!#T$EEnN-mQ@@;_iI~iwy}F=Lp)U9jQXov`@)sSOyWLgc!}qKfN*{h1)ruk+mF(5Ws}7"
    "+7>J!F$o2bOjvAJo1+I!R@lT#0ca9g4T`iCb!%5KS3KRu!l)Vy97Y_m*uBooDaY+AjqEL+!LW}A3x1Av9>Y#f5I@La9!TNsSOH}M"
    "Lx5W!U9HrzAZ%Z6iB%`Dio|OM)G3IFfyjwoL}b0%?N>I&Cu0{$``oyPKiB7Wo&5J)Ar8N?Zdjnpxz01-4Qn3;pAgBMBnEw;Tb-4$"
    "@>~}Z&n6>-CiS-l+s?>gMu<>SYNL;sUTgMl_WM=VY8Lg9iV`qFI&JCiYYn}{P%=>3H~I~wqT(R-S<{rRnAG!?f13heZnt$-iCWhK"
    "<t`3HPE_?5?ud<%#7m6AF8b{d5|kzMLu9;hHoyGxSAqtxc!X=0c>T!9QHo%t0H%ZvHz7&*;<N@J%?nkwnmMgigXWYkiT_%8G@F^2"
    "u!7=G=kKgZ+gE18YR$Fxy6{D7>;N>rD5V2VBvmR*kTXor%60IwC6!oFHXcqzua+W!Wnz6Nrekh3E60-Qdb+yk$#3$GIs+se`s10S"
    "??#3#W^Wbg-3AATo{Ep#^RCw6%5%8ft<+Mi+ZklVT=~Ukv72xsCOH;z!>))$Fc!jgECiTo3Qj6d1A@+gja_;30?=VzHw(nK^pMkx"
    "QI|4yTyMe9#<vM*DmZee*4G;YD#F6X9SpTOEQC3R;C-;=ky7~cTL1CW5`K99Pe1*-E)b^l%MJGVNA8Z4D6hlEuaCi_D6hZ&;Q27P"
    "I81zB{<_z<*|zv~;K2C^n9#bOtaJ9u1X$*aO~Oz-eg3(J2gI=W6W13-CPU)@LHiS$tiRuTiyJUFIr*DUH=*l~_P8_Iw#IQF7Qeo="
    "|7F6rk@ie9e)6TeyXP5Yfwguyirs+UJ^KrqHZ)_qv)WanlWsiGUhZ4OHKuedsYRZ378osK&o`OLoC;i!fxXQJ!YbVGBrK)7lI`R^"
    "@mNClV8KEJyKBD-D9nPP_S*01FP6^XbcHPuNZ`c?aYL0Cqnw}m$3pE|YU5tO2Pthu@hk1ke$qeHzfsGEIrS&<R#JXEv$JbbqB(n1"
    "ca0pwZ{)H~WsCoHi@c#tY}GW$cJNlhu@iSq61&?;Xqd=ZDWP)y!LPKLdqmwuC2ued>tH*pIW$UvUaZKR!gAo9(6i7Aq??>|l0c_D"
    "_@N?A3*>mmE!{0b+09-&z|-8QJ<s~B^v-?RVlGB0_jH)!nEG`-Qnzrf0eP%UHY$wj%`P(|_n`VE$xO<WNB|WA!gyv56EBZj+28hU"
    "r>ZBj8P)^IE4Cw!16JHc0T*-yJeuwp`j^pJ`ym!*CZiS8tDI{6lBp%cwqzBU&^G|7s7&^s1!ib=)=-Wz!a#eidsDx}PiRwSZN2A("
    "eB+@e%C;}@oq$%&fRnR*vCVXA?g|qdg{$~im8e-y{g6GwB_4nbX`te^=61|>ja9hSgS9)aTxG!s#c}KC-86E4_bq6&p`lSxtpniE"
    "tT+DBogx#Vq-@DVEu;V1An{C`WxBfM!DETDsXwYTj-#LOrR$AvI|QVJlE6WDZK}-{gktV+?iN$wbo{&-lnRDY)>1p2X1zNBYE~1I"
    "*iBLC#FgkTCyCve86RfsZbJz-uStC%HMaVYu9JJ!y4n*QjQO9Q%|!7PGJ=@X2HbGqu(N{PxCR1jcF)SvICoo@4K#}1x?88L{wOB&"
    "1)m9d&fjlK&s8{Y_gUmBY>7O^Ef-N`dPi_?0(Ld;WZ4LzSbm;uO;OuxRoEwb8o5O>jN`Z@DpM_2FJM414P-4$cUVCi6rl)*)j<Hr"
    "h(EtQo;=piz4ovG&Sa)dPG*m|*)F$+tZs@HcO}~NP1&}-{_O4E*1Y-|!h5S}fd_hDS_Y~5#di3#-WhVGuYhn_i|eR;0Chi`$agqj"
    "Yp2Em%r6YLNzu0F<{F^a^Xf#T_1q3;>kkyUW@^is>cQHtryBV`vNQs3l3UX;6s&#<c4+GQ!-aOVRmT6AEG<NUig9c_jo`ktQ9R3s"
    "@Rc+=py0iD+uOfKxAuW64sK3{x##_oMjuJ1&~oQkMTs0^rRbh>p%bv7ATh7LuetGU8b3(_G8!HC*&HL&62R=@YaYbou?@Y2$X6Z3"
    "GgyBs;$7^cnn#=15NWe=PRX&;3CrjkMV_8X><RM7V*w+^&KF@n3U3@X#z8PYh3F`Dx1(kupY43LqDR>*N^T#(&Vj@#q3syN(8pNL"
    "G;w<MltgwdnkL%nJ`i@`)>(y)u(w4W0vDlnMI-j@e&q@d3QkpmjIWuXQz|wrByzJ9ew1Z>X!|J<;oQZJRz8kBU81x)Gv0N3l-SIf"
    "`qQrc+f6Zpo`-Nlv6z4uW<7Q;htip7aGt!9oxa8(1JX=3CE91RvS$;66TC#YA&#kpb<Vu$DH|w}tz~BdQie`*jaJl<g=I4W&_EvI"
    "8i_*6WHv>#Cu(NjVk*6ly@8U4A3=NGM=-1$R6l1+qt|F-M2_w>M`3PT;LGY7siG2?IfQ3_u_eq(#2ey3GlkPUCT84U;yS#Zz{SP&"
    "E_`BIig5`(0PvN}3;ycZBTZ>T=645Ty@f17Wx3bA1ZJ}LS%SSgkf%Abe5}vW<P3<M(VJ;9(_;!+@Y0QPh^mUNN6xu)xfU~mTI2X="
    "Jroxf`RQ8Hx3pAdd)As_4wng@1}>P^VTQ~W03W(;2QRXh>E$$dAgR;<aJ-bO2zy(Ul@XKAlX8T~RX<k@t%(M*3T-!Wn%rQb<h?I`"
    "bHP6QIVx0xV;l}=*rR-s5v@Ag5aBK=T-`IZWA9A?ItKQkqZBxq03tGZp%|yg3Y)MsLLcPLb3=84#lie)8OQKV`qbR4%){OtMgy$t"
    "NXDim@`Piewyu|;h0^dN{Ho(cu&sEyaHN*iN5`=^X$$ijy3f%H8^U#cASRCsgvtWUl}H$@S>4QiM%IsmU+C0Ad`;LC<#}RJ%GhkG"
    "w#}Yb1yC{8_Jpzb9)SdeQ5_a`nF8Oo{J8S3$kiLJmZ9TThexhdv?5|3+Iy_6@cdN?ANNO`Bfa#FRW5Rjy^g+Y@OAfnhcEq|SFVjI"
    "B@J8D-{V7D4pcfbYr(<R#20cRr|KA_+o|>KHPwB|T|iE03CKOMo7e+)ay;<465AjN_N5sAYOVi!Z`vKc&hPxLQkGF86k_c_D%)#1"
    "#yWNxhy2E9#CT5YUC805VBY?GnSaNa=sI%-tF>KkO=NX)cfV@+WW|8F*cEEB^(CEAjFj7M+mY4hp3WzJ@mW(`8oaPsovjrzRxY2S"
    "Q{dSwmM-*(lY#g2dpiZ?2&LD7+W-x3F0KgDt5OIh8$B44rf1$RK+FdmkT4F!Dol;DczXVVmygCb%Qg)^VwXb<w<+fJE%@^gZ@ZIT"
    "9_qXYV^}~Cz;%O@%$m}ytHx%TWmY0n)&1nOhja{Ok<$QNjG<h1dq&8?Dp{#;V@kK5+nz&CU&I_MlkX%gm@4$%ajeA~?HOhr3fxy4"
    "&lWk)7cx8x4}^6HHicl&9p1Sva&6&04g)<8HqFtQ0yQ6ivt-CSo=7%vp^kY)EhDuif-iUpX4S_nMB!R$JIxD4EE`!LX2)hc1g1om"
    "E}z{pYm^We^py6YVV)H)XksWi3P;o9-hwcSd5blsshB_v(b0?LGGu|BjYv08UC>LwIw{IN7+8_U*s>W=iy}FJU9YLL-aV$%62kzy"
    "g5PI!CO36GfmEvp3TJ3k2-6ir(kV<(?GcJ>K<Is6y}9e2ISD(_983gBZ4Yl-y09q<StjLWKb$8-wuaA9fVjI*&a$$&oBevyOHh$2"
    "hptmzRTDzgK4=9XKr=gfyDEK^uIV0}29Z}`T~FRHXRTk~67vcxg9>nH<%-Tkdcx(ZT$(9J{+5>bEBZ2cB0Q<LsHrxF^SE-_4~7nI"
    "eFbKpm74%wP;*F15X5frY|km)WoiefW-{lg#sF5${M~7mX6}PD?|8w=@iXn%9Fx2OX5VIvZ&Nskc2J><!WZLG0&?wO?WY73dyeBu"
    "28kJ}E!^^>E`dVm#Sg7X0%Q)rlOI++(#eXfz8|b*5u_()*x)!SPe7`hNZ3e#Gksvrb&7s}@n%8Ns3DOhwmYit4+N0&aL~BFkJ%6A"
    "fiI`I^?(U%J#F11&u=KX`{c3IaIfK+v+{1mqwyG6xA#-KlER61)osjO*&#}`!3EilX{FgL_e$&bV{?rcNh|kmZo7&NalW^EQXHt!"
    "jmz6X)2?PN(=JXx#rDnfk~7dWIS&S{j4Wq3kBm`P(*rL_MMDF_ePMT<_q0%bVZUHxjx?)ul6ar}AzzeZ`7mYZoFZUXxy@AnN{!o7"
    "zQ#823!g+b$B8BpM@Ii<{8~+la2Z!5p0LywWv<zBt6xgvDClz_fH;xOMR8mBQyI?W6n6R$A<D2&X#rOBk~?bbK+CH-r8w6Ws;BhA"
    "PN-j<+>DxM<q#1Bx!-`4Sx6^p8s=Ba8H<@i@+NEo$$F=SdJsPut1G~2W1qaIFpqyNNLE?*4$1W{h)kDJXpE!SjJ;wYXyisyL`sA@"
    "@zP<+1nXMQ-pvx*)hSzXyS~F7j@{*u(rI=Z>JR4}Y*wzMEk>dffM0^ywtL7<Wb;HP1FdZTZe4no=Qv{rSnB=PKxBLW%Y!tW&lRux"
    "F^D_P5o*O5D9wN~p;cT^6|kzAG%7YIkU4sRn#ifIvkDydmuY5HvbZT+^B)~+89ZcmXPr61T_FlzlQbl75ZxN#GN&7T3n1J3dluu*"
    "m0_`MM%dc>x|v{?y9#i`J#3&w7Rumy@_C}L%3`VTz6O4vLUn@s!hYdFwin23JaLJOlG8w|_yB@!BAOWfLp5|Y)qq9gIrhg-|Iwe`"
    "fBWk~DAA~2{sCMjWBGIc>BA4IJHl+RtNdX*ocP5Ln;3?sMfJb~<>cXI6J<v24bT1+)?j*iN#`*;>2zMdgIUpD+XGED6klh{Y5{Y="
    "Z#DsiU1x1qbBN|IKX_VuPG~yU*|PR1T`!kX?GFh<kIl#L%fFCqx)U`lLukX--&#<s_w;JCLuzkNGfYx@JNH)Rv}zV|ww4NV3V4y&"
    "K1;>3=V~Yja&|nV50jM+U|P?Y?S*A`I>bY@wX^~nHEMqCccle}rT6RHa2a}XAiT=7(ciVrrQn)DPJql4R%I<>^rC%vabf{Y;88L&"
    "_WnaS-EWL_l_Yqx%P3TiF>3wQsBz4l6M9|%kN3`QB~&?-Mb+DOmkxonj<D+%HsB2O)b(OYF%e2phdYs?7oBPx0Ql>dJb$yMu)Y5a"
    "e)O3M7T_r|QcveE#F-QI+MAi}(v#Mm0NSG)z?|ndOFE52(>%6{ad+MmwO^X6=r*{Nim5t=icFpoH>&4+z*Y$5HQLQF_Vex(%ci|9"
    "DLfX^hyG?)ww+2QBBi@|7FI^YQn7Ost5JKY#<0i?+ka#x-RFiWG4|p!?b)SUqnWtg`HbMSSnbf}ObRB1PTT1V>tv{4F9}ba534%W"
    "!~2LC#RUVfGfsF1%qi@l0(q)hVNxb5-@bj5Chnf1b;R*Que@^0yOj$CZzx$s_g8YqQ}c$}&t5c3<~B0?;^rY}dr`MB?Wi;O7lQp4"
    "Y=)}qWyup-z)~q+*VRT(J`G&O-1`O;2Fj;n5FmsUTgUubz!lKZ?v`yYKK_VO&(YjUFqp_j>E5Q5oY?kAb@7j@tib}{jh8ioXZ@~{"
    "AOz=pmdy1``CVyCvK0SU&^2yE=TtHLp}i%w$ap%<(?|qyFB_^(UCVznm#8-oJJT;H#|;b$VJAS~O_b6-ifbFyX~nrsZ<OFFcThg}"
    "w)*<<HDi{Q1r|z8E~#nWjUre?0`e<5N~i+pdX<zP7DYDEaq)%vi7!{6?3B)PAdrTlrl{sP1dDvZMv7LiX95y3US%oI+gQsgn&+u@"
    "8dK&_ME6&;j;MF~C6mvNI8xzucfJdr#c<8+?$P1O7T>|_pv&qvR#s+Wi88Ec%P@93=Y$DP{KX(1c(CY$q<fS6n|T-_s7!btET@xs"
    "VAZa5wTu5&Un0qX*N6uJOmR-E7i4bIwU?XhGQ6+I)JLoL`mQMeC-FB#>)x$rZbTYb;nET%yPu=RcnCvM4<DI7&u&VQ){fVbRyXiy"
    "yWSE;k(o;NCR3g%KX(Zvv9nh=<aUYifH=9sqgpS*xa2i4dSAu(#co^>L?u2yp3lZ(;na5AajV&s?1;ofgGRNf!e_AFWs_?=(w?;~"
    "9*64r5ELyCH==2Pn`wu;$$z3ey@c<<2@n=~)vLk+!3a62Wlb4+;y=VZVK=%ln_qQm&%sO9xCLlnK+)4pYrt-`OK3Qyvqnj6`zfDa"
    "07H>k%XAq@77V+k8ORr45BHmk%H&MBL)nz1i75qfPzdYEo%;0+-2v%!nhCuR^`xvDS-Kb|kCu-z;lLcjP%#cGqFC$HwX<t>(%wn~"
    "m6!2Se+kOMQZ)cF#ODQUz*9X<%+bn@ZMpeyW{Hlq#*Sh;a69WqoZeG+`dP^Jj3sTwu<TVcdD1k-z&=@hGYj13M)M7w3xA%pSu2me"
    "UanYC_JWFqiDMVP=gmW0p~<TdmqzOzyEjU<hq}JOt>ff?n}_ajQQ?IKk$OJJo(>}ypWW~!^8NN$RvFdVd|5jf#VNjyqK<>abpjZ9"
    "R45hkq~$ldi;p-H<-6FYY%$|zBN1l~w}EA5XP-434OikWWS@iIMTz6rvs@})ZktW2ecU)Bi*p0u8WczM+v^-2Tnm6pE?`sW@|D(L"
    "dA#aAr*JUpUPS)WC{cIP%$}!hoO6Rj(7W-BwIW%K+AC1ORNu=oUdTq~I{YP~hg!VeC-JA88G-DJcE&kfV7vPUSvw>3w0#(A3@d6I"
    "XQ{YQm$YOmivb79PLFje<!Mb0clFxxZNz>y+*#uYDkEF+q2~2Pd(U}%E~y2=vhVAKg?}D?7v5Ra;ZCyp1U|uIxO(7)*3Ge8Zoerv"
    "`l+k};WBL0BUoZ>U^C7jLp4`(quyjG1<~PWpYs2g_`U!5e~T@Ovj"
)
HOMES = json.loads(zlib.decompress(base64.b85decode(DATA)))
YEARS = list(range(2019, 2027))
SWITCH = "gov.contrib.conservatives.cb_hitc_household"
FLAGS = (
    "is_hbai_dependent_child",
    "is_claimant_or_partner",
    "is_child_or_qualifying_young_person_for_child_benefit",
    "is_child_benefit_payable_for_person",
)
WATCH = (
    "CB_HITC",
    "child_benefit",
    "income_tax",
    "adjusted_net_income",
    "net_income",
    "marriage_allowance",
    "universal_credit",
    "scottish_child_payment",
    "household_net_income",
    "hbai_household_net_income",
    "gov_tax",
    "gov_spending",
    "gov_balance",
    "pension_credit",
    "council_tax_benefit",
    "benefits_reduction",
) + FLAGS


def situation(homes, blank):
    s = {"people": {}, "benunits": {}, "households": {}}
    for h, home in enumerate(homes):
        everyone = []
        for k, f in enumerate(home["f"]):
            names = []
            for i, p in enumerate(f["m"]):
                row = {"age": p["age"]}
                if p["pay"]:
                    job = p["src"] == "job"
                    row["employment_income" if job else "savings_interest_income"] = p[
                        "pay"
                    ]
                if not blank:
                    kind = p["kind"]
                    if kind is None:
                        kind = "young" if p["age"] < 16 else "left"
                    row["current_education"] = {
                        "young": "PRIMARY",
                        "school": "POST_SECONDARY",
                        "upper": "UPPER_SECONDARY",
                        "apprentice": "POST_SECONDARY",
                        "tertiary": "TERTIARY",
                        "ownben": "POST_SECONDARY",
                    }.get(kind, "NOT_IN_EDUCATION")
                    row["is_in_approved_training"] = kind == "trainee"
                    row["is_apprentice"] = kind == "apprentice"
                    row["is_before_child_benefit_terminal_date"] = kind == "terminal"
                    row["receives_benefits_in_own_right"] = kind == "ownben"
                    if p["begun"]:
                        row["age_started_or_accepted_current_education_or_training"] = (
                            p["begun"]
                        )
                for a, b in (
                    ("is_parent", "is_parent"),
                    ("cp", "is_claimant_or_partner"),
                    ("head", "is_benunit_head"),
                    ("dep", "is_hbai_dependent_child"),
                ):
                    if a in p:
                        row[b] = p[a]
                name = f"p{h}_{k}_{i}"
                names.append(name)
                s["people"][name] = {v: {y: x for y in YEARS} for v, x in row.items()}
            s["benunits"][f"b{h}_{k}"] = {
                "members": names,
                "would_claim_child_benefit": {y: f["claim"] for y in YEARS},
                "child_benefit_opts_out": {y: f["opt"] for y in YEARS},
            }
            everyone += names
        s["households"][f"h{h}"] = {
            "members": everyone,
            "region": {y: home["reg"] for y in YEARS},
        }
    return s


def simulate(mode, span):
    reform = {SWITCH: {span: True}} if span else None
    homes = HOMES[mode]
    return Simulation(situation=situation(homes, mode == "blank"), reform=reform)


def tell(tag, data):
    raw = json.dumps(data, separators=(",", ":")).encode()
    text = base64.b85encode(lzma.compress(raw, preset=9)).decode()
    parts = [text[i : i + 380] for i in range(0, len(text), 380)]
    print()
    for n, x in enumerate(parts):
        print(f"@{tag}@{n}/{len(parts)}@{x}")
    pytest.fail("told", pytrace=False)


@pytest.mark.parametrize("what", ["charge", "cb"])
def test_dump(what):
    out = {}
    for mode in HOMES:
        sim = simulate(mode, "2015-01-01.2035-12-31")
        d = out[mode] = {}
        cb = [np.asarray(sim.calculate("child_benefit", y), float) for y in YEARS]
        bits = {v: [np.asarray(sim.calculate(v, y)) for y in YEARS] for v in FLAGS}
        raw = b"".join(x.tobytes() for x in cb + [b for v in FLAGS for b in bits[v]])
        d["same"] = hashlib.sha256(raw).hexdigest()[:12]
        if what == "cb":
            d["cb"] = [[int(round(x * 100)) for x in row] for row in np.stack(cb).T]
            d["flags"] = {}
            for v in FLAGS:
                assert all((b == bits[v][0]).all() for b in bits[v]), v
                d["flags"][v] = "".join(str(int(x)) for x in bits[v][0])
            continue
        c = np.stack([np.asarray(sim.calculate("CB_HITC", y), float) for y in YEARS])
        assert np.all(c == np.rint(c))
        d["charge"] = {
            int(i): [int(x) for x in c[:, i]] for i in np.flatnonzero(c.any(axis=0))
        }
        pay = [p["pay"] for h in HOMES[mode] for f in h["f"] for p in f["m"]]
        for y in YEARS:
            ani = np.asarray(sim.calculate("adjusted_net_income", y), float)
            assert np.allclose(ani, pay, atol=0.01)
    tell(what, out)


def digest(sim, years):
    out = {}
    for v in WATCH:
        try:
            sim.tax_benefit_system.get_variable(v, check_existence=True)
        except Exception:
            continue
        for y in years:
            b = np.asarray(sim.calculate(v, y)).tobytes()
            out[f"{v}{y}"] = hashlib.sha256(b).hexdigest()[:8]
    return out


def test_digests():
    out = {}
    for mode in HOMES:
        out[mode] = digest(simulate(mode, None), YEARS)
    whole = hashlib.sha256(json.dumps(out, sort_keys=True).encode()).hexdigest()
    small = {
        m: {
            v: hashlib.sha256(
                "".join(x for k, x in d.items() if k[:-4] == v).encode()
            ).hexdigest()[:8]
            for v in {k[:-4] for k in d}
        }
        for m, d in out.items()
    }
    tell("digest", [whole, small])


@pytest.mark.parametrize("on", [2021, 2025])
def test_one_year(on):
    seen = {}
    for mode in ("plain", "roles", "blank"):
        off = digest(simulate(mode, None), YEARS)
        sim = simulate(mode, f"{on}-01-01.{on}-12-31")
        new = digest(sim, YEARS)
        moved = sorted(k for k in off if off[k] != new[k])
        c = np.asarray(sim.calculate("CB_HITC", on), float)
        always = simulate(mode, "2015-01-01.2035-12-31").calculate("CB_HITC", on)
        same = bool((c == np.asarray(always, float)).all())
        seen[mode] = [[k for k in moved if not k.endswith(str(on))], len(moved), same]
    tell(f"one{on}", seen)
