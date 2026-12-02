"""Count the menu actually searched during the measured complete games."""
from collections import Counter
from pathlib import Path
import json
HERE=Path(__file__).resolve().parent

def read(path):return json.loads(path.read_bytes())
def main():
    result={}
    for arm in ('fan','draw','context'):
        checked=read(HERE/f'verified-{arm}.json')
        counts=Counter()
        for game in checked['verified']:
            p=HERE/'receipts/wall'/arm/game['id']/f"{game['slot']}.json"
            for move in read(p)['moves']:
                m=move['metrics'];legal=m.get('legal_count')
                if legal==1:
                    counts['forced']+=1;continue
                if not isinstance(legal,int):
                    counts['missing_legal_count']+=1;continue
                counts['nonforced']+=1
                width=m.get('selected_roots',0)
                counts[f'width_{width}']+=1
                counts['has_excluded_legal']+=legal>width
                counts['excluded_legal_actions']+=max(0,legal-width)
                counts['legal_action_instances']+=legal
                counts['complete_shortlist']+=m.get('completed_roots')==width
                counts['over_two_legal_moves']+=legal>2
        result[arm]=counts
    (HERE/'menu-exposure.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)
if __name__=='__main__':main()
