/* One source-driven plate. SVG charts and TeX outlines, rasterized locally for sharing. */
const fs=require('fs'),P=require('path');
process.chdir(__dirname);
const e=JSON.parse(fs.readFileSync('example.json','utf8'));
const W=3364,H=4756,left=74,right=W-left, ink='#16172e',muted='#535974',lav='#6342cb',pur='#5032b6',mint='#81f8df',teal='#02796b',orange='#bf4226',light='#e0e1ef',line='#cdd0df',navy='#10112a';
let s='',seq=0;
const add=v=>{s+=v};
function txt(x,y,str,sz,weight=400,c=ink,a='start',other=''){add(`<text x="${x}" y="${y}" text-anchor="${a}" font-size="${sz}" font-weight="${weight}" fill="${c}" ${other}>${str}</text>`)}
function meta(x,y,str,sz=20,c=muted,a='start',ls=1){txt(x,y,str,sz,600,c,a,'letter-spacing="'+ls+'" class="code"')}
function rect(x,y,w,h,fill,rx=0,stroke="none",sw=0){add(`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${rx}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}"/>`)}
function path(d,c,width=1.5,other=''){add(`<path d="${d}" fill="none" stroke="${c}" stroke-width="${width}" stroke-linejoin="round" stroke-linecap="round" ${other}/>`)}
function rule(x1,y1,x2,y2,c=line,sw=1.4,str=''){path('M'+x1+' '+y1+'L'+x2+' '+y2,c,sw,str)}
function dot(x,y,r,c){add(`<circle cx="${x}" cy="${y}" r="${r}" fill="${c}"/>`)}
function arr(x1,y,x2,c=lav,w=2){rule(x1,y,x2-3,y,c,w);path('M'+(x2-10)+' '+(y-6)+'l9 6-9 6',c,w)}
function star(x,y,r,c){add(`<path fill="${c}" transform="translate(${x} ${y}) scale(${r/24})" d="M0 -24 Q1 -1 24 0 Q1 1 0 24 Q-1 1 -24 0 Q-1 -1 0 -24Z"/>`)}
function formula(n,x,y,k=2.3,color=ink,anchor='start'){
 let svg=fs.readFileSync('math/line-'+('0'+n).slice(-2)+'.svg','utf8');
 const box=svg.match(/viewBox='([^']+)'/)[1].split(' ').map(Number);
 const [ox,oy,w,h]=box;
 let inner=svg.split(/<svg[^>]*>/)[1].split('</svg>')[0];
 const tag='T'+(++seq)+'_';
 inner=inner.replaceAll("id='","id='"+tag).replaceAll("href='#","href='#"+tag);
 const xx=x-(anchor==='end'?w*k:anchor==='middle'?w*k/2:0);
 add(`<g fill="${color}" transform="translate(${xx},${y-h*k/2}) scale(${k}) translate(${-ox},${-oy})">${inner}</g>`);
}
function heading(number,y,title,description,sz=39){
 meta(left,y-1,number,26,lav);
 rule(128,y-28,128,y,lav,3);
 txt(150,y,title,sz,650,ink);
 txt(right,y-2,description,23,500,muted,'end')
}
function series(a,b,n){return Array.from({length:n},(_,i)=>a+(b-a)*i/(n-1))}
const signed=(n,k=2)=>Math.abs(n)<.5*10**(-k)?(0).toFixed(k):(n<0?'−':'+')+Math.abs(n).toFixed(k);
function heat(v){
 if(Math.abs(v)<1e-8)return ['#efeff7','#72768e'];
 const a=[248,248,254],b=v>0?[85,54,191]:[191,65,36];
 const t=Math.min(1,.09+.91*Math.pow(Math.abs(v)/.36,.81));
 return ['rgb('+a.map((u,i)=>Math.round(u+(b[i]-u)*t)).join(',')+')',t>.635?'#fff':v>0?'#30147c':'#731f0b']
}
add(`<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">
<style>text{font-family:"Helvetica Neue","PingFang SC",Arial,sans-serif;font-variant-numeric:tabular-nums; text-rendering:geometricPrecision}.code{font-family:"Menlo","PingFang SC",monospace}.serif{font-family:"Baskerville",serif;font-style:italic}.math{font-family:"STIX Two Text",serif;font-style:italic}</style>
<defs><linearGradient id="top"><stop stop-color="#0c0d24"/><stop offset="1" stop-color="#211948"/></linearGradient>
<linearGradient id="score"><stop stop-color="#c4492a"/><stop offset=".5" stop-color="#efeff7"/><stop offset="1" stop-color="#5636bf"/></linearGradient></defs>`);
rect(0,0,W,H,'#fff');
const obs='#0e756e', sea='#0d776c', purple='#573ab6',rust='#ab3d21', ice='#f1f3fb',pn='#d4c9fa',mut='#50566e',grey='#6a7188',fiber='#a2a9bf';
const X=96, Y=1740, B=1528, split=1682;
function text(x,y,t,sz=28,c=ink,w=400,a='start'){txt(x,y,t,sz,w,c,a)}
function copy(x,y,ls,sz=27.5,g=42,c=mut,w=400){for(let i=0;i<ls.length;i++)text(x,y+i*g,ls[i],sz,c,w)}
function sub(x,y,d,cl=ink){text(x,y,d,32,cl,620)}
function key(x,y,t,c=purple,z=22){meta(x,y,t,z,c,'start',.45)}
function start(x,y,id,title,en,color=purple,lightmode=false){
 add('<g transform="translate('+x+' '+y+')" data-zone="'+id+'">');
 const fc=lightmode?'#fff':ink;
 key(0,70,id,color,30);rule(65,32,65,73,color,3);
 text(88,72,title,45,fc,650);
 meta(B,68,en,21,lightmode?'#c4beda':grey,'end',.8);
}
function end(){add('</g>')}
function layer(y,h,c,sep=true){rect(0,y,W,h,c);if(sep)rule(split,y+43,split,y+h-42,c===navy?'#494364':'#d7d9e7',2)}
function midText(x,y,cap,sz,c,w=500){text(x,y,cap,sz,c,w,'middle')}
function plate(x,y,w,h,cap,filled='#f3f3fc',c=ink,size=26,edge='none',rx=8){
 rect(x,y,w,h,filled,rx,edge,edge==='none'?0:2);midText(x+w/2,y+h/2+size*.336,cap,size,c,550)
}
function arrowV(x,y1,y2,c=purple){rule(x,y1,x,y2,c,2.5);path('M'+(x-7)+' '+(y2-10)+'l7 10 7 -10',c,2.5)}
function position(x,y,t,cap,c){dot(x+5,y-9,5,c);text(x+22,y,t,26,c,600);text(x+212,y,cap,26,mut)}
function band(x,y,width,c,txt1,txt2){rect(x,y,width,67,c,5);text(x+20,y+44,txt1,26,ink,600);text(x+width-20,y+44,txt2,25,mut,450,'end')}
const subnums='₀₁₂₃₄₅₆₇₈₉';
const ab=j=>'a'+subnums[j];
// One real episode across a single time axis. Color denotes the expected branch.
rect(0,0,W,484,'url(#top)');
star(118,56,25,mint);meta(163,65,'POLICY ARCHITECTURE    /    GKBench v67    /    lin_greedy',27,mint,'start',1.5)
txt(89,211,'Starmine-X',140,700,'#fff','start','letter-spacing="-5"');
txt(858,211,'Iris',156,400,'#d6c6ff','start','class="serif" letter-spacing="-6"');
function blossom(cx,cy){
 add('<g transform="translate('+cx+' '+cy+') rotate(-16)">');
 for(let p=0;p<6;p++){
 add('<g transform="rotate('+(p*60)+')">')
 let rr=p%2===0?161:129;
 for(let j=0;j<20;j++){
 const q=j/19,w=61-47*q,h=rr-56*q;
 path('M0 0 C '+(-w*1.05)+' '+(-h*.34)+' '+(-w*.8)+' '+(-h*.88)+' 0 '+(-h)+' C '+(w*1.15)+' '+(-h*.78)+' '+w+' '+(-h*.39)+' 0 0',p%2?'#82eef3':'#ae91ff',1.5,'opacity="'+(.65-.35*q)+'"')
 }
 end()
 }
 star(0,0,42,'#fff');end()
}
add('<g transform="translate(1370 151) scale(1.25 .80)">');blossom(0,0);end();
text(1712,110,'看不到下一张牌，何时该推翻网络首选？',63,'white',600);
copy(1714,178,['《学园偶像大师》的考试中，每步可出牌、喝饮料或结束回合。','Iris 按剩余回合数 t 选择搜索方法，目标是提高终分。下图是一局的 40 步决策。'],33,52,'#d4d5ee');
rule(96,270,3268,270,'#494566',2);
const ts=[{j:0,k:12,name:'Cross',cap:'t ≥ 7   /   有条件地比较前两名',c:'#9ae8ea'},{j:13,k:27,name:'GPU Racing',cap:'4 ≤ t ≤ 6   /   候选淘汰与改选门控',c:'#c3acff'},{j:28,k:39,name:'wl2',cap:'t ≤ 3   /   逐世界搜索与公共协调',c:'#ffc19d'}];
const pitch=3172/40;
for(const {j,k,name,cap,c} of ts){
 const x=96+j*pitch;
 text(x,326,name,38,c,650);
 text(x+({0:171,13:277,28:109})[j],325,cap,28,'#fafaff',500);
 for(let a=j;a<=k;a++){
  let xx=96+a*pitch;
  const action=e.actions[a],changed=e.picks.find(it=>it.i===a);
  rect(xx,352,pitch-8,41,changed?'#fff':c,3);
  midText(xx+(pitch-8)/2,382,(action[0]==='drink'?'D':'P')+action[1],24,ink,640);
  if(changed)dot(xx+pitch/2-4,343,5,changed.pick?mint:'#ffa782');
  if([0,9,12,13,17,18,22,23,27,28,39].includes(a))midText(xx+(pitch-8)/2,426,'i='+a,22,c,550);
 }
}
text(94,462,'实录   Sense  /  0002-gate     ·     i 为从 0 开始的决策步号，P 与 D 分别表示出牌和饮料，数字为当时的槽位。',24,'#c6cade');
dot(2143,453,7,'#ffa782');text(2163,462,'否决改选',24,'#fff');dot(2343,453,7,mint);text(2363,462,'接受改选',24,'#fff');
text(3264,462,'t 含当前回合，唯一合法动作直接执行。',24,'#e0def0',500,'end');
// row 1, 484–1260
layer(484,776,'#fff');
start(X,484,'01','公开局面怎样变成动作概率？','UIObs v2   /   UINet-S');
copy(0,130,['输入 o 只含公开局面。网络把它编成一串 token，将合法动作按概率从高到低排为 a₀、a₁…'],28);
const sequence=[['GLOBAL',180,'#dcd2ff'],['END',123,'#c9efe8'],['状态 × S',224,'#e0e6f9'],['手牌',116,'#f1edff'],['饮料',118,'#f1edff'],['牌堆',120,'#f1edff'],['持续效果',179,'#f1edff'],['计时器',142,'#f1edff']];
let xt=0;
for(const [label,n,cl] of sequence){plate(xt,161,n,58,label,cl,ink,24);xt+=n+9}
arr(xt+8,191,xt+71,purple,2.8);text(1528,200,'d = 256',27,purple,600,'end');
copy(0,262,['全局含 52 个数值和 5 个类别。每个状态含 ID 和 3 个数值。每个实体最多有 12 个效果槽。'],26.5);
sub(0,321,'实体编码');text(209,320,'每个效果槽映射为 128 维向量，空槽不参与池化。',26,mut);
const enc=[['对象字段',210],['槽向量求和',226],['逐维最大值',225]];
let u=0;
for(const [lab,w] of enc){plate(u,347,w,57,lab,'#f0edff',purple,25);u+=w+33}
for(const x of [227,486])midText(x,383,'∥',23,grey)
arr(740,375,803,purple,2.5);plate(822,347,231,57,'384 → 256','#e4defb',purple,26);
text(1080,384,'+  动态投影、种类与类型嵌入',26.5,ink,500);
text(0,451,'18 个动态字段包含手牌槽位。6 类有向关系描述打出、移动、作用目标、条件计数等联系。',26,mut);
rule(0,484,B,484);
sub(0,538,'6 层 Pre-LN Transformer');text(508,538,'8 头 × 32 维，前馈层 256 → 1,024 → 256，激活函数为 GELU。',26.2,mut);
formula(20,3,606,2.70,purple);formula(21,473,606,2.67,ink);rule(988,567,988,645,line,2);
copy(1025,590,['R 表示实体关系位。每头分别学习','正反向偏置，六层共享偏置表。'],25.5,41,mut);
formula(22,0,706,2.46,ink);copy(534,691,['合法动作对应的 token 经共享 MLP 读出。Racing 用策略头贪心续打，','终分由模拟器给出。优势头和分位价值头均不参与这一步的评分。'],25.5,39,mut);end();
start(Y,484,'02','专家网络怎样训练和组合？','PPO   /   EMA   /   MIX');
text(0,130,'非对称 PPO',30,ink,620);text(219,130,'策略只看公开局面。训练时，独立的价值网络额外看到真实抽牌位置。',27,mut);
plate(0,162,259,55,'公开观测 o','#e9e4fa',purple);arr(273,189,322);plate(338,162,265,55,'策略网络 π','#f1edff',purple);
arr(620,189,673);plate(689,162,260,55,'采样合法动作','#f1edff',purple);arr(968,189,1018);
plate(1034,162,494,55,'模拟器返回终局分（终点 T）','#e4f5f1',teal);
plate(0,242,259,55,'o + 真实牌序','#e5f4f2',teal);arr(273,269,322,teal);plate(338,242,265,55,'训练用 Critic','#e5f4f2',teal);arr(620,269,673,teal);
plate(689,242,260,55,'GAE 优势估计','#e5f4f2',teal);
formula(23,1059,269,2.97,teal);
path('M949 270 H985 V226 H600',teal,1.8,'stroke-dasharray="5 5"');
path('M611 220 l-11 6 11 6',teal,2);
formula(24,0,346,2.55,ink);
copy(805,339,['PPO 比率裁剪到 [0.8, 1.2]，GAE 取 γ = 1、λ = 0.95。','KL 约束逐渐减弱，另以分位损失训练价值头。'],25,37,mut);
rule(0,410,B,410);
sub(0,461,'按类型插值参数');formula(1,295,450,2.78,purple);text(B,459,'每个类型运行一个 5,348,071 参数的网络。',26,mut,500,'end');
const spec=[['Sense','aug   184.026 M','SSP   212.136 M','aug'],['Logic','aug   184.026 M','LSP   212.143 M','aug'],['Anomaly','ASP   212.141 M','ASP   222.040 M','ASP  212.141 M']];
for (const [j,v] of ['偶像类型 c','前中期权重 ①','前中期权重 ②','末三回合独立 ONNX'].entries())text([0,315,803,1203][j],518,v,23.5,mut,520);
for(let j=0;j<3;j++){
 let a=spec[j],y=566+j*45;
 rule(0,y-33,B,y-33,light);
 for(let b=0;b<4;b++)text([0,315,803,1203][b],y,a[b],26,b===3?teal:b===0?ink:purple,b===0?620:540);
 midText(695,y,'½  +  ½',22,mut);
}
copy(0,706,['M 表示百万次训练决策。三个专精模型从 aug 192.125 M 分叉，各续训约 20 M。','Anomaly 再从 ASP 续训约 9.9 M。权重取指数移动平均（EMA），半衰期为 2 M。'],25,37,mut);end();
// 03–04   early & middle
layer(1260,690,'#f2f3fb');
start(X,1260,'03','同一批牌序怎样比较两个动作？','CROSS    /    t ≥ 7');
copy(0,132,['将未知牌堆按卡号排序，再以公开局面和流标签生成随机数，重抽牌序与游戏随机状态。','每列复用同一起点，执行不同首步。此后只看各自公开画面，每次取网络首选直到终局。'],27.5,42,mut);
const boardX=337;
text(0,253,'首选 a₀',27,ink,600);text(0,315,'次选 a₁',27,ink,600);
for(let j=0;j<8;j++){
 const x=boardX+75*j;
 midText(x,214,'ω'+subnums[j+1],22,mut);
 rule(x,254,x,307,'#a18ddf',2,'stroke-dasharray="3 3"');
 for(let r=0;r<2;r++){
 rect(x-31,224+r*62,62,42,r===0?'#ddd8f6':'#cdece6',4);
 midText(x,253+r*62,'S'+subnums[r]+subnums[j+1],23,r===0?purple:teal);
 }
}
arr(136,243,285,lav);arr(136,305,285,teal);
formula(47,983,219,2.95,ink);formula(27,983,301,2.65,ink);
text(0,376,'ωᵢ 是模拟世界，Sⱼᵢ 为动作 j 在世界 i 的终分。采样器不保证精确还原置顶、插牌后的条件分布。',26,mut);
rule(0,405,B,405,'#c9cbe2');
text(0,455,'启动条件',29,purple,620);
text(173,455,'p₀ &lt; 0.90、p₁ ≥ 0.02 且本回合尚未改选。三项同时满足时，比较 2 × 8 条轨迹。',27,ink);
text(0,504,'执行规则',29,purple,620);
text(173,504,'配对均值为正才改用 a₁，并锁定本回合。未启动、轨迹无效或触发 8 秒软截止均用 a₀。',26.2,ink);
rect(0,536,B,118,'#e3e6f6',7);
text(27,582,'Logic 实录',26,ink,620);text(27,625,'0052 · t = 9',23,mut,500);
rule(238,557,238,633,'#bcc1db',2);
for(let j=0;j<2;j++){
 const [idx,i,t,p0,p1,n,action]=e.cross[j+2],x=275+j*647;
 text(x,582,'i = '+i+'     p₀ = '+p0.toFixed(4)+'     p₁ = '+p1.toFixed(4),26,ink,550);
 text(x,625,j?'回合锁生效，直接选饮料 0。':'从饮料 2 改为打出手牌 1。',25,mut);
}
arr(784,595,870,purple);end();
start(Y,1260,'04','更多候选如何竞争模拟预算？','GPU RACING    /    4 ≤ t ≤ 6');
text(0,132,'按先验取前 K 个合法动作。首批预算按 700 次请求估算，ρ 是每条轨迹每回合的预估请求数。',27,mut);
formula(9,0,209,2.8,purple);
copy(438,192,['ρ 依次取 Sense 3.4、Logic 3.0、Anomaly 4.0。','Sense 剩 5 回合且有 8 个合法动作，首批便取 5 个。'],26.5,43,ink);
rule(0,273,B,273,'#c9cbe2');
sub(0,320,'逐批淘汰');text(189,320,'每批 8 个共享牌序，累计 W ≤ 32。L 为平均对数终分最高的候选。',26,mut);
formula(29,0,378,2.85,ink);formula(28,376,375,2.59,purple);
copy(620,363,['若左式成立，候选 j 落后超过 1 个配对标准误，予以淘汰。','与 L 逐局同分就保留先验靠前者。1 SE 是筛选规则。'],26,39,ink);
text(0,449,'预算不足时保留先验最靠前的幸存者，其余按均值截取。只剩一个动作或不够再比两个动作就停。',25.5,mut);
text(0,491,'最终提名幸存者中先验最高的动作。只有提名偏离 a₀ 时才进入门控。',27.5,ink,620);
rect(0,520,B,144,'#e5e2f8',7);
text(22,557,'手算示例',24,purple,620);text(206,557,'设只剩一批预算，B 相对首选 A 的八个对数分差分为两组。两例 SE 均为 0.113。',24.5,ink);
for(let k=0;k<2;k++){
 let y=596+42*k;
 for(let i=0;i<8;i++){let v=i<4?(k?'+.5':'+.4'):(k?'−.1':'−.2');plate(23+i*65,y-24,59,32,v,i<4?'#c9bef9':'#f7cfc1',i<4?'#392480':'#8e321e',21,'none',4)}
 text(579,y,k?'均差 +0.20  ＞  1 SE':'均差 +0.10  ＜  1 SE',24,ink,520);arr(865,y-9,924,purple,2.2);
 text(950,y,k?'A 出局，B 获提名，仍需门控通过。':'A 仍在，直接执行 A，不调用门控。',24.5,purple,580)
}end();
// 05   Real decision matrix
layer(1950,798,'#ffffff');
start(X,1950,'05','把一次搜索逐格展开','实录   /   SENSE   /   i = 17');
text(0,132,'网络给饮料 a₀ 的概率为 0.9990。Racing 仍比较 5 个动作，8 列各自代表一个模拟牌序。',27.5,mut);
formula(30,0,191,2.75,purple);
text(343,199,'单元格与行均值均为 100 × 对数分差。',24.5,mut);
rect(1096,177,306,15,'url(#score)',2);text(1076,195,'−36',22,rust,500,'end');text(1421,195,'+36',22,purple,500);
const hx=360,cw=124,top=265,dh=54;
text(0,246,'候选动作',23,mut,530);text(313,246,'先验 pⱼ',23,mut,530,'end');
for(let i=0;i<8;i++)midText(hx+i*cw+cw/2,246,'ω'+subnums[i+1],24,mut);
text(1515,246,'行均值',23,mut,530,'end');
for(let j=0;j<5;j++){
 const y=top+dh*j,row=e.rows[j],co=j===3?purple:ink;
 if(j===3)rect(-10,y-2,1545,53,'#e8e4ff',5);
 text(0,y+33,ab(j),29,co,620);text(53,y+32,(row.move[0]==='drink'?'饮料 ':'出牌 ')+row.move[1],24,co,520);
 text(315,y+32,['0.9990','9.89 × 10⁻⁴','4.73 × 10⁻⁷','1.70 × 10⁻¹²','8.15 × 10⁻¹⁵'][j],24,co,500,'end');
 for(let i=0;i<8;i++){
 const d=row.delta[i],colors=heat(d);
 rect(hx+i*cw,y,cw-5,dh-5,colors[0],2);
 midText(hx+i*cw+(cw-5)/2,y+33,signed(d*100,1),25,colors[1],530)
 }
 text(1514,y+33,signed(row.mean*100,2),27,co,640,'end')
}
rect(-11,top+dh*3-3,1548,55,'none',5,lav,2.5);
formula(56,0,588,2.62,purple);
text(617,598,'a₃ 在 8 列中赢了 5 列，首批结束时只剩 a₃。',27,ink,600);
rule(0,637,B,637,line);
key(0,681,'GPU   /   每批至多 48 条',teal,22);
text(382,682,'本步 958 次续打请求中，196 次命中缓存，762 个画面需计算。根节点另计 1 次。',25.1,mut);
text(0,730,'首批可超出 875 次续打请求，后续批受此限。前两名 logit 差 ≤ 0.001 时 CPU 复算，本步复算 24 行。',25.4,mut);
end();
// 06   Learner
start(Y,1950,'06','如何从提案学到改选收益？','RIDGE    /    47 FEATURES');
text(0,132,'固定网络首选 a₀ 与提案 aⱼ。另用 16 个新牌序比较它们，两边都让同一网络贪心续打。',27.5,mut);
key(0,191,'提名流',purple,24);
for(let i=0;i<8;i++)rect(116+i*21,171,15,23,'#8668e5',2);
text(314,192,'首批 8 个配对差生成特征',25,ink,500);
key(784,191,'标签流',teal,24);
for(let i=0;i<16;i++)rect(900+i*16,171,11,23,'#168475',2);
text(1178,192,'16 个新配对差生成标签',25,ink,500);
formula(5,0,273,2.52,teal);formula(6,623,273,2.63,ink);
text(0,363,'从 960 局练习中去重得到 1,637 个提案。按 89 个题族做留一族交叉验证，再用全部提案拟合。',25.8,mut);
rule(0,396,B,396,line);
const groupsDesc=[
 ['09','配对差','均值、波动、极值、中位数、去最大值均值、胜平比例及稳定化 t 值。'],
 ['04','策略先验','先验对数比的变换、首选概率、分布熵与提案排名。'],
 ['04','搜索状态','余下回合、总牌序数的对数、首批宽度、首选的对数终分波动。'],
 ['06','动作类型与置信度','首选和提案是否喝饮料或结束回合、是否均出牌、首选概率是否超过 0.95。'],
 ['24','类型与交互','三类各含 1 个指示量，并与先验差、均差、胜率、波动等 7 项相乘。']
];
for(let j=0;j<5;j++){
 const y=440+43*j,[n,label,cap]=groupsDesc[j];
 key(0,y,n,j===4?teal:purple,24);
 text(86,y,label,24.6,ink,620);text(376,y,cap,24.5,mut);
}
formula(7,0,698,2.35,ink);formula(8,517,698,2.37,purple);
copy(1057,672,['仅在提案 j ≠ 0 时调用。','线上没有额外 16 局复核。','g 预测贪心续打的对数收益。'],23.9,37,mut);
end();
// Shared bridge between simulation and deployment.
layer(2748,478,navy);
start(X,2748,'07','哪几组特征改变了这次决策？','i = 17   /   各项 × 100',mint,true);
text(0,129,'五组特征的贡献加上截距，得到 g = −0.00511。先验与类型交互拉低了预测。',26.4,'#dcdaf2');
const vals=[...e.effects,e.g].map(x=>100*x);
const groups=['截距','配对差','策略先验','搜索状态','动作与置信度','类型与交互','预测值'];
const counts=['b','9 维','4 维','4 维','6 维','24 维','100 × g'];
const xs=series(86,1440,7),base=315,scale=107,bw=142;
rule(0,base,B,base,'#777993',1.4);
let f=0;
for(let i=0;i<7;i++){
 let v=vals[i],start=i===6?0:f,fin=start+v,xx=xs[i];
 const y1=base-start*scale,y2=base-fin*scale;
 const color=i===6?'#cab9ff':(v>0?mint:'#fe9b77');
 if(i<6)rule(xx+bw/2,y2,xs[i+1]-bw/2,y2,'#b4b1cb',1.9,'stroke-dasharray="6 5"');
 rect(xx-bw/2,Math.min(y1,y2),bw,Math.abs(y1-y2),color,1.2);
 midText(xx,Math.min(y1,y2)-11,signed(v,3),26.5,color,600);
 midText(xx,413,groups[i],26,'#fff',550);midText(xx,447,counts[i],21,'#bbbcd9',400);
 f=fin
}
end();
add('<g transform="translate(1740 2748)" data-zone="07b">');
text(0,72,'同一局的四次改选提案',40,'white',620);
text(B,69,'实录   /   0002-gate',23,'#c5bedb',500,'end');
const grid=[0,179,378,710,994,1219];
['步号 i','剩余回合','首批平均对数差','提名','门控 g','实际动作'].forEach((l,i)=>text(grid[i],143,l,24,'#c5c5dd',520));
for(let q=0;q<4;q++){
 const r=e.picks[q],y=200+54*q;
 rule(0,y-40,B,y-40,'#41415f',1.5);
 const t=[r.i,r.t,signed(r.d,5),ab(r.j),signed(r.gain,5),(!r.pick?'否决   ':'接受   ')+(r.action[0]==='drink'?'饮料 ':'出牌 ')+r.action[1]];
 t.forEach((l,i)=>text(grid[i],y,String(l),27.5,i<4?'#fff':r.pick?mint:'#ffa782',i===4?620:520));
}
text(0,425,'同一回合可以再次改选。g 估计的是新牌序上的贪心续打收益，不能证明这局改选一定得分更高。',25.7,'#dcdaf2');end();
// 08–09
layer(3226,726,'#fff');
start(X,3226,'08','末三回合怎样搜索完整路线？','wl2   /   t ≤ 3',teal);
text(0,129,'切换到独立 ONNX 先验。若没有可复用计划，先登记首选，再按有效动作数决定搜索宽度。',27,mut);
formula(31,0,206,2.30,teal);
copy(408,186,['低于 1.25 时只比前两名，按原始总分选优。首批 4 对分差达到 2 个标准误就停。','未达则再抽 8 个世界。若有效动作数 ≥ 1.25，至多 3 招、12 批，每批 8 个世界。'],25.5,43,ink);
rule(0,267,B,267,line);
sub(0,321,'每批配成 4 对');text(282,320,'随机排列后，每对共享至多前 4 张，余牌逆序，游戏随机数状态独立。',26,mut);
for(let j=0;j<2;j++){
 let y=348+j*57; text(0,y+33,'世界 '+(j+1),25,mut,550);
 Array.from(j===0?'ABCDEFGH':'ABCDHGFE').forEach((label,k)=>{
 const xx=151+65*k+(k>3?28:0);
 plate(xx,y,57,44,label,k>3?'#eee9fb':'#d2f1eb',k>3?purple:teal,25,'none',4)
 });
}
rule(419,348,419,449,'#8782a7',2,'stroke-dasharray="4 4"');
copy(758,382,['图示一对。所有候选都用同一批模拟世界。','先验网络负责提名，GNRPA 为每个世界搜索续行。'],26.2,49,ink);
rule(0,470,B,470,line);
sub(0,522,'嵌套滚动策略适配（GNRPA）');formula(32,553,510,2.53,teal);
text(0,570,'先用贪心路线保底。两层嵌套搜索各至多 8 次迭代，底层每组采样 3 次，选最高分轨迹 τ*。',26.5,mut);
formula(33,0,631,2.36,ink);
copy(699,618,['沿 τ* 提高所选动作的权重，减去策略原有概率。','k 是状态与动作的共享键，b 为静态先验偏置。'],25.2,40,mut);
text(0,704,'每次原生调用预算为 10,000 次状态转移。搜索只在采样世界中使用完整牌序。',25,teal,570);end();
start(Y,3226,'09','不同世界怎样共用一个动作？','PUBLIC HISTORY   /   批内协调',teal);
text(0,130,'将公开历史相同的世界按新观察分成组 G。若下一步有分歧，C(G) 只含票数最高的两招。',27,mut);
text(0,177,'强制同组采用同一动作，重搜不匹配的路线。比较原始分数总和后，只对胜者递归协调。',27,mut);
formula(34,0,240,2.63,teal);
text(445,246,'单世界组直接沿用原路线，后续未揭示的信息仍可能抬高估值。',25.7,mut);
rule(0,291,B,291,line);
text(0,344,'教学反例',30,teal,650);text(184,344,'两个等概率世界在 A 之后仍看见同一画面。假设世界内搜索能找到最优路线。',26,mut);
const cols=[0,287,501,720];
['候选路线','世界 1','世界 2','合计'].forEach((a,j)=>text(cols[j],399,a,24,mut,560));
[['A 后打 x',130,60,190],['A 后打 y',60,130,190],['B 直接终局',80,150,230]].forEach((row,i)=>{
 const y=448+i*49;
 rule(0,y-36,808,y-36,light);
 row.forEach((a,j)=>text(cols[j],y,String(a),26.4,i===2?teal:i===j-1?purple:ink,(j===3||j===i+1)?630:450))
});
rule(846,376,846,562,line,2);
copy(887,403,['世界 1 提名 A，世界 2 提名 B。','试 A 时各自选 x、y，合计 260。','260 ＞ 230，先选 A。统一后只得 190，','程序不会回头重选得 230 的 B。'],25.6,49,ink);
rect(0,588,B,116,'#e7f5f2',6);
text(21,634,'计划复用',26.4,teal,640);
copy(196,630,['跨批只合并一致的动作前缀。下一步须有至少 16 个世界支持、画面与牌堆张数匹配，','且计划动作仍合法，才能直接执行。否则从当前观察重新搜索。'],25.4,43,ink);
end();
// 10–11
layer(3952,692,'#f1f5f8');
start(X,3952,'10','怎样把搜索结果与先验结合？','wl2   /   多候选分支',teal);
copy(0,126,['取幸存动作中先验最高者 b 为零基准。Uᵣ 是一对世界的平均原始分，Ū 为所有在选动作的总均分。','对 n 对样本计算归一化分差，使用样本标准误的平方 s² 作为观测方差。'],26,41,mut);
formula(35,0,231,2.55,ink);formula(53,833,231,2.68,ink);
rule(0,285,B,285,line);
text(0,333,'双尺度正态先验',29,teal,620);formula(36,293,321,2.48,ink);formula(37,715,321,2.48,ink);
text(0,388,'从出牌换到饮料时 δ = −0.019，反向为 +0.019，其余为 0。窄分量偏向小改动，宽分量容许大收益差。',25,mut);
formula(38,0,461,2.55,ink);formula(39,846,461,2.56,teal);
formula(40,0,557,2.53,ink);copy(708,543,['把后验分量权重 α 归一化，合并均值与方差。','先验权重 w 为 0.79 和 0.21，τ 为相应的标准差。'],25.2,40,mut);
text(0,645,'取后验均值最大的动作 L 暂时领先。基准动作的均值与方差均设为 0，每批结束重新比较。',26.5,teal,550);end();
start(Y,3952,'11','再算一批，值得吗？','EXPECTED LOSS   /   教学算例',teal);
text(0,128,'把后验近似为相互独立的正态分布，估算选 L 时错过更高收益的代价。φ 和 Φ 为标准正态密度与分布函数。',25.1,mut);
formula(41,0,194,2.41,ink);formula(42,756,194,2.54,teal);
text(0,267,'仅保留 Δₐ ＜ 1.5 σₐ 的对手。若只剩一招，或淘汰前的总预期损失低于 0.002，则停止加样。',26,ink,520);
rule(0,303,B,303,line);
text(0,350,'手算一批',29,teal,650);text(185,350,'两种出牌的先验分别为 0.8 和 0.2。四对均分如下，总均分为 1,000。',25.8,mut);
let teach=e.teach;
const cases=[['世界对','1','2','3','4'],['基准 b',...teach.u],['候选 a',...teach.v],['相对差',...teach.d.map(v=>signed(v,2))]];
cases.forEach((row,j)=>{
 let y=400+44*j;
 if(j>0)rule(0,y-30,628,y-30,'#d2dce3');
 row.forEach((v,i)=>{if(i===0)text(0,y,v,24,j===0?mut:ink,530);else midText(88+120*i,y,String(v),24,j===3?(teach.d[i-1]>0?teal:rust):ink,j===3?640:480)})
});
const xt0=702;
text(xt0,401,'候选 a 相对 b 的归一化优势',24,ink,610);
const axis0=1220;
rule(axis0,415,axis0,550,'#8a96a2',2,'stroke-dasharray="4 4"');
for(const [i,v] of [teach.mu0,teach.avg,teach.m].entries()){
 const y=441+i*46,xx=axis0+v*5200,cl=[mut,purple,teal][i];
 text(xt0,y,['先验均值','样本均值','后验均值'][i],24,cl,570);
 rule(xx,y-8,axis0,y-8,cl,5.5);dot(xx,y-8,8,cl);
 text(B,y,signed(v,5),25,cl,620,'end')
}
text(0,595,'4 对样本给出 SE = 0.04320。更新后 a 的均值略低于 b，后验标准差为 0.03282，两者相差 0.12 个标准差。',25.2,mut);
text(0,647,'暂选 b 的预期损失约为 0.01122，高于 0.002。两招都保留，预算允许就继续抽样。',26.9,teal,620);
end();
rect(0,4644,W,112,navy);
text(97,4690,'时限与回退',26,mint,630);
text(299,4690,'每步限时 10 秒。前中期设 8 秒软截止，截断的模拟批不计入比较。wl2 预留 0.12 秒，并在预计累计原生调用超过 600 次或剩余时间不足下一批预计耗时的 1.5 倍时停算。',25,'#fff');
meta(97,4732,'STARMINE-X IRIS    /    v67    /    2026.12.16    /    GATE f228d995    /    ENGINE 18fdb5a9',21,'#baaee9','start',.55);
text(3264,4732,'实录取自练习轨迹，先验由同权重 FP32 复算。示例与反例为构造数据。',23,'#d6d7ed',450,'end');
add('</svg>');
async function print(){
const {chromium}=require(process.env.PW_PACKAGE),browser=await chromium.launch({executablePath:process.env.PRINT_CHROME});
try{
const ctx=await browser.newContext({viewport:{width:W,height:H},deviceScaleFactor:2,offline:true,javaScriptEnabled:false});
const page=await ctx.newPage();
const html='<!doctype html><html lang="zh-Hans"><meta charset="utf-8"><title>Starmine-X Iris · 公开信息下的动作决策与搜索</title><style>@page{size:841mm 1189mm;margin:0}body{margin:0;background:#10112a}svg{display:block}@media print{body{width:841mm;height:1189mm;overflow:hidden}svg{width:840.92mm;height:1188.87mm}}</style><body>'+s+'</body></html>';
await page.setContent(html);
const issues=await page.evaluate(async()=>{
 await document.fonts.ready;
 const info=[...document.querySelectorAll('svg>text,svg>g[data-zone]>text,svg>g[data-zone]>g[transform^="translate("]')].map(n=>{let b=n.getBoundingClientRect();return [n.closest('[data-zone]')?.dataset?.zone||'0',n.tagName==='text'?n.textContent.slice(0,14):'kmath',Math.round(b.x),Math.round(b.y),Math.round(b.right),Math.round(b.bottom)]});
 const problems=info.filter(x=>(x[4]>3286)||(x[2]<70)||(x[2]<1682&&x[4]>1640&&x[0]!=='0')||(x[0]!=='0'&&x[2]>=1682&&x[2]<1720));
 for(let i=0;i<info.length;i++)for(let j=i+1;j<info.length;j++){
 let a=info[i],b=info[j];if(Math.min(a[4],b[4])-Math.max(a[2],b[2])>1&&Math.min(a[5],b[5])-Math.max(a[3],b[3])>4)problems.push([a,b])}
 return problems
});
console.log('Review potential collisions',JSON.stringify(issues));
const file=P.resolve('../../Starmine-X-Iris-Atlas');
await page.screenshot({path:file+'.png',timeout:50000});
await page.pdf({path:file+'-A0.pdf',width:'841mm',height:'1189mm',preferCSSPageSize:true,printBackground:true,tagged:true,margin:{top:'0',right:'0',bottom:'0',left:'0'}});
} finally {await browser.close()}
}
print().catch(e=>{console.error(e);process.exitCode=1})
