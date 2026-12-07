typedef unsigned int u32; typedef int i32; typedef long long i64; typedef unsigned long long u64; typedef unsigned long usize; typedef unsigned char u8;
extern void* dlopen(const char*, int); extern void* dlsym(void*, const char*); extern char* dlerror(void);
extern long write(int, const void*, unsigned long); extern void _exit(int);
extern int clock_gettime(int, void*); extern int open(const char*, int, ...); extern long read(int, void*, unsigned long); extern int close(int);
static void ps(const char* s){ long n=0; while(s[n]) n++; write(1,s,n); }
static void num(i64 v){ char b[24]; int i=23; if(v==0)b[i--]='0'; int neg=v<0; if(neg)v=-v; while(v){b[i--]='0'+(v%10); v/=10;} if(neg)b[i--]='-'; write(1,b+i+1,23-i); }
static void* H; static void* S(const char* n){ void* p=dlsym(H,n); if(!p){ps("missing ");ps(n);ps("\n");_exit(9);} return p; }
typedef struct { i32 type; u32 dimCount; const u32* dims; float scale; i32 zp; } OT;
static i32 (*mc)(void**),(*ao)(void*,const OT*),(*sv)(void*,u32,const void*,usize),(*aop)(void*,i32,u32,const u32*,u32,const u32*),(*iio)(void*,u32,const u32*,u32,const u32*),(*mf)(void*),(*cc)(void*,void*const*,u32,void**),(*cf)(void*),(*ec)(void*,void**),(*si)(void*,i32,const OT*,const void*,usize),(*so)(void*,i32,const OT*,void*,usize),(*cmp)(void*),(*ef)(void*);
static u64 now(){ long ts[2]; clock_gettime(1,(void*)ts); return (u64)ts[0]*1000000000ull+(u64)ts[1]; }
static u64 apu_ipi(){ char b[16000]; int fd=open("/proc/interrupts",0); if(fd<0) return 0; long n=read(fd,b,15999); close(fd); if(n<=0) return 0; b[n]=0; for(long i=0;i+7<n;i++){ if(b[i]=='a'&&b[i+1]=='p'&&b[i+2]=='u'&&b[i+3]=='_'&&b[i+4]=='i'&&b[i+5]=='p'&&b[i+6]=='i'){ long ls=i; while(ls>0&&b[ls-1]!='\n')ls--; long j=ls; while(j<n&&b[j]>='0'&&b[j]<='9')j++; if(j<n&&b[j]==':')j++; while(j<n&&b[j]==' ')j++; u64 v=0; while(j<n&&b[j]>='0'&&b[j]<='9'){v=v*10+(b[j]-'0');j++;} return v; } } return 0; }
static int shim_pid=0;
static u64 shim_ticks(){ if(!shim_pid){ char b[16]; int fd=open("/mnt/data-android/local/tmp/shim.pid",0); if(fd>=0){ long n=read(fd,b,15); close(fd); if(n>0){b[n]=0; int v=0; for(long i=0;i<n&&b[i]>='0'&&b[i]<='9';i++)v=v*10+(b[i]-'0'); shim_pid=v;}} } if(!shim_pid) return 0; char path[32]="/proc/"; int l=6; int x=shim_pid; char t[8]; int ti=0; if(!x)t[ti++]='0'; while(x){t[ti++]='0'+(x%10);x/=10;} while(ti)path[l++]=t[--ti]; const char* tl="/stat"; for(int k=0;tl[k];k++)path[l++]=tl[k]; path[l]=0; char b[600]; int fd=open(path,0); if(fd<0)return 0; long n=read(fd,b,599); close(fd); if(n<=0)return 0; b[n]=0; int i=0; while(i<n&&b[i]!=')')i++; i++; int tok=0; u64 u=0,s=0; while(i<n&&tok<13){ while(i<n&&b[i]==' ')i++; u64 v=0; while(i<n&&b[i]>='0'&&b[i]<='9'){v=v*10+(b[i]-'0');i++;} if(tok==11)u=v; if(tok==12)s=v; while(i<n&&b[i]!=' ')i++; tok++; } return u+s; }
static int gi;
static int A(void* m,int type,int ndx,const u32* dims,float sc,int zp,const void* val,usize len){ OT t={type,(u32)ndx,dims,sc,zp}; int idx=gi++; i32 r=ao(m,&t); if(r) return -1000-r; if(val){ r=sv(m,idx,val,len); if(r) return -2000-r; } return idx; }
static int OP(void* m,int code,int ni,const int* in,int no,const int* out){ u32 a[8],b[4]; for(int i=0;i<ni;i++)a[i]=(u32)in[i]; for(int i=0;i<no;i++)b[i]=(u32)out[i]; return aop(m,code,(u32)ni,a,(u32)no,b); }
#define K 2048
#define N 2048
#define MB 128
static u8 W8[N*K], IN8[MB*K], OUT8[MB*N]; static i32 BIAS[N];
static void* devs[8]; static char dn[8][64]; static int ndev;
int main2(void);
void _start(void){ ps("fc5 dev="); num(DEV); ps("\n");
  dlopen("/system/lib64/liblog.so",2);dlopen("/system/lib64/libbinder_ndk.so",2);dlopen("/system/lib64/libnativewindow.so",2);dlopen("/system/lib64/libvndksupport.so",2);dlopen("/apex/com.android.os.statsd/lib64/libstatssocket.so",2);dlopen("/system/lib64/libneuralnetworks_packageinfo.so",2);
  H=dlopen("/apex/com.android.neuralnetworks/lib64/libneuralnetworks.so",2); if(!H){ps("dlopen: ");ps(dlerror());ps("\n");_exit(3);} _exit(main2()); }
int main2(void){
  i32 (*gc)(u32*)=S("ANeuralNetworks_getDeviceCount"); i32 (*gd)(u32,void**)=S("ANeuralNetworks_getDevice"); i32 (*gn)(const void*,const char**)=S("ANeuralNetworksDevice_getName");
  mc=S("ANeuralNetworksModel_create"); ao=S("ANeuralNetworksModel_addOperand"); sv=S("ANeuralNetworksModel_setOperandValue"); aop=S("ANeuralNetworksModel_addOperation"); iio=S("ANeuralNetworksModel_identifyInputsAndOutputs"); mf=S("ANeuralNetworksModel_finish"); cc=S("ANeuralNetworksCompilation_createForDevices"); cf=S("ANeuralNetworksCompilation_finish"); ec=S("ANeuralNetworksExecution_create"); si=S("ANeuralNetworksExecution_setInput"); so=S("ANeuralNetworksExecution_setOutput"); cmp=S("ANeuralNetworksExecution_compute"); ef=S("ANeuralNetworksExecution_free");
  u32 n=0; gc(&n); for(u32 i=0;i<n;i++){ void* d=0; gd(i,&d); const char* nm=0; gn(d,&nm); devs[ndev]=d; int j=0; while(nm[j]&&j<63){dn[ndev][j]=nm[j];j++;} dn[ndev][j]=0; ndev++; }
  for(usize i=0;i<(usize)N*K;i++) W8[i]=(u8)((i*7)&0xff);
  for(usize i=0;i<(usize)MB*K;i++) IN8[i]=(u8)(i&0x7f);
  for(int i=0;i<N;i++) BIAS[i]=0;
  int d=DEV; int M=(DEV==3?128:128);
  ps("device "); ps(dn[d]); ps(" M="); num(M); ps("\n");
  void* m=0; mc(&m); gi=0; u32 di[2]={(u32)M,(u32)K}, dw[2]={(u32)N,(u32)K}, db[1]={(u32)N}, do_[2]={(u32)M,(u32)N};
  int in=A(m,5,2,di,0.0078125f,128,0,0), w=A(m,5,2,dw,0.0078125f,128,W8,(usize)N*K), b=A(m,4,1,db,0.00006103515625f,0,BIAS,(usize)N*4), o=A(m,5,2,do_,0.0234375f,128,0,0);
  i32 z=0; int f=A(m,1,0,0,0,0,&z,4); int ins[4]={in,w,b,f}, outs[1]={o}; i32 r=OP(m,9,4,ins,1,outs); if(!r)r=iio(m,1,&in,1,&o); if(!r)r=mf(m);
  if(r){ps("build rc=");num(r);ps("\n");return 0;}
  void* comp=0; void* dv[1]={devs[d]}; r=cc(m,dv,1,&comp); if(!r)r=cf(comp); if(r){ps("compile rc=");num(r);ps("\n");return 0;}
  OT ti={5,2,di,0.0078125f,128}, to={5,2,do_,0.0234375f,128};
  int ok=0; for(int w2=0;w2<5;w2++){ void* e=0; if(ec(comp,&e))continue; r=si(e,0,&ti,IN8,(usize)M*K); if(!r)r=so(e,0,&to,OUT8,(usize)M*N); if(!r)r=cmp(e); if(!r)ok++; ef(e);} 
  i64 acc=0; for(int k=0;k<K;k++) acc += (i64)(IN8[k]-128)*(i64)(W8[k]-128);
  double real=(double)acc/(128.0*128.0); i64 expect=(i64)(real/(3.0/128.0)+0.5)+128; if(expect<0)expect=0; if(expect>255)expect=255;
  ps("correct out8[0]="); num(OUT8[0]); ps(" expect="); num(expect); ps("\n");
  u64 i0=apu_ipi(),s0=shim_ticks(),t0=now(); ok=0; int iters=50;
  for(int it=0;it<iters;it++){ void* e=0; if(ec(comp,&e))continue; r=si(e,0,&ti,IN8,(usize)M*K); if(!r)r=so(e,0,&to,OUT8,(usize)M*N); if(!r)r=cmp(e); if(!r)ok++; ef(e);} 
  u64 t1=now(),s1=shim_ticks(),i1=apu_ipi();
  ps("ok=");num(ok);ps(" us/op=");num((i64)((t1-t0)/iters/1000));ps(" apu_ipi=");num((i64)(i1-i0));ps(" shim_ticks=");num((i64)(s1-s0));ps(" gops=");num((i64)((double)M*K*N*2*iters/(double)(t1-t0)));ps("\n");
  return 0;
}
