// Le calcul tourne hors du fil d’affichage. Le JSON reste dans le navigateur.
let runtime;
async function initialiser() {
  importScripts('https://cdn.jsdelivr.net/pyodide/v0.27.7/full/pyodide.js');
  const py = await loadPyodide({indexURL:'https://cdn.jsdelivr.net/pyodide/v0.27.7/full/'});
  await Promise.all(['analyse','objectifs','factions','puissance','conversions'].map(async name => {
    const response = await fetch(name + '.py');
    if (!response.ok) throw Error('Module indisponible : ' + name);
    py.FS.writeFile(name + '.py', await response.text());
  }));
  py.runPython('import sys, os; sys.path.insert(0, os.getcwd())');
  return py;
}
onmessage = async ({data}) => {
  try {
    const py = await (runtime ||= initialiser());
    py.globals.set('export_bga', data);
    const result = py.runPython(`
import json
from analyse import analyze
position = json.loads(export_bga)
json.dumps(analyze(position))
`);
    postMessage({moves:JSON.parse(result)});
  } catch (err) {
    postMessage({error:String(err.message).split('\n').filter(Boolean).pop()});
  }
};
