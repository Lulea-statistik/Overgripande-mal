window.renderEnterprises=function(data){
 const $=id=>document.getElementById(id), rows=data.series['8.3']||[], state=data.status?.['8.3'];
 const regions=['2580',...($('ref-county').checked?['25']:[]),...($('ref-country').checked?['00']:[])];
 const colors={'2580':'#005aa7','25':'#d97706','00':'#666666'}, names=data.regions, from=Math.max(2010,Number($('start').value)||2010);
 const indexed=$('display-mode').value==='index', cfg={responsive:true,displaylogo:false}, table=[];
 const fmt=v=>v==null?'–':v.toLocaleString('sv-SE',{maximumFractionDigits:2});
 const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const maxYear=Math.max(from,...rows.map(r=>r.year)), years=Array.from({length:maxYear-from+1},(_,i)=>String(from+i));
 const quarterEnd=rows.filter(r=>r.measure==='quarter').map(r=>r.period).sort().at(-1);
 const quarters=years.flatMap(y=>[1,2,3,4].map(q=>y+'Q'+q)).filter(q=>q>= '2011Q1'&&quarterEnd&&q<=quarterEnd);
 const lookup=new Map(rows.map(r=>[[r.region,r.period,r.measure,r.category||''].join('|'),r]));
 function plot(id,title,measure,unit,periods,allowIndex=false){
   const traces=[], active=regions.filter(r=>periods.some(p=>lookup.has([r,p,measure,''].join('|'))));
   const base=allowIndex&&indexed?periods.find(p=>active.length&&active.every(r=>lookup.get([r,p,measure,''].join('|'))?.value>0)):null;
   for(const r of active){
     const rr=periods.map(p=>lookup.get([r,p,measure,''].join('|')));
     const values=rr.map(x=>!x?null:allowIndex&&indexed?(base&&x.period>=base?100*x.value/lookup.get([r,base,measure,''].join('|')).value:null):x.value);
     rr.forEach((x,i)=>{if(x)table.push({x,label:title,index:allowIndex&&indexed?values[i]:null})});
     traces.push({x:periods,y:values,name:names[r],type:'scatter',mode:'lines+markers',connectgaps:false,line:{color:colors[r]},customdata:rr.map(x=>x?fmt(x.value)+' · '+x.method+(x.denominator?' · nämnare '+fmt(x.denominator):'')+(x.reporting_count!=null?' · '+x.reporting_count+'/'+x.municipality_count+' kommuner':'')+(x.ckm?' · CKM':''):''),hovertemplate:'%{x}: %{customdata}<extra>%{fullData.name}</extra>'});
   }
   Plotly.react(id,traces,{title,xaxis:{type:'category',nticks:12},yaxis:{title:allowIndex&&indexed?'Index (gemensamt basår '+(base||'saknas')+')':unit,rangemode:'tozero'},annotations:traces.length?[]:[{text:'Inga värden för valt urval',xref:'paper',yref:'paper',x:.5,y:.5,showarrow:false}],margin:{t:65,l:75,r:30,b:65}},cfg);
 }
 plot('chart','1. Nystartade företag per år','annual','Antal',years,true);
 plot('enterprise-quarter','2. Nystartade företag per kvartal','quarter','Antal',quarters);
 plot('enterprise-rolling','3. Rullande fyra kvartal','rolling','Antal',quarters);
 plot('enterprise-pop','4. Nystartade företag per 1 000 invånare','per1000','Antal per 1 000',years);
 plot('enterprise-age','5. Nystartade företag per 1 000 invånare 16–64 år','age_rate','Antal per 1 000',years);
 const ranks=[['rank_count','Antal'],['rank_pop','Per 1 000 invånare'],['rank_age','Per 1 000 invånare 16–64 år']];
 Plotly.react('enterprise-rank',ranks.map(([m,label])=>{const rr=years.map(y=>lookup.get(['2580',y,m,''].join('|')));rr.forEach(x=>{if(x)table.push({x,label:'Ranking · '+label,index:null})});return {x:years,y:rr.map(x=>x?.value??null),name:label,type:'scatter',mode:'lines+markers',connectgaps:false,customdata:rr.map(x=>x?x.reporting_count:0),hovertemplate:'%{x}: plats %{y} av %{customdata}<extra>%{fullData.name}</extra>'}}),{title:'6. Luleås nationella kommunranking',yaxis:{title:'Placering',autorange:'reversed'},xaxis:{type:'category',nticks:12}},cfg);
 function details(id,title,pairs){
   const traces=[];
   for(const [region,measure] of pairs.filter(p=>regions.includes(p[0]))){
     const selected=rows.filter(r=>r.region===region&&r.measure===measure&&r.year>=from);
     const cats=[...new Set(selected.map(r=>r.category))].sort();
     for(const cat of cats){
       const rr=quarters.map(q=>lookup.get([region,q,measure,cat].join('|')));
       rr.forEach(x=>{if(x)table.push({x,label:title+' · '+cat,index:null})});
       traces.push({x:quarters,y:rr.map(x=>x?.value??null),type:'scatter',mode:'lines',connectgaps:false,name:names[region]+' · '+cat,visible:cats.length>8?'legendonly':true});
     }
   }
   Plotly.react(id,traces,{title,xaxis:{type:'category',nticks:12},yaxis:{title:'Antal',rangemode:'tozero'},annotations:traces.length?[]:[{text:'Välj Norrbotten eller riket',xref:'paper',yref:'paper',x:.5,y:.5,showarrow:false}],margin:{t:65,l:75,r:30,b:65}},cfg);
 }
 details('enterprise-branch','7. Branschfördelning per kvartal – välj bransch i teckenförklaringen',[['25','lan_bransch'],['00','tot_bransch']]);
 // National legal forms are available crossed with industry; aggregate only complete quarters.
 const legal=rows.filter(r=>r.measure==='national_legal');
 details('enterprise-legal','8. Juridisk form per kvartal',[['25','lan_jurform'],['00','national_legal']]);
 $('status').textContent=state?.ok?'Senast hämtat: '+state.updated.slice(0,10):state?.retained?'Tidigare data behålls – senaste hämtning misslyckades.':'Statistik ännu inte hämtad.';
 $('note').textContent='Rapportindikator: Antal nyregistrerade företag. Källstatistik: genuint nystartade företag (Tillväxtanalys/Kolada), inte liktydigt med registrering hos Bolagsverket. Års- och kvartalsserier hålls separata. Normalisering använder föregående års folkmängd. Historiska Kolada-värden behålls trots avvikelser 2010–2021. Länets årsdata saknas 2024 (Överkalix och Pajala saknas); kvartalsserien är separat. Riket årsvis direktpublicerat; kvartalsvis summerade nationella branscher inklusive ospecificerad. Länets åldersnormalisering endast med verifierad historisk nämnare till 2024 (företagsår 2025). Ranking: delade placeringar; 280 kommuner 2024, annars 290 i granskad period. Bransch och juridisk form saknar kommunnivå.';
 $('index-note').textContent=indexed?'Index tillämpas endast på årsdiagrammet.':'Originalvärden; dataluckor interpoleras inte.';
 $('index-heading').hidden=!indexed;
 $('values').innerHTML=table.sort((a,b)=>b.x.period.localeCompare(a.x.period)).map(({x,label,index})=>'<tr><td>'+esc(x.period)+'</td><td>'+esc(names[x.region]+' · '+label)+'</td><td>'+fmt(x.value)+'</td><td'+(indexed?'':' hidden')+'>'+fmt(index)+'</td><td>'+esc(x.source+' · '+x.method+(x.reporting_count!=null?' · '+x.reporting_count+'/'+x.municipality_count:''))+'</td></tr>').join('');
};