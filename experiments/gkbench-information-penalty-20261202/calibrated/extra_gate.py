"""Additional same-route check that includes charged forced/reconciled prefixes."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import gate

HERE=Path(__file__).resolve().parent

def main():
    primary=(HERE/'gate.json').read_bytes(); scenarios=gate.scenarios(); records=[]
    for scenario in scenarios[1:]:
        with TemporaryDirectory() as tmp:
            gate.HERE=Path(tmp)
            gate.scenarios=lambda:[scenario]
            module=gate.module_at(gate.BETA);previous=module.PriceSearch._audit
            try: gate.main()
            finally: module.PriceSearch._audit=previous
            data=json.loads((Path(tmp)/'gate.json').read_bytes());records.append(data)
        if data['routes_with_priced_prefix']:break
    assert sum(r['routes_with_priced_prefix'] for r in records)>0
    assert (HERE/'gate.json').read_bytes()==primary
    (HERE/'extra-gate.json').write_text(json.dumps(records,indent=2)+'\n')
if __name__=='__main__':main()
