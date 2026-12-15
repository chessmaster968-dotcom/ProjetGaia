"""Import JSON et classement dans Chromium réel, avec moteur Pyodide."""
import json
import re
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright, expect


def verifier_initiative_extension(page,root):
    """Transfert du popup, avec le moteur réel et une position publique modifiée."""
    d=json.loads((root/'coup61.json').read_text(encoding='utf-8'))
    pid=str(d['gamestate']['active_player'])
    for j,p in d['players'].items():
        p.update(raceId=1,techs=[],fedTiles=[],knowledge=0,ore=0,gold=0,qic=0,
                 power=[0]*4,hasPassed=0,research=[0]*7)
        d.setdefault('income',{})[j]=[0,0,4 if j==pid else 0,0,[],[],[],0]
    d['players'][pid].update(fedTiles=[{'fedTokenId':1,'isGreen':1}],research=[0,0,4,0,0,0,0])
    d['board'].update(roundNum=5,availBoosters=[10,13,9])
    d['board']['lostFleet']['ships']=[]
    d['passOrder']=[]
    page.evaluate("""source => {
        const statut=document.querySelector('#decision');
        window.etapesTest=[];
        new MutationObserver(()=>window.etapesTest.push(statut.textContent)).observe(
            statut,{childList:true});
        const transfert=new DataTransfer();
        transfert.items.add(new File([source],'position-bga.json',{type:'application/json'}));
        const input=document.querySelector('#import');
        input.files=transfert.files;
        input.dispatchEvent(new Event('change',{bubbles:true}));
    }""",json.dumps(d))
    expect(page.locator('#engine-version')).to_have_text('Moteur 221 · Rapide',timeout=90000)
    expect(page.locator('#sequences-status')).to_be_visible(timeout=120000)
    etapes=page.evaluate('window.etapesTest')
    for i in range(1,4):
        assert any('initiative' in t and f'({i}/3)' in t for t in etapes),etapes
    assert 'Préparation du classement…' in etapes
    print('Extension et moteur réel : les trois boosters ont été évalués.')


def verifier_copie_extension(page, root):
    # Même transfert de fichier que l'extension. Seul l'exemple public est copié.
    source = (root / 'coup61.json').read_text(encoding='utf-8')
    page.clock.install()
    page.evaluate("""source => {
        window.Worker = class { postMessage(){} terminate(){} };
        const transfert = new DataTransfer();
        transfert.items.add(new File([source], 'position-bga.json', {type:'application/json'}));
        const input = document.querySelector('#import');
        input.files = transfert.files;
        input.dispatchEvent(new Event('change', {bubbles:true}));
    }""", source)
    expect(page.locator('#decision')).to_contain_text('Chargement du moteur')
    page.clock.fast_forward(121000)
    expect(page.locator('#decision')).to_contain_text('limite de 120 secondes')
    page.context.grant_permissions(['clipboard-read', 'clipboard-write'],
                                   origin=page.evaluate('location.origin'))
    page.locator('#copy-json').click()
    expect(page.locator('#export-status')).to_contain_text('JSON copié')
    assert page.evaluate('navigator.clipboard.readText()') == source
    page.evaluate("""Object.defineProperty(navigator, 'clipboard', {
        value: {writeText: async () => {throw new Error('Refus simulé');}}
    })""")
    page.locator('#copy-json').click()
    texte = page.locator('#export-text')
    expect(texte).to_be_visible()
    expect(texte).to_be_focused()
    assert texte.evaluate('el => el.value.slice(el.selectionStart, el.selectionEnd)') == source
    expect(page.locator('#decision')).to_contain_text('limite de 120 secondes')
    page.evaluate("analyserImport('{}')")
    expect(texte).to_be_hidden()
    expect(texte).to_have_value('')
    expect(page.locator('#export-json')).to_be_disabled()
    expect(page.locator('#copy-json')).to_be_hidden()


def main():
    export=Path(sys.argv[1]).resolve()
    root=Path(__file__).resolve().parent
    server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=str(root)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True)
            page=browser.new_page()
            erreurs=[]
            page.on('pageerror',lambda e: erreurs.append(str(e)))
            page.goto(f'http://127.0.0.1:{server.server_port}/index.html')
            expect(page.locator('#count-total')).to_contain_text('Exemple sans estimation')
            expect(page.locator('#position')).to_contain_text('Position d’exemple')
            expect(page.locator('#app-version')).to_be_visible()
            expect(page.locator('#app-version')).to_have_text('Version V221')
            expect(page.locator('#release-version')).to_be_hidden()
            expect(page.locator('#import')).to_be_hidden()
            expect(page.locator('#export-json')).to_be_disabled()
            expect(page.locator('#export-hint')).to_be_visible()
            expect(page.locator('#copy-json')).to_be_hidden()
            page.locator('#position-import-button').click()
            expect(page.locator('#import')).to_be_visible()
            page.locator('#import').set_input_files(str(export))
            # The export must not wait for notation or anticipation.
            expect(page.locator('#export-json')).to_be_enabled()
            expect(page.locator('#export-hint')).to_be_hidden()
            expect(page.locator('#copy-json')).to_be_visible()
            with page.expect_download() as transfert:
                page.locator('#export-json').click()
            telechargement = transfert.value
            assert telechargement.suggested_filename.startswith('gaia-bga-coup-')
            assert telechargement.path().read_bytes() == export.read_bytes()
            expect(page.locator('#export-status')).to_contain_text(telechargement.suggested_filename)
            expect(page.locator('#sequences-status')).to_be_visible(timeout=180000)
            expect(page.locator('#position')).to_contain_text('Position importée')
            expect(page.locator('#import')).to_be_hidden()
            carte = page.locator('#map')
            for atlas in ('atlas-planetes', 'atlas-batiments'):
                expect(carte).to_have_class(re.compile(r'\b'+atlas+r'-pret\b'))
            assert carte.locator('.planet-art').count() > 0
            # BGA place le voisin +q en bas à droite et le voisin +r droit en bas.
            centres = carte.locator('g[data-case]').evaluate_all("""cells => cells.map(cell => {
                const {e, f} = cell.transform.baseVal.getItem(0).matrix;
                return [cell.dataset.case, e, f];
            })""")
            centres = {tuple(map(int, cle.split(','))): (x, y) for cle, x, y in centres}
            q, r = next((q, r) for q, r in centres if (q+1, r) in centres and (q, r+1) in centres)
            x, y = centres[q, r]
            xq, yq = centres[q+1, r]
            xr, yr = centres[q, r+1]
            assert xq > x and yq > y and xr == x and yr > y, 'Orientation de la carte différente de BGA'
            # Le statut de fin actuel annonce explicitement la couverture
            # bornée ; un simple arrêt ou un message d'erreur ne suffit pas.
            expect(page.locator('#sequences-status')).to_have_text(
                re.compile(r'^Anticipation terminée · [1-9]\d* coups? examinés? · Recherche partielle$'),
                timeout=900000)
            expect(page.locator('#count-total')).to_contain_text(re.compile(r'· [1-9]\d* plans? classés?$'))
            expect(page.locator('#stop-plans')).to_be_hidden()
            expect(page.locator('#moves tr').first).to_be_visible()
            detail=page.locator('#moves .move-disclosure').first
            expect(detail.locator('.execution-guide')).to_be_hidden()
            detail.locator('summary').first.click()
            expect(detail.locator('.execution-guide')).to_be_visible()
            page.evaluate('render()')
            expect(detail.locator('.execution-guide')).to_be_visible()
            # Vérifier le nombre de candidats et la conservation des variantes,
            # indépendamment des éventuelles lignes de détail dans le tableau.
            def compte():
                texte=page.locator('#count-total').inner_text()
                total=re.match(r'(\d+) variantes? légales? · (\d+) plans? classés?',texte)
                visibles=page.locator('#count-filtre').inner_text()
                affichees=re.match(r'(\d+) (?:décisions?|variantes?) affichées?',visibles)
                assert total and affichees, (texte,visibles)
                return int(affichees[1]),int(total[1])
            synthese,total=compte()
            assert 0<synthese<=min(10,total)
            page.locator('#classement-complet').check()
            exhaustive,total2=compte()
            assert exhaustive==total2 and total2>=total
            # Le nombre exhaustif doit correspondre aux coups générés, pas
            # uniquement aux plans classés. Simuler ensuite un résultat sans plan.
            generes=page.evaluate('rows.length')
            assert exhaustive==total2==generes
            page.locator('#classement-complet').uncheck()
            assert compte()==(synthese,total)
            page.evaluate("""() => {
                const r=rows.find(r=>notes[r.group]?.[r.label]?.plan!==undefined);
                if(!r)throw Error('Aucun plan pour le test de non-classement');
                const n=notes[r.group][r.label];
                delete n.plan;
                delete n.transition;
                n.raison_plan='Non simulable (test)';
                render();
            }""")
            page.locator('#classement-complet').check()
            assert compte()==(generes,generes)
            expect(page.locator('#moves .score-unit',has_text='Non classé').first).to_be_visible()
            assert not page.locator('#moves .move-score',has_text='NaN').count()
            # Une décision légale sans plan doit rester accessible avec les mêmes filtres.
            famille=page.evaluate("""() => {
                const r=rows.find(c=>c.group!=='Académie'&&c.group!=='Bricolage');
                for(const n of Object.values(notes[r.group]||{})){
                    delete n.plan;
                    delete n.gain_irrevocable;
                }
                return r.group;
            }""")
            page.locator('#classement-complet').uncheck()
            page.locator('#family').select_option(famille)
            expect(page.locator('#moves-empty-text')).to_have_text('Aucune décision classée pour ces filtres.')
            page.locator('#voir-variantes').click()
            expect(page.locator('#family')).to_have_value(famille)
            expect(page.locator('#classement-complet')).to_be_checked()
            expect(page.locator('#moves tr').first).to_be_visible()
            expect(page.locator('#count-filtre')).to_contain_text('avec ces filtres')
            page.goto(f'http://127.0.0.1:{server.server_port}/')
            expect(page.locator('#count-total')).to_contain_text('Exemple sans estimation')
            verifier_initiative_extension(page,root)
            verifier_copie_extension(page, root)
            assert not erreurs, erreurs
            print(json.dumps(dict(decisions=synthese,variantes=total,chromium='OK')))
            browser.close()
    finally:
        server.shutdown()


if __name__=='__main__':
    main()
