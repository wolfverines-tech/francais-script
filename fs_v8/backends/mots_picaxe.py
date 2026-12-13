"""Mots réservés du BASIC PICAXE : liste complète de l'éditeur officiel
(coloration syntaxique). Un nom de variable ou de constante ne doit pas
les reprendre, sinon le compilateur PICAXE refuse le programme."""
from __future__ import annotations

MOTS_RESERVES = frozenset("""
adcconfig adcsetup adcsetup2 and andnot atan b0 b1 b10 b11 b115200_16
b115200_20 b115200_32 b115200_4 b115200_40 b115200_64 b115200_8 b12
b1200_16 b1200_20 b1200_32 b1200_4 b1200_40 b1200_64 b1200_8 b13 b14
b14400_16 b14400_20 b14400_32 b14400_4 b14400_40 b14400_64 b14400_8 b15 b16
b17 b18 b19 b19200_16 b19200_20 b19200_32 b19200_4 b19200_40 b19200_64
b19200_8 b2 b20 b21 b22 b23 b24 b2400_16 b2400_20 b2400_32 b2400_4 b2400_40
b2400_64 b2400_8 b25 b26 b27 b28 b28800_16 b28800_20 b28800_32 b28800_4
b28800_40 b28800_64 b28800_8 b29 b3 b30 b300_16 b300_20 b300_32 b300_4
b300_40 b300_64 b300_8 b31 b31250_16 b31250_20 b31250_32 b31250_4 b31250_40
b31250_64 b31250_8 b32 b33 b34 b35 b36 b37 b38 b38400_16 b38400_20
b38400_32 b38400_4 b38400_40 b38400_64 b38400_8 b39 b4 b40 b41 b42 b43 b44
b45 b46 b47 b48 b4800_16 b4800_20 b4800_32 b4800_4 b4800_40 b4800_64
b4800_8 b49 b5 b50 b51 b52 b53 b54 b55 b57600_16 b57600_20 b57600_32
b57600_4 b57600_40 b57600_64 b57600_8 b6 b600_16 b600_20 b600_32 b600_4
b600_40 b600_64 b600_8 b7 b76800_16 b76800_20 b76800_32 b76800_4 b76800_40
b76800_64 b76800_8 b8 b9 b9600_16 b9600_20 b9600_32 b9600_4 b9600_40
b9600_64 b9600_8 backward bcdtoascii bcdtobin bintoascii bintobcd bit bit0
bit1 bit10 bit11 bit12 bit13 bit14 bit15 bit16 bit17 bit18 bit19 bit2 bit20
bit21 bit22 bit23 bit24 bit25 bit26 bit27 bit28 bit29 bit3 bit30 bit31 bit4
bit5 bit6 bit7 bit8 bit9 booti2c bptr bptr0 bptr1 bptr2 bptr3 bptr4 bptr5
bptr6 bptr7 bptrdec bptrinc branch button calibadc calibadc10 calibfreq
call case clear clearbit cls com compflag compsetup compvalue cos count cr
daclevel dacsetup data dcd debug dec define dig dir0 dir1 dir2 dir3 dir4
dir5 dir6 dir7 dirs dirsa dirsb dirsc dirsd disablebod disabletime
disconnect do doze eeprom else elseif em16 em20 em32 em4 em40 em64 em8
enablebod enabletime end endif endrem endselect error exit flag0 flag1
flag10 flag11 flag12 flag13 flag14 flag15 flag2 flag3 flag4 flag5 flag6
flag7 flag8 flag9 flags flagsh flagsl for forward freq fvr1024 fvr2048
fvr4096 fvrsetup get gosub gosubs goto halt hi2cflag hi2cin hi2clast
hi2cout hi2csetup hibernate high hint0flag hint1flag hint2flag hintflag
hintsetup hpwm hpwmduty hpwmout hserflag hserin hserinflag hserinptr
hserout hserptr hsersetup hshin hshout hspiin hspiout hspisetup i2cbyte
i2cfast i2cfast16 i2cfast20 i2cfast32 i2cfast4 i2cfast40 i2cfast64 i2cfast8
i2cfast_16 i2cfast_20 i2cfast_32 i2cfast_4 i2cfast_40 i2cfast_64 i2cfast_8
i2cmaster i2cread i2cslave i2cslow i2cslow16 i2cslow20 i2cslow32 i2cslow4
i2cslow40 i2cslow64 i2cslow8 i2cslow_16 i2cslow_20 i2cslow_32 i2cslow_4
i2cslow_40 i2cslow_64 i2cslow_8 i2cword i2cwrite if ifdef ifndef inc
include infra infrain infrain2 infraout input input0 input1 input2 input3
input4 input5 input6 input7 inputtype inv irin irout is it_3v0 it_3v3
it_3v5 it_4v0 it_4v5 it_5v0 it_raw_h it_raw_l k125 k250 k31 k500 k62 kbin
kbled keyin keyled keyvalue let lf lookdown lookup loop low lsbfirst
lsbfirst_h lsbfirst_l lsbpost lsbpost_h lsbpost_l lsbpre lsbpre_h lsbpre_l
m1 m16 m2 m32 m4 m64 m8 max min mod msbfirst msbfirst_h msbfirst_l msbpost
msbpost_h msbpost_l msbpre msbpre_h msbpre_l n1200 n1200_4 n1200_8 n19200
n19200_16 n19200_32 n19200_64 n2400 n2400_16 n2400_4 n2400_8 n300 n300_4
n38400 n38400_32 n38400_64 n4800 n4800_16 n4800_32 n4800_4 n4800_8 n600
n600_4 n600_8 n76800 n76800_64 n9600 n9600_16 n9600_32 n9600_64 n9600_8
nand nap ncd next no_data no_end no_table nob nor not off on or ornot
outpin0 outpin1 outpin2 outpin3 outpin4 outpin5 outpin6 outpin7 outpins
outpinsa outpinsb outpinsc outpinsd output output0 output1 output2 output3
output4 output5 output6 output7 owin ownoreset ownoreset_bit owout
owresetafter owresetafter_bit owresetbefore owresetbefore_bit owresetboth
owresetboth_bit owresetfirst owresetfirst_bit pause pause_int pauseus peek
peeksfr picaxe picaxe08 picaxe08m picaxe08m2 picaxe08m2le picaxe14m
picaxe14m2 picaxe18 picaxe18a picaxe18m picaxe18m2 picaxe18m2_c picaxe18x
picaxe20m picaxe20m2 picaxe20x2 picaxe28 picaxe28a picaxe28x picaxe28x1
picaxe28x2 picaxe40x picaxe40x1 picaxe40x2 pin0 pin1 pin2 pin3 pin4 pin5
pin6 pin7 pins pinsa pinsb pinsc pinsd play poke pokesfr port porta portb
portc portd pot ptr ptr0 ptr1 ptr10 ptr11 ptr12 ptr13 ptr14 ptr15 ptr2 ptr3
ptr4 ptr5 ptr6 ptr7 ptr8 ptr9 ptrdec ptrh ptrinc ptrl pullup pulsin pulsout
put pwm pwmdiv16 pwmdiv4 pwmdiv64 pwmduty pwmfull_f pwmfull_r pwmhalf
pwmhhhh pwmhlhl pwmlhlh pwmllll pwmout pwmsingle random read readadc
readadc10 readdac readdac10 readfirmware readi2c readinternaltemp readmem
readoutputs readowclk readowsn readpinsc readportc readrevision readsilicon
readtable readtemp readtemp12 reconnect rem reset resetowclk restart resume
return rev reverse rfin rfout run s_w0 s_w1 s_w2 s_w3 s_w4 s_w5 s_w6 s_w7
select sensor serin serout serrxd sertxd servo servopos set setbit setfreq
setint setintflags settimer shiftin shiftout shin shout sim simspeed
simtask sin sleep slot sound spifast spiin spimedium spimode00 spimode00e
spimode01 spimode01e spimode10 spimode10e spimode11 spimode11e spiout
spislow sqr srlatch srreset srset step stop suspend swap switch switchoff
switchon symbol t1200 t1200_4 t1200_8 t19200 t19200_16 t19200_32 t19200_64
t1s_16 t1s_20 t1s_32 t1s_4 t1s_40 t1s_64 t1s_8 t2400 t2400_16 t2400_4
t2400_8 t300 t300_4 t38400 t38400_32 t38400_64 t4800 t4800_16 t4800_32
t4800_4 t4800_8 t600 t600_4 t600_8 t76800 t76800_64 t9600 t9600_16 t9600_32
t9600_64 t9600_8 table tablecopy task terminal then time timer timer3
tmr3setup to toflag toggle togglebit touch touch16 trisc tune ultra
undefine uni_crrd uni_eral uni_rdsr uni_read uni_setal uni_wrdi uni_wren
uni_write uni_wrsr uniin uniout until vartoascii w0 w1 w10 w11 w12 w13 w14
w15 w16 w17 w18 w19 w2 w20 w21 w22 w23 w24 w25 w26 w27 w3 w4 w5 w6 w7 w8 w9
wait while word write writei2c writemem xnor xor xornot
""".split())
