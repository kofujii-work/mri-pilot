// 複数資産。税(平均取得単価・年内通算・3年繰越)、手数料、翌日約定。資産は最大4つ＋現金
#include <math.h>
#include <string.h>
typedef struct { double q[4],bas[4],cash,yg,wh,car[3],cost,cap,tax; int A; long tr; } S;
static double tot(S*s){double t=s->cash;for(int k=0;k<s->A;k++)t+=s->q[k];return t;}
static void yr_end(S*s){ if(s->yg<0){s->car[0]=s->car[1];s->car[1]=s->car[2];s->car[2]=-s->yg;} else {double u=s->yg;for(int j=0;j<3;j++){double z=fmin(s->car[j],u);s->car[j]-=z;u-=z;}s->car[0]=s->car[1];s->car[1]=s->car[2];s->car[2]=0;} s->yg=s->wh=0; }
static void trade(S*s,const double*w){ // 目標比率へ。売りが先
  double t=tot(s); for(int k=0;k<s->A;k++){double d=w[k]*t-s->q[k]; if(d<-1e-9*t&&s->q[k]>0){double f=fmin(1,-d/s->q[k]),v=f*s->q[k],c=fmin(v*s->cost,s->cap);s->yg+=v-c-s->bas[k]*f;s->bas[k]*=1-f;s->q[k]-=v;s->cash+=v-c;s->tr++;}}
  double b=s->yg-s->car[0]-s->car[1]-s->car[2],x=b>0?b*s->tax:0;s->cash-=x-s->wh;s->wh=x;
  double need=0; for(int k=0;k<s->A;k++){double d=w[k]*t-s->q[k];if(d>1e-9*t)need+=d+fmin(d*s->cost,s->cap);} double sc=need>s->cash?s->cash/need:1;
  for(int k=0;k<s->A;k++){double d=(w[k]*t-s->q[k])*sc;if(d>1e-9*t){double c=fmin(d*s->cost,s->cap);if(d+c>s->cash){d=s->cash/(1+s->cost);c=d*s->cost;} if(d<=0)continue; s->q[k]+=d;s->bas[k]+=d+c;s->cash-=d+c;s->tr++;}}
}
static double liq(S*s){double g=s->yg-s->car[0]-s->car[1]-s->car[2],v=s->cash;for(int k=0;k<s->A;k++){double x=s->q[k]*(1-s->cost);if(s->q[k]*s->cost>s->cap)x=s->q[k]-s->cap;v+=x;g+=x-s->bas[k];}return v-((g>0?g*s->tax:0)-s->wh);}
static void day(S*s,const double*r,double c,int ny){ for(int k=0;k<s->A;k++)s->q[k]*=1+r[k]; double in=s->cash*c; s->cash+=in>0?in*(1-s->tax):in; if(ny)yr_end(s); }
// r[n][A] T[n][A] trig: その日の判断で必ず合わせる band: ずれの許容
double simw(int n,int A,const double*r,const double*cash,const int*yr,const double*T,const signed char*trig,double band,double cost,double tax,double*curve,double*trades){
  S s;memset(&s,0,sizeof s);s.A=A;s.cash=10000;s.cost=cost;s.cap=cost>0?22:0;s.tax=tax;int pend=0;double w[4];trade(&s,T);
  for(int i=0;i<n;i++){ if(i){day(&s,r+i*A,cash[i],yr[i]!=yr[i-1]);if(pend){trade(&s,w);pend=0;}}
    double t=tot(&s),m=0;for(int k=0;k<A;k++)m=fmax(m,fabs(s.q[k]/t-T[i*A+k])); if((trig[i]&&m>.01)||m>band){memcpy(w,T+i*A,sizeof(double)*A);pend=1;} curve[i]=t; }
  *trades=s.tr;return liq(&s); }
// 待機金均衡法＋金。A=2 (ETF, 金)。g: 待機部分に占める金。contrib: 毎月入金
double kingold(int n,const double*r,const double*cash,const signed char*gate,const int*ev,const int*mon,const int*yr,double band,double g,double contrib,double cost,double tax,double*curve,double*trades,double*paid){
  S s;memset(&s,0,sizeof s);s.A=2;s.cash=contrib>0?contrib:10000;*paid=s.cash;s.cost=cost;s.cap=cost>0?22:0;s.tax=tax;double w[2]={.5,.5*g},px=1,avg=1.00495;int pend=0,rule=0,bought=-1,fired=0,pe=0;trade(&s,w);double units=s.q[0];avg=s.bas[0]/units;
  for(int i=0;i<n;i++){ int dep=0; if(i){px*=1+r[2*i];day(&s,r+2*i,cash[i],yr[i]!=yr[i-1]);
      if(pend){double t=tot(&s),e=rule==4?s.q[0]/t:.5;w[0]=e;w[1]=(1-e)*g;trade(&s,w);units=s.q[0]/px;avg=units>0?s.bas[0]/units:0;if(rule==1)bought=-1;if(rule==2)bought=mon[i];if(rule==3)fired=pe;pend=0;}
      if(contrib>0&&mon[i]!=mon[i-1]){s.cash+=contrib;*paid+=contrib;dep=1;} }
    double t=tot(&s),x=s.q[0]/t; rule=0;
    if(dep){ // 入金: 50%に届く分だけETF、残りは待機部分。待機部分の金が不足なら金も買う。売らない
      double e=gate[i]?0:fmin(fmax(.5*t-s.q[0],0),contrib),z=fmin(fmax(g*(t-s.q[0]-e)-s.q[1],0),contrib-e),tt=t; double ww[2]={(s.q[0]+e)/tt,(s.q[1]+z)/tt}; trade(&s,ww);units=s.q[0]/px;avg=units>0?s.bas[0]/units:0; t=tot(&s);x=s.q[0]/t; }
    if(ev[i]&&ev[i]!=fired&&x<.5){rule=3;pe=ev[i];} else if(x>.5+band&&px>avg)rule=1; else if(x<.5-band&&px<avg&&bought!=mon[i]&&!gate[i])rule=2; else if(g>0&&i&&i%252==0)rule=4;
    pend=rule>0; curve[i]=t; }
  *trades=s.tr;return liq(&s); }
