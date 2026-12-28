// 1本の資産推移を日次でシミュレートする。gcc -O3 -march=native -shared -fPIC -lm
#include <math.h>
#include <string.h>
typedef struct {
  double w, band, frac, cost, cap, tax, cash0, contrib;
  int mode;      // 0=保有のみ 1=定期 2=幅 3=待機金均衡法
  int period, offset, lag, integer;
  int f_cost, f_macd, f_month, f_event;   // 待機金均衡法の条件
  int dir;       // 入金の配り方 0=wの割合 1=目標に届く分だけ 2=少ない側へ全額 3=1だがMACD停止中は待機金 4=1だがMACD停止中は半分まで
  int ramp;      // 始め方 0=すぐ全部 n=nか月に分割 -1=MACDの再開待ち(VIXイベントなら買う)
} P;
typedef struct { double final, net, maxdd, under, trades, taxpaid, paid; } R;
long CNT[40][3];   // 入金の行き先: 0=全額待機金 1=分ける 2=全額ETF
static double disp(double p){ while(p>120)p*=.5; while(p<30)p*=2; return p; }
// r: ETF日次収益 rf: 現金日次収益 gate: 買い停止 ev: イベント番号(0=なし) mon: 月番号 yr: 年
void sim(int n,const double*r,const double*rf,const signed char*gate,const int*ev,const int*mon,const int*yr,const P*p,R*o,double*curve){
  double px=50, q=0, avg=0, cash=p->cash0, paid=p->cash0, yg=0, wh=0, carry[3]={0,0,0}, pk=0, dd=0, tp=0; // yg: 年間損益 wh: 今年の源泉
  int ramping=p->ramp!=0; int bought=-1, fired=0, tr=0, pend=0, prule=0, pki=0, und=0, pev=0; double pamt=0, dep=0;
  for(int i=0;i<n;i++){
    if(i>0){ px*=1+r[i]; double in=cash*rf[i]; if(cash>0){double t=in>0?in*p->tax:0; cash+=in-t; tp+=t;} else cash+=in;
      if(yr[i]!=yr[i-1]){ double c=carry[0]+carry[1]+carry[2]; double net=yg;
        if(net<0){carry[0]=carry[1];carry[1]=carry[2];carry[2]=-net;}
        else {double u=net<c?net:c; for(int k=0;k<3&&u>0;k++){double z=carry[k]<u?carry[k]:u;carry[k]-=z;u-=z;} carry[0]=carry[1];carry[1]=carry[2];carry[2]=0;}
        yg=0;wh=0; }
      if(p->contrib>0&&mon[i]!=mon[i-1]){cash+=p->contrib;paid+=p->contrib;dep+=p->contrib;} }
    // 判断は lag 日前、約定は今日の終値
    double tot=q*px+cash, want=0; int rule=0;
    #define DECIDE do{ double pos=q*px, ww=tot>0?pos/tot:0, gap=p->w*tot-pos; want=0; rule=0; \
      if(ramping){ dep=0; if(p->ramp<0){ if(!gate[i]||ev[i]){want=gap>0?gap:0;rule=ev[i]?3:9;pev=ev[i];ramping=0;} } \
        else if(i%21==0){ int j=i/21+1; want=fmax(p->w*j/p->ramp*tot-pos,0);rule=9; if(j>=p->ramp)ramping=0; } } \
      else if(i==0||(q<=0&&p->mode!=0&&i<3)){want=p->w*tot-pos;rule=9;} \
      else if(dep>0&&p->mode==1&&i%p->period==p->offset%p->period){want=gap*p->frac;rule=1;} \
      else if(dep>0&&p->mode==0&&p->w>=1){want=cash;rule=8;} \
      else if(dep>0&&p->dir){ double e=fmin(fmax(gap,0),dep); \
        want=p->dir==2?(gap>0?dep:0):p->dir==3?(gate[i]?0:e):p->dir==4?(gate[i]?fmin(e,dep*.5):e):e; rule=8; \
        int y=i/252; if(y<40)CNT[y][want<=0?0:want>=dep-1e-9?2:1]++; } \
      else if(dep>0){want=p->mode==0?dep*p->w:(p->mode==3?dep*.5:dep*p->w);rule=8;} \
      else if(p->mode==1){ if(i%p->period==p->offset%p->period&&i>=(p->offset?p->offset:1)){want=gap*p->frac;rule=1;} } \
      else if(p->mode==2){ if(fabs(ww-p->w)>p->band){want=gap*p->frac;rule=1;} } \
      else if(p->mode==3){ if(p->f_event&&ev[i]&&ev[i]!=fired&&gap>0){want=gap;rule=3;pev=ev[i];} \
        else if(ww>p->w+p->band){ if(!p->f_cost||px>avg){want=gap;rule=1;} } \
        else if(ww<p->w-p->band){ if((!p->f_cost||px<avg)&&(!p->f_month||bought!=mon[i])&&(!p->f_macd||!gate[i])){want=gap;rule=2;} } } }while(0)
    if(p->lag&&i>0){ if(pend){want=pamt;rule=prule;} pend=0; } else if(!p->lag){ DECIDE; }
    if(rule){
      double u=p->integer?disp(px):0; if(u>0) want=(want>0?1:-1)*floor(fabs(want)/u+1e-9)*u;
      if(want>0){ double c=fmin(want*p->cost,p->cap); if(want+c>cash){want=cash/(1+p->cost); if(u>0)want=floor(want/u)*u; c=fmin(want*p->cost,p->cap);}
        if(want>1e-12){ double dq=want/px; avg=(avg*q+want+c)/(q+dq); q+=dq; cash-=want+c; tr++; if(rule==3)fired=pev; if(rule==2)bought=mon[i]; } }
      else if(want<0){ double dq=-want/px; if(dq>q)dq=q; double v=dq*px,c=fmin(v*p->cost,p->cap); yg+=v-c-dq*avg; q-=dq; cash+=v-c; tr++; if(rule==1)bought=-1;
        double base=yg-(carry[0]+carry[1]+carry[2]); double t=base>0?base*p->tax:0; cash-=t-wh; tp+=t-wh; wh=t; }
      if(rule==8||(rule==1&&p->mode==1))dep=0; }
    if(p->lag){ tot=q*px+cash; DECIDE; if(rule){pend=1;pamt=want;prule=rule;} if(i==0){ // 初日は当日に買う
        double v=p->w*tot, u=p->integer?disp(px):0; if(p->ramp>0)v/=p->ramp; if(p->ramp<0){if(gate[0]&&!ev[0])v=0;else ramping=0;} if(u>0)v=floor(v/u+1e-9)*u; double c=fmin(v*p->cost,p->cap); if(v+c>cash){v=cash/(1+p->cost);if(u>0)v=floor(v/u)*u;c=fmin(v*p->cost,p->cap);} if(v>0){q=v/px;avg=(v+c)/q;cash-=v+c;tr++;} pend=0; } }
    double val=q*px+cash, x=p->contrib>0?val/paid:val; if(curve)curve[i]=val;
    if(x>=pk){pk=x;pki=i;} if(i-pki>und)und=i-pki; if(pk>0&&x/pk-1<dd)dd=x/pk-1;
  }
  double v=q*px, g=yg+v-q*avg-(carry[0]+carry[1]+carry[2]), t=g>0?g*p->tax:0;
  o->final=v+cash;o->net=v+cash-(t-wh);o->maxdd=dd;o->under=und;o->trades=tr;o->taxpaid=tp;o->paid=paid;
}
// 月足MACDの停止。各日には前月までの確定値で決めた判定を入れる
void gates(int n,const double*px,const int*mon,signed char*g){
  double a=0,b=0,s=0,pl=0,ph=0; int k=0; signed char cur=1;
  for(int i=0;i<n;i++){ if(i>0&&mon[i]!=mon[i-1]){ double c=px[i-1]; if(k==0){a=b=c;} else {a+=2./13*(c-a);b+=2./27*(c-b);} double l=a-b; if(k==0)s=l; else s+=.2*(l-s); double h=l-s; k++;
      cur=k<35?1:(h<0?h<=ph:l<pl); pl=l;ph=h; } g[i]=cur; }
}
// 2=+2σ超え 1=+1σ以上 0=+1σ未満
void events(int n,const signed char*f,int*ev){ int id=0,on=0,run=0; for(int i=0;i<n;i++){ if(!on){ if(f[i]==2){on=1;id++;run=0;} } else { run=f[i]==0?run+1:0; if(run==10){ev[i]=id;on=0;continue;} } ev[i]=on?id:0; } }
void batch(int m,const int*st,const int*len,const double*r,const double*rf,const signed char*gate,const int*ev,const int*mon,const int*yr,const P*p,R*o){
  for(int k=0;k<m;k++)sim(len[k],r+st[k],rf+st[k],gate+st[k],ev+st[k],mon+st[k],yr+st[k],p,o+k,0); }
