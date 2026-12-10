window.renderLabour=function(data,code){
 const $=id=>document.getElementById(id),rows=data.series[code]||[],state=data.status?.[code],annual=state?.annual||{};
 const regions=['2580',...($('ref-county').checked?['25']:[]),...($('ref-country').checked?['00']:[])];
 const income=code==='9.2',employment=code==='9.1',from=Number($('start').value)||2000,indexed=$('display-mode').value==='index';
 const names={'9.1':'Sysselsättningsgrad 20–64 år','9.2':'Kvinnors mediannettoinkomst i relation till mäns','9.9':'Eftergymnasial utbildning 25–64 år'};
 const colors={'2580':'#005aa7','25':'#d97706','00':'#666666'};
 const years=[...new Set(rows.map(r=>r.year))].sort((a,b)=>a-b).filter(y=>y>=from);
 const lookup=new Map(rows.map(r=>[[r.region,r.year,r.sex,r.measure].join('|'),r]));
 const get=(r,y,g,m='main')=>lookup.get([r,y,g,m].join('|'))?.value;
 const base=years.find(y=>regions.every(r=>get(r,y,'totalt')>0));
 function trace(r,g,m='main',idx=false){
   return {x:years,y:years.map(y=>{const v=get(r,y,g,m);return v==null?null:idx?(base==null||y<base?null:100*v/get(r,base,g,m)):v}),type:'scatter',mode:'lines+markers',name:data.regions[r]+' · '+(m==='historical'?'RAMS':g),line:{color:colors[r],dash:m==='historical'?'dot':g==='män'?'dash':'solid'},connectgaps:false,hovertemplate:'%{x}: %{y:.2f}<extra>%{fullData.name}</extra>'};
 }
 function plot(id,title,traces,unit,extra={}){
   const has=traces.some(t=>t.y.some(v=>v!=null));
   Plotly.react(id,traces,{title,xaxis:{dtick:1},yaxis:{title:unit},margin:{t:65,l:75,r:65,b:65},annotations:has?[]:[{text:'Inga värden för valt urval',xref:'paper',yref:'paper',x:.5,y:.5,showarrow:false}],...extra},{responsive:true,displaylogo:false});
 }
 const main=regions.map(r=>trace(r,'totalt','main',indexed));
 if(employment&&!indexed)main.push(...regions.map(r=>trace(r,'totalt','historical')));
 plot('chart','1. '+names[code],main,indexed?'Index (basår '+(base??'saknas')+')':'Procent');
 plot('labour-gender','2. '+(income?'Mediannettoinkomst efter kön':'Utveckling efter kön'),regions.flatMap(r=>['kvinnor','män'].map(g=>trace(r,g,income?'median':'main'))),income?'Tusen kronor':'Procent');
 const rank=(k,name)=>({x:years,y:years.map(y=>annual[y]?.[k]??null),type:'scatter',mode:'lines+markers',name,line:{color:k==='rank'?'#005aa7':'#d97706'},yaxis:k==='rank'?'y':'y2',customdata:years.map(y=>annual[y]?.n??null),hovertemplate:'%{x}: %{y:.1f} · %{customdata} kommuner<extra>%{fullData.name}</extra>'});
 plot('labour-rank','3. Luleås kommunranking och percentil',[rank('rank','Placering'),rank('percentile','Percentil')],'Placering',{yaxis:{title:'Placering (1 högst)',range:[290,1]},yaxis2:{title:'Percentil (100 högst)',overlaying:'y',side:'right',range:[0,100]}});
 $('status').textContent=state?.ok?'Senast hämtat: '+state.updated.slice(0,10):state?.retained?'Tidigare data behålls – senaste hämtning misslyckades.':'Statistik ännu inte hämtad.';
 $('note').textContent=employment?'SCB TAB3200 (BAS från 2020); TAB4356/TAB5117 (RAMS, separat serie till 2021). Metodbrott – ingen generell korrigering. Ranking avser BAS.':income?'SCB TAB4840, 20+ år. Kvinnors median/mäns median × 100. Inkomster i löpande priser, tkr. Högre ranking betyder högre kvot, inte nödvändigtvis närmare 100 % om kvoten överstiger 100.':'Kolada N01982 för kommuner; SCB TAB3981 för län och rike, summering av exakta åldrar 25–64, inklusive okänd utbildning i nämnaren och forskarutbildning i täljaren. CKM kan ge små skillnader från 2025.';
 $('index-note').textContent=(indexed?'Index i huvuddiagrammet, övriga originalvärden. ':'Originalvärden. ')+'Percentil = 100 × (antal lägre + halva antalet lika)/antal kommuner. Delade placeringar. För inkomststatistiken ingår 289 kommuner 2000–2001 och 290 från 2002 enligt SCB:s publicerade värden.';
 $('index-heading').hidden=!indexed;
 const fmt=v=>v==null?'–':v.toLocaleString('sv-SE',{maximumFractionDigits:2});
 $('values').replaceChildren(...rows.filter(r=>regions.includes(r.region)&&r.year>=from).sort((a,b)=>b.year-a.year).map(r=>{
   const tr=document.createElement('tr');
   const vals=[r.year,data.regions[r.region]+' · '+r.sex,fmt(r.value),fmt(indexed&&r.measure==='main'&&r.sex==='totalt'&&base!=null&&r.year>=base?100*r.value/get(r.region,base,'totalt'):null),r.source];
   vals.forEach((v,i)=>{const td=document.createElement('td');td.textContent=v;if(i===3)td.hidden=!indexed;tr.append(td)});return tr;
 }));
};