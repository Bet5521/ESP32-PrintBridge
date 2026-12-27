// Independent structural verifier for the XQX (HP LaserJet M1005 MFP) encoder.
// Build: cc -O2 -Wall -Wextra -Werror tests/xqx.c main/drivers/xqx/xqx.c
//               main/drivers/hp1020/jbig_ar.c -o tests/xqx
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../main/drivers/xqx/xqx.c"

typedef uint8_t U;
static uint32_t be32(const U *p){
 return (uint32_t)p[0]<<24|p[1]<<16|p[2]<<8|p[3];
}
typedef struct {
 const U *p;size_t n,at;
} Input;
static int feed(void *ctx,U *out,int n){
 Input *in=ctx;
 if(in->at+n>in->n)return 0;
 memcpy(out,in->p+in->at,n);in->at+=n;
 return 1;
}
static U *saved;
static size_t saved_len;
static bool keep(U *p,size_t n){
 saved=p;saved_len=n;return true;
}
typedef struct { U *p;size_t n,cap; } Output;
static Output outbuf;
static bool collect(U *p,size_t n){
 if(outbuf.n+n>outbuf.cap){
  size_t cap=outbuf.cap?outbuf.cap*2:65536;
  while(cap<outbuf.n+n)cap*=2;
  U *q=realloc(outbuf.p,cap);if(!q)return false;
  outbuf.p=q;outbuf.cap=cap;
 }
 memcpy(outbuf.p+outbuf.n,p,n);outbuf.n+=n;return true;
}
static int fail(const char *msg){fprintf(stderr,"XQX FAIL: %s\n",msg);return 1;}
static const U *find_sig(const U *p,size_t n,const char *s){
 size_t m=strlen(s);
 if(n<m)return NULL;
 for(size_t i=0;i+m<=n;i++)if(!memcmp(p+i,s,m))return p+i;
 return NULL;
}

// Validate the full XQX chunk sequence per foo2zjs/foo2xqx.c:write_plane().
static int verify_frame(const char *label){
 if(!saved||saved_len<512)return fail("missing or truncated output");
 static const char pjl[]="\033%-12345X@PJL JOB\n";
 if(memcmp(saved,pjl,sizeof pjl-1))return fail("missing PJL JOB header");
 const U *sig=find_sig(saved,saved_len,",XQX");
 if(!sig)return fail("missing ,XQX signature");
 const U *p=sig+4,*end=saved+saved_len;
#define CHUNK(t,n) do{ \
 if(p+8>end)return fail("truncated chunk header"); \
 if(be32(p)!=(t))return fail("unexpected chunk type"); \
 if(be32(p+4)!=(n)){fprintf(stderr,"expected items %u got %u\n",(unsigned)(n),be32(p+4));return fail("unexpected chunk items");} \
 p+=8; \
}while(0)

 CHUNK(1,7);
 for(int i=0;i<7;i++){
  if(p+12>end)return fail("truncated START_DOC item");
  if(be32(p+4)!=4)return fail("START_DOC item size != 4");
  p+=12;
 }
 CHUNK(3,15);
 for(int i=0;i<15;i++){
  if(p+12>end)return fail("truncated START_PAGE item");
  if(be32(p+4)!=4)return fail("START_PAGE item size != 4");
  p+=12;
 }
 unsigned jbig_chunks=0,total=0;
 for(;;){
  CHUNK(5,4);                           // XQX_START_PLANE
  if(be32(p)!=0x80000000||be32(p+8)!=(jbig_chunks?48:64))
   return fail("START_PLANE header item");
  p+=12;
  if(be32(p)!=0x40000000||be32(p+8)!=0)return fail("START_PLANE plane item");
  p+=12;
  if(!jbig_chunks){
   if(be32(p)!=0x40000002||be32(p+4)!=20)return fail("missing 20-byte BIH item");
   const U *bih=p+8;p+=28;
   if(be32(bih)!=256)return fail("BIH dl/dh/planes");
   if(be32(bih+4)!=4992)return fail("BIH width");
   if(be32(bih+8)!=7016)return fail("BIH height");
   if(be32(bih+12)!=128)return fail("BIH L0");
   if(bih[16]!=0||bih[17]!=0)return fail("BIH MX/MY");
   if(bih[18]!=3||bih[19]!=0x5c)return fail("BIH order/options");
  }else{
   if(be32(p)!=0x40000003||be32(p+8)!=1)return fail("continuation plane item");
   p+=12;
  }
  if(be32(p)!=0x80000001||be32(p+8)!=0xdeadbeef)return fail("START_PLANE end item");
  p+=12;
  if(p+8>end)return fail("truncated JBIG chunk");
  uint32_t t=be32(p),n=be32(p+4);p+=8;
  if(t!=7||n>65536||p+n>end)return fail("invalid JBIG chunk");
  p+=n;jbig_chunks++;total+=n;
  CHUNK(6,0);                           // XQX_END_PLANE
  if(p+8<=end&&be32(p)==5)continue;     // continuation band
  break;
 }
 CHUNK(4,0);
 CHUNK(2,0);
 static const char eoj[]="\033%-12345X@PJL EOJ\n\033%-12345X";
 if((size_t)(end-p)<sizeof eoj-1||memcmp(p,eoj,sizeof eoj-1))return fail("missing PJL EOJ trailer");
 printf("%s: %u JBIG chunks, %u compressed bytes, %zu total bytes\n",
        label,jbig_chunks,total,saved_len);
 return 0;
}

int main(int argc,char **argv){
 if(argc==3){
  FILE *f=fopen(argv[1],"rb");
  if(!f)return fail("cannot open PWG input");
  fseek(f,0,SEEK_END);long sz=ftell(f);fseek(f,0,SEEK_SET);
  U *in=malloc(sz>0?sz:1);
  if(!in)return fail("out of memory");
  size_t n=fread(in,1,sz,f);fclose(f);
  Input src={in,n,0};
  int pages=xqx_raster(&src,feed,collect);
  if(pages<1)return fail("xqx_raster failed on PWG input");
  FILE *o=fopen(argv[2],"wb");
  if(!o)return fail("cannot open XQX output");
  size_t w=fwrite(outbuf.p,1,outbuf.n,o);
  fclose(o);free(outbuf.p);free(in);
  return w==outbuf.n?0:fail("short XQX write");
 }
 size_t cap=4+1796+3508*(1+20*(1+128));
 U *in=malloc(cap);
 if(!in)return fail("out of memory");
 memset(in,0,cap);
 memcpy(in,"RaS2",4);
 U *h=in+4;
#define U32(o,v) do{ h[(o)]=(U)((v)>>24); h[(o)+1]=(U)((v)>>16); h[(o)+2]=(U)((v)>>8); h[(o)+3]=(U)(v); }while(0)
 U32(276,300); U32(280,300);                       // 300 dpi
 U32(372,2480); U32(376,3508);                     // A4 @ 300dpi
 U32(384,8); U32(388,8);                           // bits per color / pixel
 U32(392,2480); U32(396,0); U32(400,18);           // bytes per line / sgray (CUPS_CSPACE_SW)
 size_t pos=4+1796;
 for(int y=0;y<3508;y++){
  in[pos++]=0;      // repeat = 0
  in[pos++]=128;    // rest of line white (CUPS RLE)
 }
 Input src={in,pos,0};
#ifdef DEBUG_XQX
 {
  Page *p=calloc(1,sizeof(Page));
  memcpy(p->head,in+4,1796);
  p->buf=malloc(CAP);p->s.file=p;p->s.byte_out=output;
  Input s2={in+4+1796,pos-4-1796,0};
  bool ok=page(p,&s2,feed,false);
  fprintf(stderr,"debug page=%d pos=%d y=%d w=%u r=%u dpi=%u bits=%u cs=%u\n",
          ok,p->pos,p->y,get(p->head+372),get(p->head+376),get(p->head+276),
          get(p->head+388),get(p->head+400));
  int n=ok?finish(p):0;
  fprintf(stderr,"debug finish=%d\n",n);
  free(p->buf);free(p);
 }
#endif
 int pages=xqx_raster(&src,feed,keep);
 if(pages!=1){fprintf(stderr,"  pages=%d\n",pages);return fail("xqx_raster did not emit exactly one page");}
 if(verify_frame("XQX blank frame OK"))return 1;
 free(saved);saved=NULL;saved_len=0;

 // Deterministic noisy page: >65536 compressed bytes forces multiple 64 KiB
 // JBIG bands, exercising continuation START_PLANE / END_PLANE framing.
 uint32_t rnd=0x12345678u;
 pos=4+1796;
 for(int y=0;y<3508;y++){
  in[pos++]=0;
  for(int i=0;i<2480;i+=128){
   int len=2480-i>128?128:2480-i;
   in[pos++]=(U)(257-len);
   for(int k=0;k<len;k++){rnd=rnd*1664525u+1013904223u;in[pos++]=(U)(rnd>>24);}
  }
 }
 Input noisy={in,pos,0};
 if(xqx_raster(&noisy,feed,keep)!=1)return fail("xqx_raster failed on noisy page");
 int rc=verify_frame("XQX multi-band frame OK");
 free(saved);free(in);
 return rc;
}
