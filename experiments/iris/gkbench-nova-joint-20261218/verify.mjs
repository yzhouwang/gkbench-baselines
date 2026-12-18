// Exercise the report's local JavaScript without browser or network access.
// Independently recompute pairing and aggregates from the raw game files.
import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
process.chdir(fileURLToPath(new URL('.',import.meta.url)));
const read=p=>JSON.parse(fs.readFileSync(p,'utf8'));
const body=fs.readFileSync('Nova-Joint.html','utf8');
const script=body.slice(body.indexOf('<script>')+8,body.lastIndexOf('</script>'));
assert.ok(!body.includes('/*RESULTS*/'));
assert.ok(!/<(?:script|img|link)[^>]+(?:src|href)=/i.test(body));
const elements={};
for(const m of body.matchAll(/\bid="([^"]+)"/g)){
  elements[m[1]]={innerHTML:'',textContent:'',value:'',showModal(){this.open=true},close(){this.open=false},scrollIntoView(){}};
}
const $=id=>elements[id];
const ctx=vm.createContext({document:{getElementById:$}});
$('which').value='all';$('sort').value='asc';
vm.runInContext(script,ctx);
const full=vm.runInContext('D',ctx);
const nrows=()=>($('deals').innerHTML.match(/<tr /g)||[]).length;
assert.equal(nrows(),352);
assert.equal(($('questions').innerHTML.match(/<tr /g)||[]).length,11);
for(const q of Object.keys(full.q)){
  $('questions').onclick({target:{closest(){return {dataset:{q}}}}});
  assert.equal(nrows(),32);
}
$('clear').onclick();
for(const key of ['carry','post','search','same','other','soft','win','loss']){
  $('which').value=key;$('which').onchange();
  const n=key==='post'?full.t.post_games:key==='win'?full.t.wins:key==='loss'?full.t.losses:
    key==='soft'?full.rows.filter(r=>['iris_early_cut','joint_early_cut','iris_late_cut','joint_late_cut','deadline'].some(k=>+r[k])).length:
    full.rows.filter(r=>r.divergence===key).length;
  assert.equal(nrows(),n,key);
}
$('clear').onclick();
const panel=read('fresh.json');
const records=fs.readFileSync('games.jsonl','utf8').trim().split('\n').map(JSON.parse);
assert.equal(records.length,704);
const summary=read('results.json');
let dl=0,w=0,l=0;
const near=(x,y)=>assert.ok(Math.abs(x-y)<1e-7, x+' vs '+y);
for(const arm of ['iris','joint']){
  let sum=0,ls=0,cpu=0,wall=0,over=0;
  for(let i=0;i<352;i++){
    const x=records[2*i+Number(arm==='joint')],r=full.rows[i];
    assert.equal(x.mode,arm);assert.equal(x.index,i);assert.equal(x.score,+r[arm+'_score']);
    assert.equal(x.seed,panel[i].seed);assert.equal(x.question,panel[i].question);
    assert.ok(x.finished && x.replayed);
    sum+=x.score;ls+=Math.log(x.score);cpu+=x.cpu;wall+=x.wall;over+=x.step_ms.filter(x=>x>10000).length;
    if(arm==='joint'){
      const g=Math.log(x.score/Number(r.iris_score));dl+=g;w+=Number(g>0);l+=Number(g<0);
      $('deals').onclick({target:{closest(){return {dataset:{i}}}}});
      assert.equal($('pop').open,true);
      assert.ok($('focus').innerHTML.includes(r.seed));
      assert.equal(($('timeline').innerHTML.match(/class="turn /g)||[]).length,x.events.filter(e=>e.joint).length);
      assert.ok(!$('timeline').innerHTML.includes('undefined'));
      $('close').onclick();
    }
  }
  const a=summary.total[arm];
  near(sum/352,a.avg);near(Math.exp(ls/352),a.geo);near(cpu/352,a.cpu);near(wall/352,a.wall);assert.equal(over,a.over);
}
near(Math.expm1(dl/352)*100,summary.total.gain);
assert.equal(w,summary.total.wins);assert.equal(l,summary.total.losses);
console.log('OK: 704 game records, paired aggregates, 11 filters, all 352 timelines.');
