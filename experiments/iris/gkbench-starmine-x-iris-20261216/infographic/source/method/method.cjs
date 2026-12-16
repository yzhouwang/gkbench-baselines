/* One source-driven plate. SVG charts and TeX outlines, rasterized locally for sharing. */
const fs=require('fs'),P=require('path');
process.chdir(__dirname);
const e=JSON.parse(fs.readFileSync('example.json','utf8'));
const W=1500,H=2400,left=74,right=W-left, ink='#16172e',muted='#535974',lav='#6342cb',pur='#5032b6',mint='#81f8df',teal='#02796b',orange='#bf4226',light='#e0e1ef',line='#cdd0df',navy='#10112a';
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
rect(0,0,W,238,'url(#top)');
star(90,40,18,mint);meta(125,47,'SEQUENTIAL DECISION MAKING    /    lin_greedy',21,mint,'start',1.4);
txt(69,145,'Starmine-X',91,700,'white','start','letter-spacing="-3.8"');
txt(565,145,'Iris',104,400,'#c8baff','start','class="serif" letter-spacing="-3"');
txt(74,203,'如何判断模拟中领先的动作，在新牌序上能否保持优势？',33,500,'#f2f0ff');
// Right of title: an 8-world fan feeding the 47 features of the linear veto.
const cx=1200;
for(let i=0;i<8;i++){
 const x=942,y=43+i*21;
 const v=e.rows[3].delta[i],clr=v>0?'#baa1ff':'#ffab83';
 rect(x,y-6,13,12,clr,2);
 for(let j=0;j<3;j++){let ey=55+(i*3+j)%8*18;path('M963 '+y+'C1041 '+y+' 1043 '+ey+' 1120 '+ey,clr,1.45,'opacity=".48"')}
}
for(let j=0;j<8;j++){
 let y=55+18*j;
 for(let i=0;i<6;i++){
 if(i===5&&j===7)continue;
 const t=(13*i+j*7)%15;
 rect(1127+i*17,y-5,11.5,11.5,t<3?'#87eddc':t<7?'#d7c9ff':t<12?'#8a77e1':'#554894',2)
 }
 path('M1234 '+y+'C1281 '+y+' 1280 119 1320 119','#a795ff',1.6,'opacity=".7"')
}
path('M1350 119 H1370 Q1380 119 1380 109 V79 Q1380 69 1390 69H1422',mint,3);
path('M1350 119 H1370 Q1380 119 1380 129 V162 Q1380 172 1390 172H1422','#9b87de',2.2);
dot(1334,119,18,'#2b215e');star(1334,119,20,mint);dot(1422,69,6,mint);dot(1422,172,5,'#b5a5ff');
meta(950,215,'8',16,'#cbccff','middle');meta(1175,215,'47',16,'#cbccff','middle');meta(1334,215,'g(x)',16,'#cbccff','middle');
// 01
heading('01',306,'公开信息与阶段路由','t 为含当前回合的剩余回合数。只有一个合法动作时直接执行。');
txt(left,363,'前中期策略网络',28,600);
formula(1,598,353,2.35,pur,'end');
txt(left,407,'按类型 c 选择两个检查点，等权插值后计算动作先验。',23.5,400,muted);
const routes=[['Sense','aug','SSP'],['Logic','aug','LSP'],['Anomaly','ASP₁','ASP₂']];
for(let i=0;i<3;i++){
 let y=451+48*i;
 txt(left,y+8,routes[i][0],26,600);
 txt(298,y+8,routes[i][1],25,500,pur,'middle');txt(358,y+8,'+',23,500,'#82799c','middle');txt(418,y+8,routes[i][2],25,500,pur,'middle');
 path('M457 '+y+' H478 Q490 '+y+' 490 '+(y+(1-i)*12)+' V'+(499-(1-i)*10)+' Q490 499 502 499 H507',i===1?'#967bea':'#b4abd6',1.8);
}
arr(501,499,527,lav,2);
formula(10,591,499,2.54,pur,'middle');
rule(686,340,686,570,light,2);
const phases=[
 ['t ≥ 7','Cross','p₀ &lt; 0.90 且 p₁ ≥ 0.02 时比较前两名，每回合最多改选一次。'],
 ['4 ≤ t ≤ 6','GPU Racing  →  线性门控','逐步重新评估。只有 Racing 提议替换首选时，门控才介入。'],
 ['t ≤ 3','wl2 终局搜索','切换到独立的 GNRPA 搜索，协调同一公开历史下的续行。']
];
rule(732,356,732,525,'#b4acd4',2);
for(let i=0;i<3;i++){
 const y=355+i*84,cl=i===1?lav:ink;
 dot(732,y,10,'white');dot(732,y,i===1?9:6.5,i===1?lav:'#8479ae');
 txt(760,y+9,phases[i][0],25,500,cl);txt(918,y+9,phases[i][1],27,650,cl);
 txt(760,y+43,phases[i][2],22.3,400,muted);
}
// 02
rect(0,610,W,731,'#f5f5fc');
heading('02',677,'共享牌序上的候选淘汰','每批共享 8 个牌序，按预算追加，累计最多 32 个。');
txt(left,730,'网络按先验选至多 6 个动作，a₀ 为首选。未知牌堆先排序再重抽，每个候选在同一组 W 个模拟牌序上试打。',25);
txt(left,771,'在牌序 i 强制执行动作 j，随后网络只看公开信息，贪心续打到终局，得到分数 Rⱼᵢ。L 为平均对数终分最高的动作。',24,400,muted);
formula(2,74,830,2.15);rule(324,808,324,851,line);
formula(3,352,830,2.15);
rule(603,808,603,851,line); txt(642,838,'淘汰条件',23,600,ink);formula(4,794,830,2.40,ink);
rule(left,874,right,874,line);
txt(left,919,'配对差矩阵',26,650);txt(267,919,'Sense  ·  剩 5 回合  ·  5 个动作 × 8 个牌序',23,500,muted);
txt(967,917,'100 × dⱼᵢ',23,600,ink);
rect(1127,901,212,13,'url(#score)',2);
txt(1114,916,'−36',19,500,muted,'end');txt(1350,916,'+36',19,500,muted);
const y0=969,heatX=374,cw=110,rh=47;
txt(76,956,'动作',21,500,muted);txt(335,956,'网络先验',21,500,muted,'end');
for(let j=0;j<8;j++)txt(heatX+j*cw+cw/2,956,'ω'+('₁₂₃₄₅₆₇₈'[j]),23,500,muted,'middle');
txt(1405,956,'行均值',21,500,muted,'end');
for(let j=0;j<5;j++){
 let y=y0+rh*j, row=e.rows[j], c=j===3?pur:ink;
 if(j===3)rect(left-9,y-1,right-left+18,46,'#e6e0fe',3);
 txt(78,y+30,'a'+('₀₁₂₃₄'[j]),27,600,c,'start','class="math"');
 txt(128,y+29,row.move[0]==='drink'?'饮料':'出牌',23,j===3?600:400,c);
 txt(336,y+29,['0.9990','9.89 × 10⁻⁴','4.73 × 10⁻⁷','1.70 × 10⁻¹²','8.15 × 10⁻¹⁵'][j],22,500,c,'end');
 for(let i=0;i<8;i++){
  const d=row.delta[i], [bg,fg]=heat(d);
  rect(heatX+i*cw,y,cw-4,43,bg,2);
  txt(heatX+i*cw+(cw-4)/2,y+29,signed(100*d,1),22.5,500,fg,'middle');
 }
 txt(1405,y+30,signed(100*row.mean),25,650,c,'end');
}
rect(64,1108,1372,47,'none',4,lav,2.2);
formula(14,76,1244,2.30,pur);
txt(534,1252,'a₃ 在 8 个牌序中有 5 次胜过 a₀，首批结束后成为唯一候选。',24.5,550,ink);
txt(74,1301,'配对差超过 1 个标准误即淘汰落后者，这是一条启发式规则。Racing 最终提名剩余动作中先验最高的一个。',23.5,400,muted);
// 03
heading('03',1411,'用独立牌序学习何时改选','提案与标签使用不同的采样流，减少选择偏差。');
rule(750,1451,750,1856,light,2);
function dots(x,y,n,c){for(let i=0;i<n;i++)rect(x+i*13,y-9,8.5,12,c,1.4)}
dots(74,1467,16,teal);meta(302,1474,'OFFLINE',21,teal);
txt(74,1520,'监督标签来自 16 个新牌序',30,650,ink);
txt(74,1563,'固定首选 a₀ 和提案 aⱼ，在新牌序上重新计算配对',24,400,muted);
txt(74,1598,'对数分差 d′。两个动作都由同一网络贪心续打。',24,400,muted);
formula(5,74,1663,2.27,ink);
txt(74,1744,'按题族留一交叉验证，再用全部提案拟合岭回归。',24,500,ink);
formula(6,74,1810,2.27,ink);
dots(798,1467,8,lav);meta(920,1474,'ONLINE',21,lav);
txt(798,1520,'47 维特征决定是否接受提案',30,650);
txt(798,1563,'从首批配对差、先验、搜索状态和动作提取 23 项。',23.5,400,muted);
txt(798,1598,'3 类偶像各加 1 个指示量和 7 个交互项，共 24 项。',23.5,400,muted);
formula(7,798,1663,2.27,ink);
txt(798,1744,'仅当 j ≠ 0 时调用门控，在线无需再抽 16 个牌序。',23.7,500,ink);
formula(8,798,1810,2.27,pur);
rule(74,1875,1426,1875,light);
txt(74,1915,'从 89 个题族的 960 局练习中提取 1,637 个去重提案。模型估计贪心续打下的改选收益，标签截断到 ±0.25。',23.5,500,muted);
// 04
rect(0,1951,W,H-1951,navy);
txt(left,2018,'04',26,600,'#b5a0ff','start','class="code"');
rule(128,1990,128,2018,'#baa4ff',3);
txt(150,2018,'为什么这次保留网络首选？',38,650,'white');
txt(right,2015,'同一局面  /  各组特征对预测值的贡献 × 100',23,500,'#c3c4dd','end');
const vals=[...e.effects,e.g].map(x=>100*x);
const groups=['截距','配对差统计','策略先验','搜索状态','动作与置信度','类型与交互','预测值'];
const counts=['b','9 维','4 维','4 维','6 维','24 维','100 × g'];
const xs=series(155,1342,7),base=2199,scale=103,bw=129;
rule(74,base,1426,base,'#737391',1.2);
let f=0;
for(let i=0;i<7;i++){
 let v=vals[i],start=i===6?0:f,end=start+v,xx=xs[i];
 const y1=base-start*scale,y2=base-end*scale;
 const color=i===6?'#cab9ff':(v>0?mint:'#fe9b77');
 if(i<6)rule(xx+bw/2,y2,xs[i+1]-bw/2,y2,'#9e9bb7',1.7,'stroke-dasharray="5 5"');
 rect(xx-bw/2,Math.min(y1,y2),bw,Math.abs(y1-y2),color,1.2);
 txt(xx,Math.min(y1,y2)-10,signed(v,3),24,600,color,'middle');
 txt(xx,2294,groups[i],23,550,'#fff','middle');txt(xx,2322,counts[i],19,400,'#bbbcd9','middle');
 f=end
}
rule(left,2346,right,2346,'#40415d',1.4);
txt(left,2382,'g = −0.00511，否决 a₃，执行 a₀。各项为模型贡献，不能作因果解释。',22.7,500,'#eef0ff');
meta(right,2381,'0002-gate  /  i=17    ·    MODEL f228d995',18,'#b9b3d8','end',.2);
add('</svg>');
async function print(){
 const {chromium}=require(process.env.PW_PACKAGE);
 const browser=await chromium.launch({executablePath:process.env.PRINT_CHROME});
 try{
 const ctx=await browser.newContext({viewport:{width:W,height:H},deviceScaleFactor:2,offline:true,javaScriptEnabled:false});
 const page=await ctx.newPage();
 await page.setContent('<!doctype html><html lang="zh-Hans"><meta charset="utf-8"><style>body{margin:0}svg{display:block}</style><body>'+s+'</body></html>');
 const issues=await page.evaluate(async()=>{
 await document.fonts.ready;
 const names=[...document.querySelectorAll("text")].map(n=>{let b=n.getBoundingClientRect();return [n.textContent.slice(0,16),Math.round(b.x),Math.round(b.y),Math.round(b.right),Math.round(b.bottom)]});
 const problems=names.filter(x=>x[3]>1440||x[1]<45||x[4]>2400||(x[1]<600&&x[3]>688&&x[2]>=326&&x[2]<590)||(x[2]>1440&&x[2]<1850&&x[1]<500&&x[3]>730));
 for(let i=0;i<names.length;i++)for(let j=i+1;j<names.length;j++){
 const a=names[i],b=names[j];if(Math.min(a[3],b[3])-Math.max(a[1],b[1])>1&&Math.min(a[4],b[4])-Math.max(a[2],b[2])>4)problems.push([a,b])}
 return problems
 });
 console.log('Check bounds',JSON.stringify(issues));
 await page.screenshot({path:P.resolve('../../Starmine-X-Iris-Method.png')});
 }finally{await browser.close()}
}
print().catch(e=>{console.error(e);process.exitCode=1})
