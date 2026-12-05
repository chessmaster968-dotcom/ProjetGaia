"""Import JSON et classement dans Chromium réel, avec moteur Pyodide."""
import json
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright, expect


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
            page.locator('#import').set_input_files(str(export))
            expect(page.locator('#decision')).to_contain_text('choix calculés.',timeout=180000)
            # Le statut de fin actuel annonce explicitement la couverture
            # bornée ; un simple arrêt ou un message d'erreur ne suffit pas.
            import re
            expect(page.locator('#sequences-status')).to_have_text(
                re.compile(r'^Anticipation bornée terminée · [1-9]\\d* coups examinés · [1-9]\\d* plans classés · Comparaisons approfondies soumises au budget de calcul ; résultat non exhaustif\\.\\s*
            expect(page.locator('#moves tr').first).to_be_visible()
            # Vérifier le nombre de candidats et la conservation des variantes,
            # indépendamment des éventuelles lignes de détail dans le tableau.
            def compte():
                import re
                texte=page.locator('#count').inner_text()
                m=re.search(r'(\d+) (?:décisions|variantes) affichées / (\d+) variantes',texte)
                assert m, texte
                return tuple(map(int,m.groups()))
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
            assert not erreurs, erreurs
            print(json.dumps(dict(decisions=synthese,variantes=total,chromium='OK')))
            browser.close()
    finally:
        server.shutdown()


if __name__=='__main__':
    main()
),
                timeout=900000)
            expect(page.locator('#stop-plans')).to_be_hidden()
            expect(page.locator('#moves tr').first).to_be_visible()
            # Vérifier le nombre de candidats et la conservation des variantes,
            # indépendamment des éventuelles lignes de détail dans le tableau.
            def compte():
                import re
                texte=page.locator('#count').inner_text()
                m=re.search(r'(\d+) (?:décisions|variantes) affichées / (\d+) variantes',texte)
                assert m, texte
                return tuple(map(int,m.groups()))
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
            assert not erreurs, erreurs
            print(json.dumps(dict(decisions=synthese,variantes=total,chromium='OK')))
            browser.close()
    finally:
        server.shutdown()


if __name__=='__main__':
    main()
