'use strict';
const $=id=>document.getElementById(id);
function fmt(value){
    if(value==null || !Number.isFinite(value))return 'Unavailable';
    const units=['','K','M','B','T'];
    let magnitude=Math.abs(value),i=0;
    while(i<units.length-1&&magnitude>=1000){magnitude/=1000;i++}
    if(i<units.length-1&&Number(magnitude.toFixed(1))>=1000){magnitude/=1000;i++}
    return (value<0?'−':'')+'$'+magnitude.toFixed(1)+units[i];
}
const instrumentNames={currency_and_deposits:'Cash and deposits',debt_securities:'Bonds and other debt securities',loans:'Loans',equity_and_investment_fund_shares:'Stocks and investment funds',insurance_pension_standardized_guarantees:'Insurance and pensions',other_accounts_receivable_payable:'Other amounts owed'};
const human=x=>instrumentNames[x]||x.replaceAll('_',' ').replace(/^./,c=>c.toUpperCase());
const instruments=Object.keys(instrumentNames);
const state={mode:'claim',level:'world',focus:null};
let graph,world,labels,canvas=$('map'),ctx=canvas.getContext('2d'),hotspots=[],current=[];
const colors={red:'#f08683',green:'#50d5aa',neutral:'#486579',ink:'#acc4d0'};
const ROW='fwtw:26';
const FWTW_DOC='https://www.federalreserve.gov/releases/efa/fwtw.htm';
const DFA_DOC='https://www.federalreserve.gov/releases/z1/dataviz/dfa/';
function region(n){return n===ROW?'ROW':'US'}
function period(){return $('quarter').value}
function selectClaims(){return graph.edges.filter(e=>e.kind==='claim'&&(!$('instrument').value||e.instrument===$('instrument').value)).flatMap(e=>{const v=e.values.find(v=>v.as_of===period());return v&&v.market_value!==0?[{...e,value:v.market_value,obs:v}]:[]})}
function external(edges){return edges.filter(e=>region(e.from_id)!==region(e.to_id))}
function total(edges){return edges.reduce((sum,e)=>sum+e.value,0)}
function exposure(edges){const out=total(edges.filter(e=>region(e.from_id)==='US'&&region(e.to_id)==='ROW'));const inc=total(edges.filter(e=>region(e.from_id)==='ROW'&&region(e.to_id)==='US'));return {out,inc,net:inc-out}}
function setMode(mode){state.mode=mode;state.focus=null;state.level='world';render()}
function setLevel(level,focus=null){state.level=level;state.focus=level==='row'?ROW:focus;render()}
function selectEntity(id){setLevel(id===ROW?'row':'us',id)}
function make(tag,cls,text){const el=document.createElement(tag);if(cls)el.className=cls;if(text!=null)el.textContent=text;return el}
const fwtwSource=()=>graph.metadata.sources['fwtw_data.csv'].url;
const dfaSource=()=>graph.metadata.sources['dfa.zip'].url;
function sourceLink(url,description){const a=make('a','source-link','source');a.href=url;a.target='_blank';a.rel='noopener noreferrer';a.setAttribute('aria-label','source: '+description);a.title=description;return a}
function sources(container,entries){
    container.replaceChildren();
    const seen=new Set();
    const multiple=new Set(entries.map(([url])=>url).filter(Boolean)).size>1;
    for(const [url,description] of entries){
        if(!url||seen.has(url))continue;
        if(seen.size)container.append(make('span','source-separator',' · '));
        seen.add(url);if(multiple)container.append(make('span','source-name',url.includes('dfa')?'Wealth':'Claims'));container.append(sourceLink(url,description));
    }
}
function claimSources(edges){return edges.length?edges.map(e=>[e.obs.provenance.source_url,'Federal Reserve financial claims data']):[[fwtwSource(),'Federal Reserve financial claims data']]}
function wealthSources(rows){return rows.length?rows.map(r=>[r.obs.provenance.source_url,'Federal Reserve household wealth data']):[[dfaSource(),'Federal Reserve household wealth data']]}
function metrics(values,names,notes,entries){
    values.forEach((v,i)=>{$('metric'+(i+1)).textContent=fmt(v);$('label'+(i+1)).textContent=names[i];$('note'+(i+1)).textContent=notes[i];sources($('source'+(i+1)),entries)});
}
function detailRow(e,max){
    let wrapper=make('div','detail-row'),btn=make('button','detail');btn.type='button';
    btn.append(make('strong','',labels[e.from_id]+' → '+labels[e.to_id]));
    let row=make('div','detail-meta');row.append(make('span','',human(e.instrument)),make('span','amount',fmt(e.value)));btn.append(row);
    let bar=make('div','bar'),fill=make('i');fill.style.width=Math.max(1,Math.abs(e.value)/Math.max(1,max)*100)+'%';bar.append(fill);btn.append(bar);
    btn.onclick=()=>inspect(e);wrapper.append(btn,sourceLink(e.obs.provenance.source_url,'Financial claims: '+labels[e.from_id]+' to '+labels[e.to_id]));return wrapper;
}
function inspect(e){
    const box=$('inspector');box.hidden=false;
    box.replaceChildren(make('h3','',labels[e.from_id]+' → '+labels[e.to_id]),make('p','',fmt(e.value)+' · '+period()+' · estimated financial claim'));
    const p=e.obs.provenance;box.append(sourceLink(p.source_url,'Federal Reserve financial claims data'));
    let list=make('ul');
    for(const c of p.fed_components)list.append(make('li','',graph.metadata.instrument_names[c.instrument_code]+' · '+fmt(c.value_usd)));
    box.append(list);let det=make('details');det.append(make('summary','','Source details'),make('p','',p.source+' · '+p.vintage+' · '+p.basis+' · SHA-256 '+p.source_hash));box.append(det)
}
function wealthRows(){return graph.nodes.filter(n=>n.partition_scheme==='wealth_percentile').map(n=>{let obs=n.balance_sheet.find(o=>o.as_of===period());if(!obs)return null;let net=obs.positions.reduce((s,p)=>s+p.market_value*(p.side==='asset'?1:-1),0);return {node:n,obs,net}}).filter(Boolean)}
function groupRelationships(edges,focus,direction){
    const groups=new Map();
    for(const e of edges){
        if(e.from_id===e.to_id)continue;
        const outgoing=direction==='out';
        if((outgoing?e.from_id:e.to_id)!==focus)continue;
        const peer=outgoing?e.to_id:e.from_id;
        if(!groups.has(peer))groups.set(peer,[]);
        groups.get(peer).push(e);
    }
    return [...groups].map(([peer,edges])=>({peer,edges,value:total(edges)})).sort((a,b)=>Math.abs(b.value)-Math.abs(a.value));
}
function inspectRelationship(r,focus,direction){
    const box=$('inspector');box.hidden=false;
    const from=direction==='out'?focus:r.peer,to=direction==='out'?r.peer:focus;
    box.replaceChildren(make('h3','',labels[from]+' → '+labels[to]),make('p','',fmt(r.value)+' · '+period()+' · total of selected asset types'));
    const src=make('div','sources');sources(src,claimSources(r.edges));box.append(src);
    const breakdown=make('ul');
    for(const e of [...r.edges].sort((a,b)=>Math.abs(b.value)-Math.abs(a.value))){
        const li=make('li','',human(e.instrument)+' · '+fmt(e.value)+' ');li.append(sourceLink(e.obs.provenance.source_url,'Source instrument data'));breakdown.append(li);
    }
    box.append(breakdown);
}
function renderFocus(edges,focus){
    const box=$('focus-graph');
    box.replaceChildren();
    const selected=make('div','selected-entity');selected.append(make('span','','Selected entity'),make('strong','',labels[focus]));box.append(selected);
    const columns=make('div','relationship-columns');
    for(const direction of ['in','out']){
        const incoming=direction==='in',relationships=groupRelationships(edges,focus,direction);
        const panel=make('section','relationship-panel '+direction);
        const heading=make('div','relationship-heading');
        heading.append(make('h3','',incoming?'Claims others hold on this entity':'Claims this entity holds on others'),make('p','',(incoming?'Others → selected entity':'Selected entity → others')+' · '+relationships.length+' counterparties'));
        panel.append(heading);
        const rows=make('div','relationship-rows');
        for(const r of relationships){
            const row=make('div','relationship-row');
            const node=make('button','peer-node',labels[r.peer]);node.type='button';node.onclick=()=>selectEntity(r.peer);node.title='Explore '+labels[r.peer];
            const edge=make('div','relationship-edge'+(r.value<0?' negative':''));
            const amount=make('button','edge-amount',fmt(r.value));amount.type='button';amount.title='View asset breakdown';amount.setAttribute('aria-label',labels[incoming?r.peer:focus]+' to '+labels[incoming?focus:r.peer]+': '+fmt(r.value)+'. View asset breakdown');amount.onclick=()=>inspectRelationship(r,focus,direction);
            amount.dataset.value=String(r.value);amount.dataset.peer=r.peer;amount.dataset.direction=direction;
            const line=make('span','edge-line');line.setAttribute('aria-hidden','true');
            const src=make('div','edge-source sources');sources(src,claimSources(r.edges));
            edge.append(amount,line,src);
            const endpoint=make('span','entity-endpoint');endpoint.setAttribute('aria-hidden','true');
            if(incoming)row.append(node,edge,endpoint);else row.append(endpoint,edge,node);
            rows.append(row);
        }
        if(!relationships.length)rows.append(make('p','muted','No claims in this direction for the selected asset type.'));
        panel.append(rows);columns.append(panel);
    }
    box.append(columns);
    const self=edges.filter(e=>e.from_id===focus&&e.to_id===focus);
    if(self.length){
        const within=make('div','self-claims');within.append(make('span','','Claims within this same sector'));
        const amount=make('button','edge-amount',fmt(total(self)));amount.onclick=()=>inspectRelationship({peer:focus,edges:self,value:total(self)},focus,'out');within.append(amount);
        const src=make('span','sources');sources(src,claimSources(self));within.append(src);box.append(within);
    }
}
function render(){
    if(!graph)return;
    current=selectClaims();
    const cross=external(current),x=exposure(cross),list=$('detail-list'),focus=state.mode==='claim'?state.focus:null;
    list.replaceChildren();$('inspector').hidden=true;
    document.querySelectorAll('.tab').forEach(b=>{b.classList.toggle('active',b.dataset.mode===state.mode);b.setAttribute('aria-pressed',String(b.dataset.mode===state.mode))});
    $('instrument').disabled=state.mode!=='claim';
    $('crumb').textContent=state.level==='world'?'':state.level==='row'?' / Rest of world':' / U.S. accounts'+(focus?' / '+labels[focus]:'');
    $('sector').hidden=state.mode!=='claim'||state.level==='world';$('sector').value=focus||'';
    $('drill').disabled=state.mode!=='claim';$('row').disabled=state.mode!=='claim';$('zoom-in').disabled=state.mode!=='claim';$('zoom-out').disabled=state.level==='world';
    const showMap=state.mode==='claim'&&!focus;
    $('map-body').hidden=!showMap;$('focus-graph').hidden=showMap;$('basemap-credit').hidden=!showMap;
    document.querySelector('.map-key').hidden=state.mode!=='claim'||state.level!=='world';
    let entries;
    if(state.mode==='claim'){
        const view=focus?current.filter(e=>e.from_id===focus||e.to_id===focus):state.level==='us'?current.filter(e=>region(e.from_id)==='US'&&region(e.to_id)==='US'):cross;
        entries=claimSources(view);
        $('notice').textContent='A financial claim is something one entity owns that another has issued or owes, such as a loan or stock. These are outstanding balances, not cash moving between entities.';
        $('map-title').textContent=state.level==='world'?'Financial claims around the world':state.level==='row'?'Rest-of-world counterparties':focus?labels[focus]+' counterparties':'U.S. financial sectors';
        $('map-description').textContent=focus?'Each arrow points from the holder to the issuer. The amount is the signed total for the selected asset type(s). Select an entity to explore it, or an amount to see its breakdown. Dashed arrows are negative balances.':state.level==='world'?'The arrows show the value of claims held across the U.S. border. Select a region to explore its financial relationships.':'The network shows the largest relationships between U.S. sectors. Select a sector to see all its counterparties. Positions are not geographic.';
        $('side-title').textContent='Largest claims by asset type';$('side-description').textContent='Select a relationship to see the assets behind its value.';
        if(focus){
            const held=total(view.filter(e=>e.from_id===focus)),owed=total(view.filter(e=>e.to_id===focus));
            metrics([held,owed,held-owed],['Claims held','Claims others hold on this entity','Net claim position'],['Assets issued by others or within this sector','Assets this entity or sector has issued','Claims held minus claims issued'],entries);
            $('metric3').style.color='';renderFocus(view,focus);
        }else if(state.level==='us'){
            const domestic=total(view);
            metrics([domestic,x.out,x.inc],['Claims within U.S. sectors','U.S. holds abroad','Rest of world holds on U.S.'],['Includes claims within the same sector','Claims issued by the rest of world','Claims issued by U.S. accounts'],entries);
            $('metric3').style.color='';
        }else{
            metrics([x.out,x.inc,x.net],['U.S. holds abroad','Rest of world holds on U.S.','Net claims on the U.S.'],['Claims issued by the rest of world','Claims issued by U.S. accounts','Claims on U.S. minus U.S. claims abroad'],entries);
            $('metric3').style.color=x.net>0?colors.green:x.net<0?colors.red:'';
        }
        const rows=[...view].sort((a,b)=>Math.abs(b.value)-Math.abs(a.value));
        for(const e of rows.slice(0,14))list.append(detailRow(e,Math.abs(rows[0].value)));
        if(rows.length>14)list.append(make('p','muted','Showing the 14 largest asset-level claims.'));
        if(!rows.length)list.append(make('p','muted','No nonzero claims for this selection.'));
    }else if(state.mode==='wealth'){
        const rows=wealthRows(),sum=rows.reduce((s,r)=>s+r.net,0);entries=wealthSources(rows);
        $('notice').textContent='Net worth is what households own minus what they owe. These estimates group U.S. households by wealth, not location.';
        $('map-title').textContent='U.S. household wealth';$('map-description').textContent='The chart compares wealth across five groups of households, from the wealthiest 0.1% to the bottom 50%.';
        $('side-title').textContent='Wealth by group';$('side-description').textContent='Select a group to see its average net worth and number of households.';
        metrics([rows.length?sum:null,rows.length?rows.filter(r=>['dfa:TopPt1','dfa:RemainingTop1'].includes(r.node.id)).reduce((s,r)=>s+r.net,0):null,rows.find(r=>r.node.id==='dfa:Bottom50')?.net??null],['Total household net worth','Top 1% net worth','Bottom 50% net worth'],['All five groups combined','Top 0.1% and next 0.9%','Bottom half of households'],entries);$('metric3').style.color='';
        const chart=$('focus-graph');chart.replaceChildren();const bars=make('div','wealth-chart');
        for(const r of rows){
            const item=make('div','wealth-chart-row'),head=make('div','wealth-chart-label');
            head.append(make('strong','',r.node.label),make('span','amount',fmt(r.net)),sourceLink(r.obs.provenance.source_url,'Federal Reserve household wealth data'));
            const track=make('div','wealth-track'),bar=make('div','wealth-fill');bar.style.width=Math.max(0,Math.min(100,100*r.net/sum))+'%';track.append(bar);item.append(head,track);bars.append(item);
        }
        chart.append(bars,make('p','muted','Bar length shows each group’s share of all U.S. household net worth.'));
        for(const r of rows){
            const wrapper=make('div','detail-row'),btn=make('button','detail');btn.append(make('strong','',r.node.label));
            let meta=make('div','detail-meta');meta.append(make('span','',(100*r.net/sum).toFixed(1)+'% of total'),make('span','amount',fmt(r.net)));btn.append(meta);
            let bar=make('div','bar'),fill=make('i');fill.style.width=Math.max(0,100*r.net/sum)+'%';bar.append(fill);btn.append(bar);
            btn.onclick=()=>{let box=$('inspector');box.hidden=false;box.replaceChildren(make('h3','',r.node.label),make('p','',r.obs.household_count.toLocaleString()+' households · '+fmt(r.net/r.obs.household_count)+' average net worth'),sourceLink(r.obs.provenance.source_url,'Federal Reserve household wealth data'),make('details',''));box.lastChild.append(make('summary','','Source details'),make('p','',r.obs.provenance.source+' · '+r.obs.provenance.vintage+' · estimated · SHA-256 '+r.obs.provenance.source_hash))};
            wrapper.append(btn,sourceLink(r.obs.provenance.source_url,'Federal Reserve household wealth data'));list.append(wrapper)
        }
    }else{
        const title=state.mode==='flow'?'Cash flows':'Price changes';
        entries=[[FWTW_DOC,'Federal Reserve financial claims documentation']];
        $('notice').textContent=state.mode==='flow'?'Cash flows show how much money moved during a period. The current source does not publish bilateral transactions.':'Price changes show how assets gain or lose value without money moving. The current source does not publish these changes.';
        $('map-title').textContent=title;$('map-description').textContent='No data available for this measure.';
        $('side-title').textContent=title;$('side-description').textContent='Changes in outstanding claims alone cannot tell us how much cash moved or asset prices changed.';
        metrics([null,null,null],['Outward','Inward','Net change'],['Not published','Not published','Not published'],entries);$('metric3').style.color='';list.append(make('p','muted','Select Financial claims or Wealth distribution to explore the available data.'));$('focus-graph').replaceChildren(make('div','empty-graph','No published values for this measure.'));
    }
    sources($('map-source'),entries);sources($('side-source'),entries);
    sources($('audit-source'),[[fwtwSource(),'Financial claims data'],[dfaSource(),'Household wealth data']]);
    let checks=graph.reconciliation.checks.filter(r=>r.key.includes(period())||!r.key.length),counts={};
    checks.forEach(r=>counts[r.status]=(counts[r.status]||0)+1);
    $('checks').textContent=Object.entries(counts).map(([k,v])=>v.toLocaleString()+' '+({pass:'passed',residual:'with differences',unavailable:'unavailable'}[k]||k.replaceAll('_',' '))).join(' · ');
    if(!$('audit-details').hidden)displayAudit();
    draw();
}
function displayAudit(){
    let box=$('audit-details');box.replaceChildren();
    const checks=graph.reconciliation.checks.filter(r=>r.key.includes(period())&&r.status==='residual').sort((a,b)=>Math.abs(b.residual_usd||0)-Math.abs(a.residual_usd||0));
    box.append(make('p','','Largest differences from reported totals (USD).'));
    for(const r of checks.slice(0,10)){
        const line=make('p','',r.check.replaceAll('_',' ')+' · '+r.key.join(' / ')+': '+fmt(r.residual_usd)+' ');
        const refs=make('span','sources');sources(refs,r.check.startsWith('dfa_')?[[dfaSource(),'Household wealth data']]:r.check==='cross_source_comparison'?[[fwtwSource(),'Financial claims data'],[dfaSource(),'Household wealth data']]:[[fwtwSource(),'Financial claims data']]);line.append(refs);box.append(line)
    }
}
function size(){let r=canvas.getBoundingClientRect(),d=window.devicePixelRatio||1;canvas.width=Math.round(r.width*d);canvas.height=Math.round(r.height*d);ctx.setTransform(d,0,0,d,0,0);return [r.width,r.height]}
function roundRect(x,y,w,h,r,fill,stroke){ctx.beginPath();ctx.roundRect(x,y,w,h,r);ctx.fillStyle=fill;ctx.fill();if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=1;ctx.stroke()}}
function text(x,y,s,color='#dfeef1',font='12px system-ui',align='left'){ctx.font=font;ctx.fillStyle=color;ctx.textAlign=align;ctx.fillText(s,x,y)}
function drawArrow(a,b,color,value,bend=0,max=1,showAmount=false){if(value===0)return;let dx=b[0]-a[0],dy=b[1]-a[1];let control=[(a[0]+b[0])/2+bend*dy/Math.max(1,Math.hypot(dx,dy)),(a[1]+b[1])/2-bend*dx/Math.max(1,Math.hypot(dx,dy))];ctx.beginPath();ctx.moveTo(...a);ctx.quadraticCurveTo(...control,...b);ctx.strokeStyle=color;ctx.lineWidth=1.5+4.5*Math.sqrt(Math.min(1,Math.abs(value)/Math.max(max,1)));ctx.setLineDash(value<0?[5,5]:[]);ctx.stroke();ctx.setLineDash([]);let angle=Math.atan2(b[1]-control[1],b[0]-control[0]);ctx.beginPath();ctx.moveTo(...b);ctx.lineTo(b[0]-11*Math.cos(angle-.38),b[1]-11*Math.sin(angle-.38));ctx.lineTo(b[0]-11*Math.cos(angle+.38),b[1]-11*Math.sin(angle+.38));ctx.closePath();ctx.fillStyle=color;ctx.fill();
if(showAmount){const x=(a[0]+2*control[0]+b[0])/4,y=(a[1]+2*control[1]+b[1])/4,label=fmt(value);ctx.font='600 12px system-ui';const width=ctx.measureText(label).width+14;roundRect(x-width/2,y-10,width,20,5,'#102735');text(x,y+4,label,color,'600 12px system-ui','center')}
}
function badge(x,y,w,heading,sub,accent,action){roundRect(x,y,w,52,7,'#102735',accent);text(x+12,y+20,heading,accent,'600 12px system-ui');text(x+12,y+38,sub,'#a8bdc9','11px system-ui');if(action)hotspots.push({x,y,w,h:52,action})}
function draw(){if(!world||!graph||$('map-body').hidden)return;let [w,h]=size();hotspots=[];ctx.clearRect(0,0,w,h);let zoom=state.level==='us'?2.1:1;let mapW=w*0.96, mapH=h*0.74,scale=Math.min(mapW/360,mapH/180)*zoom;let cx=state.level==='us'?w*.45+98*scale:w/2,cy=state.level==='us'?h*.40+36*scale:h*.47;const project=([lon,lat])=>[cx+lon*scale,cy-lat*scale];let x=exposure(external(current)),net=x.net;
for(let lat=-60;lat<=60;lat+=30){let a=project([-180,lat]),b=project([180,lat]);ctx.beginPath();ctx.moveTo(...a);ctx.lineTo(...b);ctx.strokeStyle='#1b3442';ctx.lineWidth=.6;ctx.stroke()}for(let lon=-150;lon<=150;lon+=30){let a=project([lon,-75]),b=project([lon,85]);ctx.beginPath();ctx.moveTo(...a);ctx.lineTo(...b);ctx.stroke()}
for(const f of world.features){if(f.properties.iso==='ATA')continue;let us=f.properties.iso==='USA',polys=f.geometry.type==='Polygon'?[f.geometry.coordinates]:f.geometry.coordinates;ctx.beginPath();for(const poly of polys){for(const ring of poly){let first=true;for(const p of ring){let q=project(p);if(first){ctx.moveTo(...q);first=false}else ctx.lineTo(...q)}ctx.closePath()}}ctx.fillStyle=us&&state.mode==='claim'?(net>0?'#235e53':net<0?'#703c42':'#304a58'):us&&state.mode==='wealth'?'#315c67':'#203847';ctx.strokeStyle=us&&state.mode==='claim'?(net>0?'#57bc99':net<0?'#ec8b86':'#4c6a7a'):'#345160';ctx.lineWidth=us?1.2:.55;ctx.fill('evenodd');ctx.stroke()}
if(state.mode==='claim'&&state.level==='world'){
let us=project([-98,37]),row=[w*.77,h*(w<560?.62:.73)];let cw=Math.min(170,w*.39),ux=Math.max(8,us[0]-cw/2),uy=Math.max(34,us[1]-79),rx=Math.min(w-cw-8,row[0]-cw/2),ry=row[1]+15;let a=[us[0]+7,us[1]+4],b=[rx+cw/2,ry-4],max=Math.max(Math.abs(x.out),Math.abs(x.inc));drawArrow(a,b,colors.red,x.out,48,max,true);drawArrow(b,a,colors.green,x.inc,48,max,true);ctx.fillStyle=net>0?colors.green:colors.red;ctx.beginPath();ctx.arc(...us,5,0,Math.PI*2);ctx.fill();
hotspots.push({x:us[0]-25,y:us[1]-15,w:50,h:35,action:()=>setLevel('us')});badge(ux,uy,cw,'U.S. accounts',fmt(net)+' net claims',net>0?colors.green:net<0?colors.red:colors.neutral,()=>setLevel('us'));badge(rx,ry,cw,'Rest of world', 'Aggregate · not located',net>0?colors.red:net<0?colors.green:colors.neutral,()=>setLevel('row'));

$('map-status').textContent='';
}else if(state.mode==='claim'){
// A non-geographic sector inset is deliberately placed over the map, not at fabricated locations.
let edges=state.level==='row'?external(current):state.focus?current.filter(e=>e.from_id===state.focus||e.to_id===state.focus):current.filter(e=>region(e.from_id)==='US'&&region(e.to_id)==='US');
let nodes=new Map();for(const e of edges){for(const id of [e.from_id,e.to_id])nodes.set(id,(nodes.get(id)||0)+Math.abs(e.value))}
let ids=[...nodes.keys()].sort((a,b)=>nodes.get(b)-nodes.get(a)).slice(0,6);if(state.focus&&!ids.includes(state.focus))ids.unshift(state.focus);if(state.level==='row'&&!ids.includes('fwtw:26'))ids.unshift('fwtw:26');let pts=new Map();let cx=w/2,cy=h*.42,r=Math.min(w*.32,h*.28);ids.forEach((id,i)=>pts.set(id,[cx+r*Math.cos(i*2*Math.PI/ids.length-Math.PI/2),cy+r*Math.sin(i*2*Math.PI/ids.length-Math.PI/2)]));
let pairs=new Map();for(const e of edges){if(e.from_id===e.to_id||!pts.has(e.from_id)||!pts.has(e.to_id))continue;let k=e.from_id+'|'+e.to_id;pairs.set(k,(pairs.get(k)||0)+e.value)}let max=Math.max(1,...[...pairs.values()].map(Math.abs));
for(const [k,v] of [...pairs].sort((a,b)=>Math.abs(b[1])-Math.abs(a[1])).slice(0,10)){let [a,b]=k.split('|'),pa=pts.get(a),pb=pts.get(b);let dx=pb[0]-pa[0],dy=pb[1]-pa[1],d=Math.hypot(dx,dy)||1;drawArrow([pa[0]+dx/d*15,pa[1]+dy/d*15],[pb[0]-dx/d*15,pb[1]-dy/d*15],v<0?colors.red:'#75bcae',v,18,max)}
for(const [id,p] of pts){let net=0;for(const e of edges){if(e.to_id===id)net+=e.value;if(e.from_id===id)net-=e.value}let c=net>=0?colors.green:colors.red;ctx.beginPath();ctx.arc(...p,8,0,2*Math.PI);ctx.fillStyle=c;ctx.fill();let width=Math.min(142,w*.32),xx=Math.max(6,Math.min(w-width-6,p[0]-width/2)),yy=Math.min(h-130,p[1]+14);roundRect(xx,yy,width,30,4,'#0e2431',c);let label=labels[id];text(xx+width/2,yy+19,label.length>20?label.slice(0,19)+'…':label,c,'10px system-ui','center');hotspots.push({x:xx,y:yy,w:width,h:30,action:()=>{if(state.level==='row')setLevel('us',id==='fwtw:26'?null:id);else setLevel('us',id)}})}
$('map-status').textContent='Select a sector to explore its claims.';
}else if(state.mode==='wealth'){let us=project([-98,37]);badge(Math.max(12,Math.min(w-180,us[0]-85)),Math.max(40,us[1]-48),165,'U.S. household wealth','5 wealth groups','#8cc7ce',()=>setLevel('us'));$('map-status').textContent='Select U.S. household wealth. Percentile groups have no local geographic breakdown.'}
else{$('map-status').textContent='No geographic values are published for this measure.';roundRect(w/2-115,h/2-24,230,48,7,'#102735','#3e5666');text(w/2,h/2+4,'No data for this measure','#b4c9d3','13px system-ui','center')}
}
canvas.addEventListener('click',e=>{const r=canvas.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top;for(const a of hotspots){if(x>=a.x&&x<=a.x+a.w&&y>=a.y&&y<=a.y+a.h){a.action();return}}});
canvas.addEventListener('wheel',e=>{if(state.mode==='claim'||state.mode==='wealth'){e.preventDefault();if(e.deltaY<0&&state.level!=='us')setLevel('us');else if(e.deltaY>0&&state.level!=='world')setLevel('world')}},{passive:false});
document.querySelectorAll('.tab').forEach(b=>b.onclick=()=>setMode(b.dataset.mode));$('sector').onchange=()=>$('sector').value?selectEntity($('sector').value):setLevel('us');$('quarter').onchange=render;$('instrument').onchange=render;$('world').onclick=$('zoom-out').onclick=()=>setLevel('world');$('drill').onclick=$('zoom-in').onclick=()=>setLevel('us');$('row').onclick=()=>setLevel('row');$('reset').onclick=()=>{$('quarter').value=graph.metadata.periods.at(-1);$('instrument').value='';setMode('claim')};$('audit-toggle').onclick=()=>{let b=$('audit-details');b.hidden=!b.hidden;$('audit-toggle').setAttribute('aria-expanded',String(!b.hidden));if(!b.hidden)displayAudit()};
new ResizeObserver(()=>draw()).observe(canvas);
Promise.all([fetch('../data/processed/graph.json').then(r=>{if(!r.ok)throw Error('Build the graph first');return r.json()}),fetch('world.geojson').then(r=>r.json())]).then(([g,m])=>{graph=g;world=m;labels=Object.fromEntries(g.nodes.map(n=>[n.id,n.label]));
Object.assign(labels,{'fwtw:10':'Nonfinancial corporations','fwtw:11':'Nonfinancial unincorporated businesses','fwtw:21':'State and local government','fwtw:31':'Federal government','fwtw:42':'Government-sponsored enterprises and agencies','fwtw:50':'Other financial businesses','fwtw:51':'Property and casualty insurers','fwtw:54':'Life insurers','fwtw:56':'Exchange-traded funds','fwtw:63':'Money market funds','fwtw:64':'Mortgage real estate investment trusts','fwtw:66':'Brokers and dealers','fwtw:67':'Asset-backed securities issuers','fwtw:75':'Foreign banking organizations','fwtw:76':'U.S.-chartered banks'});$('vintage').textContent=g.metadata.vintage;for(const t of g.metadata.periods){let opt=make('option','',t.slice(0,4)+' Q'+Math.ceil(Number(t.slice(5,7))/3));opt.value=t;$('quarter').append(opt)}$('quarter').value=g.metadata.periods.at(-1);for(const n of g.nodes.filter(n=>n.id.startsWith('fwtw:')).sort((a,b)=>labels[a.id].localeCompare(labels[b.id]))){let o=make('option','',labels[n.id]);o.value=n.id;$('sector').append(o)}for(const i of instruments){let opt=make('option','',human(i));opt.value=i;$('instrument').append(opt)}render()}).catch(e=>{$('notice').textContent='Unable to load empirical graph: '+e.message+'. Run the build command in README, then serve from the repository.';console.error(e)});
