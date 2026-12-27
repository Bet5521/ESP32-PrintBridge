#include "../main/drivers/hp1020/raster.c"
#include <stdio.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
int main(void){
#ifdef _WIN32
 _setmode(_fileno(stdin),_O_BINARY);_setmode(_fileno(stdout),_O_BINARY);
#endif
 Page p={.width=4960,.height=7016,.stride=624,.buf=malloc(CAP)};
 p.s.file=&p;p.s.byte_out=output;
 for(int i=0;i<7016;i++){if(fread(p.lines[i&1],620,1,stdin)!=1)return 1;line(&p);}
 int n=finish(&p);fwrite(p.buf,1,n,stdout);return n?0:1;
}
