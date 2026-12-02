#include <stdio.h>
#include <stdlib.h>
__declspec(noinline) int rea_checksum(const char *s){ int h=7; while(*s){ h = h*31 + (unsigned char)*s++; } return h ^ 0x5A5A; }
__declspec(noinline) int rea_clamp(int v,int lo,int hi){ return v<lo?lo:(v>hi?hi:v); }
int main(int argc,char**argv){ const char*in=argc>1?argv[1]:"rea"; printf("%d %d\n", rea_checksum(in), rea_clamp(atoi(in),0,100)); return 0; }
