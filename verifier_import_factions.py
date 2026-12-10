"""Smoke test du routage dans Chromium. Le worker tactique est isolé ici ;
les tests navigateur historiques vérifient séparément le calcul réel."""
import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parent
CELLS=json.loads("[[0,2,4,3],[0,4,7,2],[0,6,9,2],[0,-2,9,3],[1,0,7,3],[1,2,17,133],[1,4,4,2],[1,-4,8,16],[2,2,4,1],[2,4,12,215],[2,-1,6,3],[2,-4,9,16],[2,-6,1,16],[2,-7,9,16],[2,-3,15,131],[2,-8,11,214],[3,1,5,1],[3,-5,4,16],[3,-2,1,10],[3,-1,11,136],[4,3,2,1],[4,-2,2,10],[4,-4,4,10],[4,-7,5,9],[4,-6,11,135],[5,0,1,1],[5,2,3,1],[5,-8,6,9],[5,-10,3,9],[6,0,9,1],[6,-4,8,10],[6,-6,9,10],[6,-2,18,134],[7,0,11,213],[7,-6,9,10],[7,-9,8,9],[7,-11,9,9],[7,-7,9,212],[8,-11,7,9],[8,-1,3,15],[8,-3,8,15],[8,-8,12,212],[9,-5,7,15],[9,-6,11,211],[11,-4,2,15],[11,-5,9,15],[-2,3,12,137],[-2,4,3,2],[-2,6,5,2],[-2,7,2,2],[-2,-4,12,218],[-1,0,8,3],[-1,2,1,3],[-1,3,6,2],[-6,2,12,216],[-6,4,2,4],[-6,6,7,4],[-6,-1,9,17],[-5,0,8,17],[-5,5,3,4],[-4,1,6,17],[-4,3,5,4],[-4,7,11,217],[-4,-2,8,17],[-3,1,16,132],[-3,2,1,4],[-3,-1,5,17],[-7,4,6,4]]")
def draft():
    carte={}
    for q,r,t,n in CELLS:
        carte.setdefault(str(q),{})[str(r)]=dict(q=q,r=r,planetType=t,tileNum=n,buildings=[])
    return dict(gamestate=dict(name='stateSetupDraft'),players={k:dict(raceId=0) for k in ('a','b','c')},map=carte,board=dict(roundNum=0,config=dict(lostFleet=1),draftRaces=[17,2,14],roundBonus=[0,10,2,12,11,8,1],endGameBonus=[9,8],techs=[5,2,3,7,9,1,6,8,4],advTechs=[13,14,31,20,19,35,22],availFedTokens=[0,3,3,3,2,3,3,0],lostFleet=dict(MTTerraBoard=[5,7,2,4,1,3,6],ships=[dict(type=18,availFedTokenId=17,availArtifacts=[10,11,1,0]),dict(type=15,availFedTokenId=10,availTech=41),dict(type=16,availFedTokenId=14,availTech=42),dict(type=17,availFedTokenId=11,availTech=40)])))

def main():
    server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=str(ROOT)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True)
            page=browser.new_page()
            errors=[]
            page.on('pageerror',lambda e: errors.append(str(e)))
            page.add_init_script("""window.__workerCalls=[]; window.Worker=class {
              constructor(url){this.url=url;window.__workerCalls.push({url,posts:[]});this.call=window.__workerCalls.at(-1)}
              postMessage(message){this.call.posts.push(message)}
              terminate(){this.call.terminated=true}
            };""")
            page.goto(f'http://127.0.0.1:{server.server_port}/index.html')
            def upload(data):
                page.locator('#import').set_input_files(dict(name='position.json',mimeType='application/json',buffer=json.dumps(data).encode()))
            panel=page.locator('#faction-comparison-panel')
            table=page.locator('#faction-comparison-table')
            avec_action=draft()
            avec_action["board"]["advTechs"][1]=11
            upload(avec_action)
            expect(panel).to_be_visible(timeout=15000)
            expect(page.locator('#witness')).to_be_visible()
            expect(page.locator('#move-panel')).to_be_hidden()
            page.locator('.faction-comparison summary').click()
            for name in ('Itars','Lantides','Moweyds'):
                expect(table.locator('thead')).to_contain_text(name)
            expect(table.locator("tbody tr").first).to_contain_text("Note finale pondérée")
            for note in ("5,99 / 10", "6,28 / 10", "6,63 / 10"):
                expect(table.locator("tbody tr").first).to_contain_text(note)
            assert page.evaluate('window.__workerCalls.length')==0
            page.locator('#faction-choice').select_option('14')
            page.locator('#faction-scenario').select_option('avec-qic')
            page.locator('.faction-locate').first.click()
            markers=page.locator('#faction-map-markers')
            expect(markers.locator('[data-depart-role=site]')).to_have_count(2)
            expect(markers.locator('[data-depart-role=extension]')).to_have_count(1)
            expect(markers.locator('[data-depart-role=alternative]')).to_have_count(1)
            cells=markers.locator('[data-coordinates]').evaluate_all("elements=>elements.map(e=>e.dataset.coordinates)")
            assert len(set(cells))==4
            for coordinates in cells:
                expect(page.locator(f'#map [data-case="{coordinates}"]')).to_have_count(1)
            bid=panel.locator('.faction-bid-disclosure')
            bid.locator('summary').click()
            plafonds=bid.locator('input[type=number]')
            expect(plafonds).to_have_count(3)
            assert [champ.input_value() for champ in plafonds.all()]==['','','']
            plafonds.first.fill('7')
            assert [champ.input_value() for champ in plafonds.all()]==['7','','']

            sans_tech=draft()
            del sans_tech["board"]["advTechs"]
            upload(sans_tech)
            expect(panel.locator("#faction-comparison-status")).to_contain_text("incomplète")
            page.locator(".faction-comparison summary").click()
            notes=table.locator("tbody tr").first
            for note in ("6,07 / 10", "6,24 / 10", "6,12 / 10"):
                expect(notes).to_contain_text(note)
            expect(notes.get_by_text("Provisoire · 85 % des critères pondérés")).to_have_count(3)
            expect(panel.locator("input[type=number]")).to_have_count(0)

            incomplet=draft()
            del incomplet['board']['roundBonus']
            cellule=next(iter(next(iter(incomplet['map'].values())).values()))
            del cellule['buildings']
            upload(incomplet)
            expect(panel.locator('#faction-comparison-status')).to_contain_text('incomplète')
            expect(panel).to_contain_text('Bonus de manche incomplets')
            expect(panel.locator('input[type=number]')).to_have_count(0)
            expect(page.locator('#map title',has_text='Occupation inconnue')).to_have_count(1)
            # Revenir à un export de jeu réel via le même bouton.
            tactical=json.loads((ROOT/'coup61.json').read_text())
            upload(tactical)
            expect(panel).to_be_hidden()
            expect(page.locator('#witness')).to_be_visible()
            expect(page.locator('#move-panel')).to_be_visible()
            expect(markers).to_have_count(0)
            page.wait_for_function("window.__workerCalls.some(c=>c.posts.some(p=>p.source))")
            assert page.evaluate("JSON.parse(window.__workerCalls.at(-1).posts[0].source).gamestate.name")==tactical['gamestate']['name']
            # Retour au draft : arrêt du worker et aucune rémanence tactique.
            upload(draft())
            expect(panel).to_be_visible()
            expect(page.locator('#witness')).to_be_visible()
            expect(page.locator('#move-panel')).to_be_hidden()
            assert page.evaluate('window.__workerCalls.at(-1).terminated') is True
            page.goto(f'http://127.0.0.1:{server.server_port}/factions.html')
            page.wait_for_url('**/index.html?factions=1')
            expect(page.locator('#import')).to_be_visible()
            upload(draft())
            expect(panel).to_be_visible()
            expect(page.locator('#map .planet-art').first).to_be_visible()
            assert not errors,errors
            browser.close()
            print('Import commun : draft complet et incomplet, plafonds personnels, carte, retour tactique et entrée Factions vérifiés.')
    finally:
        server.shutdown()

if __name__=='__main__':
    main()
