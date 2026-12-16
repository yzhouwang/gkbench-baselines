"""Resume only cells interrupted by the gate assertion. No allocation or score replacement."""
import fcntl, os, json, sys, traceback
from hosted import OUT, HERE, sdk, check, SITE, _client, read, audit
def main():
    os.umask(0o077)
    os.sched_setaffinity(0,{0})
    token=sys.stdin.read().strip()
    assert token
    os.environ['GKBENCH_TOKEN']=token
    spec=str(HERE/'iris_checked.py')+':Iris'
    check()
    assert len(read(HERE/'regression2.json'))==len(read(OUT/'practice.json')['results'])
    guards=[read(f) for f in HERE.glob('checked2-*.json')]
    assert any(r['incumbents'] and r['finished'] and not r['err'] for r in guards)
    with (OUT/'run.lock').open('a') as lock, _client(SITE) as c:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        r=read(OUT/'idolroad.json')
        assert sdk.assert_user(c)==r['engine'] and sdk.identity(spec)==r['policy']
        done=sdk.progress(c,r)
        todo=sdk.slot_keys(r)-done.keys()
        log=[json.loads(s) for s in (OUT/'unaccepted.jsonl').read_text().splitlines()]
        tasks=[(q,i) for q,i in sorted(todo) if any(z['set']==r['set'] and z['id']==q and z['slot']==i and z['error'].startswith('AssertionError') for z in log)]
        print('eligible missing assertion failures',tasks)
        if tasks:
            sdk.init_worker(spec,SITE)
            sdk.POLICY.prepare()
        for q,i in tasks:
            assert (q,i) not in sdk.progress(c,r)
            try:
                row=sdk.submit_episode((r['eval'],q,i,10))
                assert (row['id'],row['slot'],row['finished'])==(q,i,True)
                with (OUT/'accepted.jsonl').open('a') as f:
                    f.write(json.dumps(dict(set=r['set'],**row))+'\n')
                print('accepted',q,i,row['finished'])
            except Exception as exc:
                traceback.print_exc()
                with (OUT/'unaccepted.jsonl').open('a') as f:
                    f.write(json.dumps(dict(set=r['set'],id=q,slot=i,attempt='incumbent',error=f'{type(exc).__name__}: {str(exc)[:350]}'))+'\n')
            finally:
                ev=sdk.POLICY.actor.phase.early.events
                info=dict(question=q,slot=i,incumbents=sdk.POLICY.wl2_recoveries,partial_vetoes=sum(bool(e.get('incomplete_veto')) for e in ev),races=sum(bool(e.get('race')) for e in ev))
                print('verified policy behavior',info)
                sdk.save_json(OUT/'incumbent-check.json',info)
        after=sdk.progress(c,r)
        assert all(v==after[k] for k,v in done.items())
        audit(c,[r])
if __name__=='__main__':main()
