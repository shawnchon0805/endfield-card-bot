// 环带斗牌（斗地主规则）求解器：确定化采样 + 启发式推演 + 逐轮淘汰
// ddz <me:0|1|2> <warlord:0..2|-1> <hand> <n0,n1,n2> <seen|-> <lastOwner|-1> <lastMove|-> <knownWarlordCards|-> <ms>
// 座位按出牌顺序 0->1->2；warlord=-1 时评估抢军阀胜率
#include <vector>
#include <array>
#include <string>
#include <algorithm>
#include <numeric>
#include <functional>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <thread>
#include <atomic>
using namespace std; typedef unsigned long long u64; typedef array<signed char,15> H;
const char*RK="3456789TJQKA2BR";
enum{PASS,SOLO,PAIR,TRIO,TRIO1,TRIO2,STR,PCH,PLANE,PLANE1,PLANE2,QUAD2,QUAD22,BOMB,ROCKET};
struct M{int t=PASS,r=0,l=1,n=0;H c{};};
int total(const H&h){int s=0;for(int x:h)s+=x;return s;}
void addc(M&m,int r,int k){m.c[r]+=k;m.n+=k;}
bool beats(const M&a,const M&b){ if(b.t==PASS)return true; if(a.t==ROCKET)return true; if(b.t==ROCKET)return false;
 if(a.t==BOMB)return b.t!=BOMB||a.r>b.r; return a.t==b.t&&a.l==b.l&&a.r>b.r;}
void kick(const H&h,M b,int k,int sz,bool full,vector<M>&o){ // k 组、每组 sz 张的带牌
 int e[15],n=0; for(int r=0;r<(sz==1?15:13);r++) if(!b.c[r]&&h[r]>=sz) e[n++]=r;
 if(n<k)return;
 auto w=[&](int r){int q=h[r]-sz; return r+q*14+(r>=12?20:0)+(h[r]==4?40:0);};
 sort(e,e+n,[&](int a,int c){return w(a)<w(c);});
 if(!full||k>4){ M m=b;int g=0;for(int i=0;i<n&&g<k;i++){ if(e[i]>=13&&(m.c[13]||m.c[14]))continue; addc(m,e[i],sz);g++;} if(g==k)o.push_back(m); return;}
 int lim=min(n,9); function<void(int,int,M)> f=[&](int i,int g,M m){ if(g==k){if(!(m.c[13]&&m.c[14]))o.push_back(m);return;} for(;i<lim;i++){M q=m;addc(q,e[i],sz);f(i+1,g+1,q);} }; f(0,0,b);
}
void gen(const H&h,const M&last,bool full,vector<M>&o){
 o.clear(); int T=last.t; bool L=T==PASS;
 auto simple=[&](int t,int k){ if(L||T==t) for(int r=L?0:last.r+1;r<15;r++) if(h[r]>=k){M m;m.t=t;m.r=r;addc(m,r,k);o.push_back(m);} };
 simple(SOLO,1);simple(PAIR,2);simple(TRIO,3);
 for(int r=0;r<13;r++){ if(h[r]>=3&&(L||r>last.r)){ M m;m.r=r;addc(m,r,3); if(L||T==TRIO1){m.t=TRIO1;kick(h,m,1,1,full,o);} if(L||T==TRIO2){m.t=TRIO2;kick(h,m,1,2,full,o);} }
  if(h[r]==4&&(L||r>last.r)){ M m;m.r=r;addc(m,r,4); if(L||T==QUAD2){m.t=QUAD2;kick(h,m,2,1,full,o);} if(L||T==QUAD22){m.t=QUAD22;kick(h,m,2,2,full,o);} } }
 auto chain=[&](int k,int mn,int t0,int t1,int t2){ if(!(L||T==t0||(t1&&(T==t1||T==t2))))return;
  for(int s=L?0:last.r+1;s<12;s++) for(int l=1;s+l<=12&&h[s+l-1]>=k;l++){ if(l<mn||(!L&&l!=last.l))continue; M m;m.r=s;m.l=l;for(int i=0;i<l;i++)addc(m,s+i,k);
   if(L||T==t0){m.t=t0;o.push_back(m);} if(t1){ if(L||T==t1){m.t=t1;kick(h,m,l,1,full,o);} if(L||T==t2){m.t=t2;kick(h,m,l,2,full,o);} } } };
 chain(1,5,STR,0,0);chain(2,3,PCH,0,0);chain(3,2,PLANE,PLANE1,PLANE2);
 for(int r=0;r<13;r++) if(h[r]==4){M m;m.t=BOMB;m.r=r;addc(m,r,4);if(beats(m,last))o.push_back(m);}
 if(h[13]&&h[14]){M m;m.t=ROCKET;m.r=13;addc(m,13,1);addc(m,14,1);o.push_back(m);}
}
const int TS=1<<20; struct Memo{vector<u64>k;vector<signed char>v;Memo():k(TS,~0ull),v(TS){}}; thread_local Memo*mm=nullptr;
int steps(H&h,int c){ // 最少手数；c=飞机剩余带牌位
 u64 K=c;for(int i=0;i<15;i++)K=K<<3|h[i]; size_t p=(K*0x9E3779B97F4A7C15ull)>>44; if(mm->k[p]==K)return mm->v[p];
 int s=0,q=0,t=0;for(int i=0;i<15;i++){ if(h[i]==4)q++;else if(h[i]==3)t++;else if(h[i])s++; }
 int b; { int rk=h[13]&&h[14]; int s2=s-2*rk; b=q+t+rk+max(0,s2-t-2*q-c); if(rk)b=min(b,q+t+max(0,s-t-2*q-c)); }
 for(int k=1;k<=3;k++){int mn=k==1?5:k==2?3:2; for(int st=0;st<12;st++){ int l=0;while(st+l<12&&h[st+l]>=k)l++; if(l<mn)continue;
   for(int x=l;x>=mn;x--){ for(int i=0;i<x;i++)h[st+i]-=k; int v=1+steps(h,k==3?min(7,c+x):c); for(int i=0;i<x;i++)h[st+i]+=k; if(v<b)b=v; } } }
 mm->k[p]=K;mm->v[p]=b;return b;}
// 打法参数：2/A/K 控制力, 炸弹, 王炸, 小王, 大王, 领出大小, 领出张数, 跟牌门槛, 对手<=2/<=5/<=9 张时的紧迫度, 压队友门槛, 队友牌上限, 自己出牌上限, 小牌负担, 领出控制牌惩罚
const int NP=17; typedef array<double,NP> Par;
Par DEF={{.257,.020,-.041,.574,1.6,.673,.549,.031,.069,-.296,3.272,1.855,1.198,.423,9.525,13.83,.033}};
double val(H&h,const Par&P){ double c=0; for(int r=0;r<13;r++)if(h[r]==4)c+=P[3]; if(h[12]<4)c+=P[0]*h[12]; if(h[11]<4)c+=P[1]*h[11]; if(h[10]<4)c+=P[2]*h[10]; if(h[13]&&h[14])c+=P[4];else c+=P[5]*h[13]+P[6]*h[14];
 double lo=0; for(int r=0;r<8;r++)if(h[r]==1||h[r]==2)lo+=8-r; return steps(h,0)-c+P[16]*lo;}
struct S{H h[3];int n[3],w,cur,own;M last;const Par*pp[3]={&DEF,&DEF,&DEF};};
struct Rng{u64 s;unsigned operator()(){s^=s<<13;s^=s>>7;s^=s<<17;return s>>16;}double u(){return ((*this)()&0xffffff)/16777216.0;}};
void domove(S&s,const M&m){int p=s.cur; if(m.t!=PASS){for(int i=0;i<15;i++)s.h[p][i]-=m.c[i];s.n[p]-=m.n;s.last=m;s.own=p;} s.cur=(p+1)%3; if(s.last.t!=PASS&&s.own==s.cur)s.last=M();}
double mscore(S&s,const M&m){ // 越小越好
 const Par&P=*s.pp[s.cur];
 int p=s.cur; H r=s.h[p];for(int i=0;i<15;i++)r[i]-=m.c[i]; if(s.n[p]==m.n)return -100; double v=val(r,P);
 bool lead=s.last.t==PASS; if(lead)v+=P[7]*m.r-P[8]*m.n; else v+=.01*m.r;
 int en=99; for(int q=0;q<3;q++)if((q==s.w)!=(p==s.w))en=min(en,s.n[q]);
 if(m.t==SOLO&&en==1)v+=1.0+(14-m.r)*.2; if(m.t==PAIR&&en==2)v+=.7+(12-m.r)*.12;
 if(lead&&p!=s.w){int q=3-p-s.w; if(s.n[q]==1&&m.t==SOLO)v-=(q==(p+1)%3?3.:1.); if(s.n[q]==2&&m.t==PAIR)v-=(q==(p+1)%3?2.:.7);}
 return v;}
M policy(S&s,Rng&g,vector<M>&o){ const Par&P=*s.pp[s.cur]; int p=s.cur; gen(s.h[p],s.last,false,o); if(o.empty())return M();
 double b=1e9;int bi=0; for(int i=0;i<(int)o.size();i++){double v=mscore(s,o[i])+g.u()*.15; if(v<b){b=v;bi=i;}}
 if(b<-50||s.last.t==PASS)return o[bi];
 bool en=(s.own==s.w)!=(p==s.w); double d=val(s.h[p],P)-b;
 if(en){int k=s.n[s.own];double u=k<=2?P[10]:k<=5?P[11]:k<=9?P[12]:0; return d>-u+P[9]?o[bi]:M();}
 if(o[bi].t>=BOMB||s.n[s.own]<=3)return M(); return d>P[13]&&s.last.r<P[14]&&s.last.n<=2&&o[bi].r<=P[15]?o[bi]:M();}
int roll(S s,Rng&g){ vector<M>o; while(1){ for(int p=0;p<3;p++)if(!s.n[p])return p==s.w; domove(s,policy(s,g,o)); } }
H parse(string a){H h{}; for(char ch:a){ if(ch=='1'||ch=='0'){ if(ch=='1')h[7]++; continue;} const char*q=strchr(RK,toupper(ch)); if(q&&*q)h[q-RK]++;} return h;}
string str(const H&h){string s;for(int i=0;i<15;i++)s+=string(h[i],RK[i]);return s.empty()?"PASS":s;}
bool classify(const H&c,M&m){ vector<M>o; M none; gen(c,none,true,o); int n=total(c); int bt=-1; for(auto&x:o)if(x.n==n&&(x.t>bt)){m=x;bt=x.t;} return bt>=0;}
void deal(S&s,int me,const H&unk,const H&kw,Rng&g){ // unk=未知牌（不含已知军阀底牌）
 int d[54],n=0;for(int i=0;i<15;i++)for(int k=0;k<unk[i];k++)d[n++]=i; for(int i=n-1;i>0;i--)swap(d[i],d[g()%(i+1)]);
 int x=0;for(int q=0;q<3;q++)if(q!=me){ H h{};int need=s.n[q]; if(q==s.w){h=kw;need-=total(kw);} while(need-->0&&x<n)h[d[x++]]++; s.h[q]=h; s.n[q]=total(h); if(!s.n[q]){s.h[q][0]=1;s.n[q]=1;} } }
// 自对弈调参：ddz tune <秒>
double duel(const Par&A,const Par&B,int games,unsigned seed,int NT){ atomic<int> W{0},N{0},id{0}; vector<thread>T; for(int t=0;t<NT;t++)T.emplace_back([&]{mm=new Memo; int k; while((k=id++)<games/2){ Rng g{(seed+k)*0x9E3779B97F4A7C15ull|1};for(int i=0;i<5;i++)g();
   int d[54],n=0;for(int i=0;i<15;i++)for(int j=0;j<(i<13?4:1);j++)d[n++]=i; for(int i=53;i>0;i--)swap(d[i],d[g()%(i+1)]);
   S s; for(auto&h:s.h)h=H{}; for(int i=0;i<51;i++)s.h[i%3][d[i]]++; int w=0;for(int q=1;q<3;q++)if(val(s.h[q],DEF)<val(s.h[w],DEF))w=q; for(int i=51;i<54;i++)s.h[w][d[i]]++; for(int q=0;q<3;q++)s.n[q]=17+3*(q==w); s.w=s.cur=w;s.own=-1;
   for(int side=0;side<2;side++){ S z=s; for(int q=0;q<3;q++)z.pp[q]=((q==w)==(side==0))?&A:&B; Rng h=g; int r=roll(z,h); W+=side==0?r:!r; N++; } } delete mm;}); for(auto&t:T)t.join(); return (double)W/N; }
int tune(double sec){ int NT=max(1u,thread::hardware_concurrency()-4); auto t0=chrono::steady_clock::now(); auto el=[&]{return chrono::duration<double>(chrono::steady_clock::now()-t0).count();};
 Par sc={{.1,.08,.06,.3,.3,.12,.12,.02,.02,.12,.6,.3,.2,.2,1.5,1,.01}}; Par best=DEF; Rng g{777123}; unsigned seed=1; int acc=0,tr=0;
 while(el()<sec){ Par c=best; for(int i=0;i<NP;i++)if(g()%3==0){double u=0;for(int j=0;j<6;j++)u+=g.u()-.5;c[i]+=u*1.4*sc[i];} tr++;
  if(duel(c,best,12000,seed,NT)>.506){ seed+=100000; if(duel(c,best,50000,seed,NT)>.5045){best=c;acc++;} } seed+=100000; }
 printf("试 %d 采纳 %d\n最终 vs 初始: %.2f%%\n{{",tr,acc,100*duel(best,DEF,200000,900000001,NT)); for(double x:best)printf("%.3f,",x); puts("}}"); return 0;}
int main(int c,char**a){
 if(c>2&&!strcmp(a[1],"tune"))return tune(atof(a[2]));
 if(c<10){puts("args");return 1;} int me=atoi(a[1]),w=atoi(a[2]);H hand=parse(a[3]);S b;sscanf(a[4],"%d,%d,%d",&b.n[0],&b.n[1],&b.n[2]);
 H seen=parse(a[5]),kw=parse(a[8]);b.own=atoi(a[6]);int ms=atoi(a[9]);b.w=w;b.cur=me;b.h[me]=hand; H lm=parse(a[7]);
 if(total(lm)&&!classify(lm,b.last)){puts("ERR lastMove 牌型不合法");return 1;}
 H unk;for(int i=0;i<15;i++){unk[i]=(i<13?4:1)-hand[i]-seen[i]-((w!=me&&w>=0)?kw[i]:0);if(unk[i]<0){fprintf(stderr,"WARN 牌数超出 %c\n",RK[i]);unk[i]=0;}}
 if(total(hand)!=b.n[me]){printf("ERR 手牌 %d 张，应为 %d\n",total(hand),b.n[me]);return 1;}
 int NT=max(1u,thread::hardware_concurrency()-4); auto t0=chrono::steady_clock::now(); auto el=[&]{return chrono::duration<double,milli>(chrono::steady_clock::now()-t0).count();};
 if(w<0){ // 抢军阀：随机底牌后自己当军阀先手
  atomic<long> W{0},N{0},W2{0},N2{0}; vector<thread>T; for(int t=0;t<NT;t++)T.emplace_back([&,t]{mm=new Memo;Rng g{0x1234567ull*(t+3)+99};
   while(el()<ms){ for(int j=0;j<2;j++){ S s=b; s.w=j?(me+1+g()%2)%3:me; s.n[0]=s.n[1]=s.n[2]=17;s.n[s.w]=20;s.cur=s.w;s.own=-1; H z{}; 
     if(!j){int d[54],n=0;for(int i=0;i<15;i++)for(int k=0;k<unk[i];k++)d[n++]=i; H u=unk; for(int k=0;k<3;k++){int x=k+g()%(n-k);swap(d[k],d[x]);s.h[me][d[k]]++;u[d[k]]--;} deal(s,me,u,z,g);} else deal(s,me,unk,z,g);
     int r=roll(s,g); if(!j){W+=r;N++;}else{W2+=!r;N2++;} } } });
  for(auto&t:T)t.join(); printf("COUP 当军阀胜率 %.1f%%  当拓荒者胜率 %.1f%%  (n=%ld)\n",100.*W/N,100.*W2/N2,(long)N);return 0;}
 int sum=0;for(int q=0;q<3;q++)if(q!=me)sum+=b.n[q]; if(total(unk)+((w!=me)?total(kw):0)!=sum)fprintf(stderr,"WARN 未知牌 %d 张，对手共 %d 张\n",total(unk)+(w!=me?total(kw):0),sum); // 识牌偶有误差时近似求解
 mm=new Memo; vector<M>o; gen(hand,b.last,true,o); for(auto&m:o)if(m.n==total(hand)){printf("BEST %s  (直接出完)\n",str(m.c).c_str());return 0;}
 if(o.empty()){puts("BEST PASS  (要不起)");return 0;}
 sort(o.begin(),o.end(),[&](const M&x,const M&y){return mscore(b,x)<mscore(b,y);}); if(o.size()>26)o.resize(26); if(b.last.t!=PASS)o.push_back(M());
 int K=o.size(); vector<int>al(K);iota(al.begin(),al.end(),0); vector<atomic<long>>W(K),N(K);for(auto&x:W)x=0;for(auto&x:N)x=0;
 int R=max(1,(int)ceil(log2(K))); for(int rd=0;rd<R;rd++){ double end=ms*(rd+1.)/R; vector<thread>T;
  for(int t=0;t<NT;t++)T.emplace_back([&,t,rd]{mm=new Memo;Rng g{0x9876543ull*(t+1)+rd*7919ull+5};
   while(el()<end){ S s=b;deal(s,me,unk,kw,g); u64 sd=g.s; for(int i:al){Rng q{sd};q();S z=s;domove(z,o[i]);int r=roll(z,q);W[i]+=(r==(me==w));N[i]++;} } delete mm;});
  for(auto&t:T)t.join(); sort(al.begin(),al.end(),[&](int x,int y){return (double)W[x]/N[x]>(double)W[y]/N[y];}); if(rd<R-1)al.resize(max(2,(int)(al.size()+1)/2)); if(K==1)break; }
 printf("BEST %s  胜率 %.1f%% (n=%ld)\n",str(o[al[0]].c).c_str(),100.*W[al[0]]/N[al[0]],(long)N[al[0]]);
 vector<int>r(K);iota(r.begin(),r.end(),0);sort(r.begin(),r.end(),[&](int x,int y){return (double)W[x]/N[x]>(double)W[y]/N[y];}); for(int i=0;i<min(K,5);i++)printf("  %s %.1f%%\n",str(o[r[i]].c).c_str(),100.*W[r[i]]/N[r[i]]);
}
