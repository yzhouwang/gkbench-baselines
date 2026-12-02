"""Additional independent seeds for a more precise public-policy drift check."""
from drift import HERE,ROOT,read,hd,safe_one
from concurrent.futures import ProcessPoolExecutor
import json

def main():
    existing=read(HERE/'drift-design.json')
    qby={q['family']:q for q in read(ROOT/existing['source'])['questions']}
    design={'base':'drift-design.json','seeds_per_family':96,'base_seed_indices':[0,11],'extension_seed_indices':[12,95],
            'change':'Higher precision on unchanged ten development families. Base and extension stored separately. No terminal scores enter model or online algorithm.'}
    dst=HERE/'drift-extension.json'
    if dst.exists():assert read(dst)==design
    else:dst.write_text(json.dumps(design,indent=2)+'\n')
    jobs=[(qby[f],m,int(hd('drift-practice-v1/'+qby[f]['id']+'/'+str(j))[:7],16))
          for f in existing['families'] for j in range(12,96) for m in existing['policies']]
    out=HERE/'drift-extra-games.jsonl'
    done=set()
    if out.exists():
        done={(x['id'],x['policy'],x['seed']) for line in out.open() if (x:=json.loads(line))}
    todo=[job for job in jobs if (job[0]['id'],job[1],job[2]) not in done]
    with ProcessPoolExecutor(2) as ex,out.open('a') as log:
        for row in ex.map(safe_one,todo):
            log.write(json.dumps(row,separators=(',',':'))+'\n');log.flush()
if __name__=='__main__':main()
