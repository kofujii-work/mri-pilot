// 候補(TQQQ 50・金25・トレンド25)の運用ルール比較。資産: 0 TQQQ 1 金 2 トレンド ＋現金。税・手数料・投信の受渡し待ちを含む
#include <math.h>
#include <string.h>
#define K 3
typedef struct { double q[K],bas[K],cash,yg,wh,car[3],tax; long tr; } S;
static double tot(S*s){double t=s->cash;for(int k=0;k<K;k++)t+=s->q[k];return t;}
static double fee(int k,double v){return k?0:fmin(v*.00495,22);}
static void yr_end(S*s){ if(s->yg<0){s->car[0]=s->car[1];s->car[1]=s->car[2];s->car[2]=-s->yg;} else {double u=s->yg;for(int j=0;j<3;j++){double z=fmin(s->car[j],u);s->car[j]-=z;u-=z;}s->car[0]=s->car[1];s->car[1]=s->car[2];s->car[2]=0;} s->yg=s->wh=0; }
static void buy(S*s,int k,double c){ if(c<=1e-9)return; if(c>s->cash)c=s->cash; double v=k?c:(c>4466?c-22:c/1.00495); s->q[k]+=v;s->bas[k]+=c;s->cash-=c;s->tr++; }
static void sell(S*s,int k,double v){ if(v<=1e-9||s->q[k]<=0)return; double f=fmin(1,v/s->q[k]);v=f*s->q[k];double c=fee(k,v);s->yg+=v-c-s->bas[k]*f;s->bas[k]*=1-f;s->q[k]-=v;s->cash+=v-c;s->tr++;
  double b=s->yg-s->car[0]-s->car[1]-s->car[2],x=b>0?b*s->tax:0;s->cash-=x-s->wh;s->wh=x; }
// 現金 amt を不足の大きい順ではなく不足額に比例して配る。mask: 買ってよい資産
static void fillup(S*s,const double*w,double amt,int mask,double keep){ double t=tot(s),d[K],sm=0; if(amt>s->cash)amt=s->cash; if(amt<=0)return; for(int k=0;k<K;k++){d[k]=(mask>>k&1)?fmax(0,w[k]*t-s->q[k]):0;sm+=d[k];} if(sm<=0)return; double f0=amt/sm,f=fmin(1,f0); if(keep==0&&f0<1.02&&f0>.98)f=f0; for(int k=0;k<K;k++)if(d[k]>0)buy(s,k,d[k]*f); }
static double liq(S*s){double g=s->yg-s->car[0]-s->car[1]-s->car[2],v=s->cash;for(int k=0;k<K;k++){double x=s->q[k]-fee(k,s->q[k]);v+=x;g+=x-s->bas[k];}return v-((g>0?g*s->tax:0)-s->wh);}
// rule 0:定期(every日,phase) 1:幅だけ 2:定期か幅 3:アプリのルール(TQQQ)＋reserveは定期。depmode 0:不足へ 1:固定比率 2:不足へ・MACD停止中はTQQQを買わない
// ramp: 0なら初日に全部。n>0なら n か月に等分。ramp0: 1ならTQQQは初日に半分(今の状態から)、0なら全部を分割
double run(int n,const double*r,const double*cash,const signed char*gate,const int*ev,const int*mon,const int*yr,const double*W,int rule,int every,int phase,double band,double contrib,int depmode,int ramp,int ramp0,int delay,double tax,double*curve,double*trades,double*paid,double*regs){
  S s;memset(&s,0,sizeof s);s.tax=tax;s.cash=contrib>0?contrib:10000;*paid=s.cash;double w[K],px=1;int rm=ramp,done=0,bought=-1,fired=0,pend=0,left=0,pe=0,kind=0;long rb=0;
  for(int k=0;k<K;k++)w[k]=W[k]; 
  double sc=ramp?1./ramp:1; {double z[K];for(int k=0;k<K;k++)z[k]=W[k]*((k==0&&ramp0)?1:sc);fillup(&s,z,s.cash,7,ramp);} done=1;
  for(int i=0;i<n;i++){ if(i){ if(yr[i]!=yr[i-1])yr_end(&s); px*=1+r[K*i];for(int k=0;k<K;k++)s.q[k]*=1+r[K*i+k]; double in=s.cash*cash[i]; s.cash+=in>0?in*(1-tax):in;
      int nm=mon[i]!=mon[i-1];
      if(pend){ // 1日目に売り、left日後に買い
        if(pend==1){double t=tot(&s);for(int k=0;k<K;k++)if(s.q[k]>w[k]*t)sell(&s,k,s.q[k]-w[k]*t);pend=2;}
        else if(--left<=0){ fillup(&s,w,s.cash,7,0); pend=0; if(kind==1)bought=-1;if(kind==2)bought=mon[i];if(kind==3)fired=pe; } }
      if(nm&&done<ramp){done++;double z[K],c=(double)done/ramp;for(int k=0;k<K;k++)z[k]=W[k]*((k==0&&ramp0)?1:c);fillup(&s,z,s.cash,7,1);}
      if(nm&&contrib>0&&!pend){ s.cash+=contrib;*paid+=contrib; if(depmode==1){for(int k=0;k<K;k++)buy(&s,k,contrib*W[k]);} else { int m=(depmode==2&&gate[i])?6:7; fillup(&s,w,contrib,m,0); if(W[1]+W[2]>0&&s.cash>contrib*.02&&done>=ramp){double c=s.cash;buy(&s,1,c/2);buy(&s,2,s.cash);} } }
      else if(nm&&contrib>0){s.cash+=contrib;*paid+=contrib;} }
    double t=tot(&s),x=s.q[0]/t,avg=s.q[0]>0?s.bas[0]/(s.q[0]/px):0; curve[i]=t;
    if(!pend&&done>=ramp&&i){ int go=0; double m=0;for(int k=0;k<K;k++)m=fmax(m,fabs(s.q[k]/t-W[k])); int per=every&&(i%every)==phase%every; for(int k=0;k<K;k++)w[k]=W[k];
      if(rule==0)go=per&&m>.01; else if(rule==1)go=fabs(x-W[0])>band; else if(rule==2)go=(per&&m>.01)||fabs(x-W[0])>band; else if(rule==4)go=per&&m>band;
      else { kind=0; if(ev[i]&&ev[i]!=fired&&x<W[0]){go=1;kind=3;pe=ev[i];} else if(x>W[0]+band&&px>avg){go=1;kind=1;} else if(x<W[0]-band&&px<avg&&bought!=mon[i]&&!gate[i]){go=1;kind=2;} else if(per&&W[1]*W[2]>0){double q=s.q[1]+s.q[2];if(fabs(s.q[1]/q-.5)>.05){go=1;w[0]=x;w[1]=w[2]=(1-x)/2;}} }
      if(go){pend=1;rb++; left=(w[0]*t>s.q[0]+1e-6)?delay:3; if(left<1)left=1;} }
  }
  *trades=s.tr;*regs=rb;return liq(&s); }
