/* Offline poster typesetting. Use preinstalled Playwright and Chromium, no remote pages. */
const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const local=f=>path.join(__dirname,f);
const target=f=>local('../'+f);
const read=f=>fs.readFileSync(local(f),'utf8');
const data=JSON.parse(read("benchmark.json"));
const art="data:image/png;base64,"+fs.readFileSync(local("iris-hero.png")).toString("base64");
const key='Starmine-X-Iris';
const width=1200, height=1780;
const num=x=>x.toLocaleString('en-US'), pct=x=>x.toFixed(2)+'%', sign=x=>(x<0?'−':'+')+pct(Math.abs(x));
const star=(color='currentColor',w=44)=>'<svg width="'+w+'" height="'+w+'" viewBox="0 0 48 48" aria-hidden="true"><path d="M24 0C26 18 30 22 48 24C30 26 26 30 24 48C22 30 18 26 0 24C18 22 22 18 24 0Z" fill="'+color+'"/></svg>';
const logo='<svg width="49" height="49" viewBox="0 0 50 50"><path d="M24 0C26 18 30 22 48 24C30 26 26 30 24 48C22 30 18 26 0 24C18 22 22 18 24 0Z" fill="#7bf9ea"/><path d="M6 34Q1 39 3 42C7 47 21 36 30 29C40 21 52 6 45 6Q42 5 35 10" fill="none" stroke="#fff" stroke-width="1.6"/><circle cx="10" cy="11" r="2" fill="#c9b6ff"/></svg>';
const icons=[
'<g transform="translate(1 4)"><rect width="30" height="42" rx="4" x="6" y="12" transform="rotate(-17 21 33)" stroke="#b8a6ff"/><rect width="32" height="44" rx="4" x="29" y="9" fill="#101022" transform="rotate(10 45 31)" stroke="#7bf9ea"/><path d="m45 19 2 9 9 3-9 2-3 10-2-10-8-3 9-2Z" fill="#7bf9ea" stroke="none"/></g>',
'<g stroke="#b8a6ff"><path d="M9 35H24C31 35 32 13 40 13H54M24 35H54M24 35C32 35 33 56 41 56H54"/><circle cx="10" cy="35" r="6" fill="#101022"/><circle cx="57" cy="13" r="5" fill="#101022"/><circle cx="57" cy="56" r="5" fill="#101022"/></g><g stroke="#7bf9ea"><path d="M17 35H48"/><path d="M49 35 56 28 63 35 56 42Z" fill="#7bf9ea"/></g>',
'<g stroke="#b8a6ff"><path d="M12 53V37H57V53M34 37V22"/><rect x="6" y="51" width="12" height="12" rx="3"/><rect x="51" y="51" width="12" height="12" rx="3"/></g><path stroke="#7bf9ea" d="M34 49V34"/><path d="M34 44 42 53 34 62 26 53Z" fill="#7bf9ea" stroke="none"/><path d="M34 3 37 12 47 15 37 18 34 28 31 18 21 15 31 12Z" fill="#7bf9ea" stroke="none"/>'
].map(s=>'<svg class="icon" width="68" height="68" viewBox="0 0 68 68" fill="none" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round">'+s+'</svg>');
const trophy='<svg width="29" height="29" viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"><path d="M8 4H24V10C24 17 20 21 16 21C12 21 8 17 8 10Z M8 7H3C3 14 5 16 10 16M24 7H29C29 14 27 16 22 16M16 21V27M10 28H22"/></svg>';
function layout(lang){
 const zh=lang==='zh',t=(cn,en)=>zh?cn:en, h=data.sets[0], names=[t('HIF 核心','HIF Core'),'N.I.A',t('初','Hajime'),t('偶像之路','Idol Road')];
 const stats=[[num(h.accepted),t("保密牌序局数","Hidden deals")],[num(data.hif_mean),t("平均终分","Mean score")],[data.hif_avg_seconds.toFixed(2)+'<small> s</small>',t("每局平均思考时间","Thinking time per game")],[data.hif_timeout_steps+'<em> / </em>'+data.hif_errors,t("超时步数 / 出错","Timeouts / errors")]];
 const how=[
 [t('剩余回合 ≥ 7','7+ TURNS LEFT'),t('专家网络提名','Expert picks'),t('按偶像类型选两个专家网络，等权混合后，由 Cross 比较候选动作。','Iris blends two networks equally for each idol type. Cross compares the proposed moves.')],
 [t('剩 4–6 回合','4–6 TURNS LEFT'),t('模拟后再决定','Test the switch'),t('Racing 先模拟 8 个牌序。只有当线性模型根据 47 项特征预测能增分时，Iris 才改选。','Racing starts with 8 simulated deals. A 47-feature linear model switches moves only if it predicts a gain.')],
 [t('最后 3 回合','FINAL 3 TURNS'),t('搜索终局','Endgame search'),t('wl2 比较不同出牌顺序的预期终分，选出下一步。','The wl2 search compares how different move sequences would score.')]];
 const table=data.sets.map((s,i)=>{
    const w=(65.5*Math.abs(s.change)).toFixed(3), b=s.change<0;
    return '<div class="line bodyrow'+(b?' minus':'')+'"><a href="'+s.iris_url+'" class="name">'+names[i]+'</a><div>'+s.positive+'</div><a class="prism" href="'+s.prism_url+'">'+pct(s.prism)+'</a><a class="current" href="'+s.iris_url+'">'+pct(s.iris)+'</a><div class="plot"><span style="width:'+w+'px;left:'+(b?91-w:91)+'px"></span></div><b class="delta">'+sign(s.change)+'</b></div>'
 }).join('');
 return `<!doctype html><html lang="${zh?'zh-Hans':'en'}"><head><meta charset="utf-8"><title>Starmine-X Iris · GKBench · ${data.as_of}</title><style>${read('poster.css')}</style></head>
 <body class="${lang}"><main>
   <section class="hero">
    <img class="illustration" alt="" src="${art}">
    <div class="mast"><a href="${data.leaderboard}">${logo}GKBench</a><span class="sepa"></span><span>${t('学园偶像大师','GAKUMAS')}</span><div class="hair"></div><span>v67</span><span class="dot"></span><span>${data.as_of.split('-').join('.')}</span></div>
    <h1><span>Starmine-X</span> <i>Iris</i></h1>
    <a class="hif" href="${data.leaderboard}">${trophy}${t("HIF 核心榜第 1 名","No. 1 on HIF Core")}</a>
    <a class="score" href="${h.iris_url}">${h.iris.toFixed(2)}<small>%</small></a>
    <div class="ratio">${t('相对上限','Score relative to the oracle')}<em></em>${t('标准误 '+data.hif_se.toFixed(2)+' 个百分点','SE '+data.hif_se.toFixed(2)+' pp')}</div>
    <div class="stats">${stats.map(([n,l])=>'<div><strong>'+n+'</strong><span>'+l+'</span></div>').join('')}</div>
   </section>
   <section class="comparison">
    <div class="kicker">${star('#6545dc',25)} <span>IRIS</span><i>vs.</i><span>PRISM</span></div>
    <h2>${t('四组评测中，Iris 有三组领先','Iris leads on three of four sets')}</h2>
    <div class="subtitle">${t('在 '+num(data.positive)+' 局同题同牌序的对比中，Iris 的几何平均分比 Prism 高','Across '+num(data.positive)+' matched deals, Iris beat Prism’s geometric mean score by')} <strong>${pct(data.pooled_change)}</strong>${t('。','.')}</div>
    <div class="line colhead"><span>${t('评测集合','Set')}</span><span>${t('配对局数','Pairs')}</span><span>Prism</span><span>Iris</span><span>${t('配对几何分变化','Paired score change')}</span></div>
    <div class="table">${table}</div>
    <div class="explain">${t('Prism 和 Iris 两列为官网相对上限。几何分变化只计双方终分均为正的配对，每局等权。','Prism and Iris show official scores relative to the oracle. Each positive-score pair counts equally.')}<br>${t('官网核收 1,372 / 1,373 局。偶像之路缺 1 局，初有 1 局 Prism 得 0 分，均未计入配对。','GKBench accepted 1,372 of 1,373 games. One Idol Road game was missing and one Hajime pair had a zero.')}</div>
   </section>
   <section class="method">
    <div class="heading"><h2>${t('Iris 怎么选牌','How Iris chooses a move')}</h2><div class="hair"></div><div class="only">${star('#78f6ed',22)} ${t('只用公开信息','Public information only')}</div></div>
    <div class="steps">${how.map(([when,what,why],idx)=>'<div class="step"><div class="symbol">'+icons[idx]+'<span>'+when+'</span></div><h3>'+what+'</h3><p>'+why+'</p></div>').join('')}</div>
    <footer><a href="${h.iris_url}">GKBench <em>/</em> yzhouwang</a><span>RTX 5090 <em>·</em> ${t('每步限时 10 秒','10 s per move')}</span></footer>
   </section>
 </main></body></html>`;
}
async function render(){
 const {chromium}=require(process.env.PW_PACKAGE||'playwright');
 const browser=await chromium.launch(process.env.PRINT_CHROME?{executablePath:process.env.PRINT_CHROME}:{});
 try{
 const ctx=await browser.newContext({viewport:{width,height},deviceScaleFactor:2,offline:true,javaScriptEnabled:false});
 const page=await ctx.newPage();
 for(const lang of ['zh','en']){
    const html=layout(lang);
    const file=key+'-'+lang.toUpperCase();
    await page.setContent(html,{waitUntil:'load'});
    await page.evaluate(async()=>{await document.fonts.ready;await Promise.all([...document.images].map(i=>i.decode()))});
    const box=await page.evaluate(()=>[...document.querySelectorAll('h1,h2,.stats,.stats span,.ratio,.score,.explain,.step p,footer')].map(e=>{let b=e.getBoundingClientRect();return [e.tagName+':'+e.textContent.slice(0,15),...[b.x,b.y,b.width,b.height,b.bottom,e.scrollWidth-e.clientWidth].map(Math.round)]}));
    console.log(lang,JSON.stringify(box));
    await page.screenshot({path:target(file+'.png')});
    await page.pdf({path:target(file+'.pdf'),width:width+'px',height:height+'px',preferCSSPageSize:true,printBackground:true,tagged:true,margin:{top:'0',right:'0',bottom:'0',left:'0'}});
 }
 }finally{await browser.close()}
}
render().catch(e=>{console.error(e);process.exitCode=1});
