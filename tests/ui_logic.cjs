// Tests data presentation and event handlers without requiring a browser binary.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const root = path.join(__dirname, '..');
const graph = JSON.parse(fs.readFileSync(path.join(root, 'data/processed/graph.json')));
const world = JSON.parse(fs.readFileSync(path.join(root, 'web/world.geojson')));
const html = fs.readFileSync(path.join(root, 'web/index.html'), 'utf8');

class Element {
  constructor(tag='div') {
    this.tagName=tag; this.children=[]; this.dataset={}; this.style={};
    this.attributes={}; this.value=''; this.hidden=false; this.className='';
    this.classList={toggle(){}};
  }
  append(...children) { this.children.push(...children); }
  replaceChildren(...children) { this.children=children; }
  setAttribute(key,value) { this.attributes[key]=value; }
  addEventListener() {}
  get lastChild() { return this.children.at(-1); }
  getContext() {
    return new Proxy({}, {get:(o,k)=>o[k]??(k==='measureText'?()=>({width:80}):()=>{})});
  }
  getBoundingClientRect() { return {width:960,height:480}; }
}
const elements = Object.fromEntries([...html.matchAll(/id="([^"]+)"/g)].map(m=>[m[1],new Element()]));
const tabs=['claim','flow','revaluation','wealth'].map(mode=>Object.assign(new Element('button'),{dataset:{mode}}));
const doc={
  getElementById: id=>elements[id],
  createElement: tag=>new Element(tag),
  querySelectorAll: ()=>tabs,
  querySelector: ()=>new Element()
};
const ctx=vm.createContext({
  document:doc,window:{devicePixelRatio:1},console,
  ResizeObserver:class{observe(){}},
  fetch:async url=>({ok:true,json:async()=>url.includes('graph.json')?graph:world})
});
function run(code){return vm.runInContext(code,ctx)}
function find(el,cls){return [el,...el.children.flatMap(c=>c instanceof Element?find(c,cls):[])].filter(e=>e.className.split(' ').includes(cls))}
(async()=>{
  await run(fs.readFileSync(path.join(root,'web/app.js'),'utf8'));
  const format=run('fmt');
  assert.equal(format(1234),'$1.2K');
  assert.equal(format(1_234_567),'$1.2M');
  assert.equal(format(-1_234_567_890),'−$1.2B');
  assert.equal(format(1_234_567_890_123),'$1.2T');
  assert.equal(format(999_999),'$1.0M');
  assert.equal(format(null),'Unavailable');
  const fwtw=graph.metadata.sources['fwtw_data.csv'].url,dfa=graph.metadata.sources['dfa.zip'].url;
  function checkSources(url){
    for(const id of ['source1','source2','source3','map-source','side-source']){
      const links=find(elements[id],'source-link');
      assert(links.some(a=>a.href===url&&a.textContent==='source'),id);
    }
  }
  checkSources(fwtw);
  function checkFocus(focus){
    const edges=run('selectClaims()'), expected=new Map();
    for(const e of edges){
      if(e.from_id===e.to_id)continue;
      const dir=e.from_id===focus?'out':e.to_id===focus?'in':null;
      if(!dir)continue;
      const key=dir+'|'+(dir==='out'?e.to_id:e.from_id);
      expected.set(key,(expected.get(key)||0)+e.value);
    }
    const arrows=find(elements['focus-graph'],'relationship-edge');
    assert.equal(arrows.length,expected.size);
    for(const edge of arrows){
      const amount=find(edge,'edge-amount')[0],k=amount.dataset.direction+'|'+amount.dataset.peer;
      assert.equal(Number(amount.dataset.value),expected.get(k));
      assert.equal(amount.textContent,format(expected.get(k)));
      assert.equal(find(edge,'source-link')[0].href,fwtw);
      amount.onclick();
      assert(find(elements.inspector,'source-link').length);
    }
    assert(expected.size>0);
    checkSources(fwtw);
  }
  run("selectEntity('fwtw:15')");
  checkFocus('fwtw:15');
  elements.instrument.value='loans'; elements.quarter.value=graph.metadata.periods[0]; run('render()');
  checkFocus('fwtw:15');
  run("selectEntity('fwtw:26')");checkFocus('fwtw:26');
  run("setMode('wealth')");checkSources(dfa);
  assert.equal(find(elements['focus-graph'],'wealth-chart-row').length,5);
  const top1=run("wealthRows().filter(r=>['dfa:TopPt1','dfa:RemainingTop1'].includes(r.node.id)).reduce((s,r)=>s+r.net,0)");
  assert.equal(elements.metric2.textContent,format(top1));
  run("setMode('flow')");assert.equal(elements.metric1.textContent,'Unavailable');
  run("setMode('revaluation')");assert.equal(elements.metric1.textContent,'Unavailable');
  run("setMode('claim')");checkSources(fwtw);
  console.log('UI logic: formatting, signed edge sums, filtering, provenance and modes passed');
})().catch(err=>{console.error(err);process.exitCode=1});
