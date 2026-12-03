"""Contrôle structurel du référentiel ; ne certifie pas les règles."""
import json
from pathlib import Path
root=Path(__file__).parent
d=json.loads((root/'rules_coverage.json').read_text(encoding='utf-8'))
ids=set()
for r in d['rules']:
    assert r['id'] not in ids, r['id']
    ids.add(r['id'])
    assert r['status'] in {'valide','test_identifie','code_identifie','ecart','a_verifier'}
    assert r['title'] and r['domain'] and r['source']
    for f in r['code'].split(';')+r['test'].split(';'):
        if f:
            assert (root/f).is_file(), (r['id'],f)
    if r['status']=='valide':
        assert r.get('evidence') and r.get('test') and r.get('reference_precise'), r['id']
print(f'{len(ids)} entrées : structure cohérente (pas une validation réglementaire).')
