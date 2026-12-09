window.renderCitizen=function(data,code){
 const $=id=>document.getElementById(id), rows=data.series[code]||[], state=data.status?.[code], annual=state?.annual||{};
 const regions=['2580',...($('ref-county').checked?['25']:[]),...($('ref-country').checked?['00']:[])];
 const sex=$('citizen-sex').value,from=Math.max(2021,Number($('start').value)||2021),indexed=$('display-mode').value==='index';
 const labels={'2.4':'Påverka politiska beslut','2.5':'Påverka kommunal verksamhet','3.5':'Nyttja idrotts- och motionsanläggningar','3.8':'Kultur- och nöjeslivet'};
 const colors={'2580':'#005aa7','25':'#d97706','00':'#666666'},cfg={responsive:true,displaylogo:false};
 const fmt=v=>v==null?'–':v.toLocaleString('sv-SE',{maximumFractionDigits:2});
 const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const allYears=[...new Set(rows.map(r=>r.year))].sort((a,b)=>a-b),years=allYears.filter(y=>y>=from);
 const lookup=new Map(rows.map(r=>[[r.region,r.year,r.sex].join('|'),r])),get=(r,y,g)=>lookup.get([r,y,g].join('|'));
 const base=years.find(y=>regions.every(r=>get(r,y,sex)?.value>0));
 function series(r,g,idx=false){
   const rr=years.map(y=>get(r,y,g));
   return {x:years,y:rr.map(x=>!x?null:idx?(base===undefined||x.year<base?null:100*x.value/get(r,base,g).value):x.value),type:'scatter',mode:'lines+markers',name:data.regions[r]+' · '+g,line:{color:colors[r],dash:g==='män'?'dash':'solid'},connectgaps:false,error_y:{type:'data',array:rr.map(x=>x?.uncertainty??null),visible:!idx},customdata:rr.map(x=>x?fmt(x.value)+' % · ± '+fmt(x.uncertainty):''),hovertemplate:'%{x}: %{customdata}<extra>%{fullData.name}</extra>'};
 }
 function plot(id,title,traces,unit,extra={}){
   const has=traces.some(t=>t.y?.some(v=>v!=null));
   Plotly.react(id,traces,{title,xaxis:{dtick:1},yaxis:{title:unit},margin:{t:65,l:75,r:30,b:65},annotations:has?[]:[{text:'Inga värden för valt urval',xref:'paper',yref:'paper',x:.5,y:.5,showarrow:false}],...extra},cfg);
 }
 const zero=[{type:'line',xref:'paper',x0:0,x1:1,y0:0,y1:0,line:{color:'#888',dash:'dot'}}];
 plot('chart','1. '+labels[code]+' – '+sex,regions.map(r=>series(r,sex,indexed)),indexed?'Index (basår '+(base??'saknas')+')':'Andel höga betyg (%)');
 plot('citizen-gender','2. Utveckling efter kön',regions.flatMap(r=>['kvinnor','män'].map(g=>series(r,g))),'Andel (%)');
 function delta(a,b,name,color){return {x:years,y:years.map(y=>{const x=a(y),z=b(y);return x&&z?x.value-z.value:null}),type:'scatter',mode:'lines+markers',connectgaps:false,name,line:{color},hovertemplate:'%{x}: %{y:.1f} procentenheter<extra>%{fullData.name}</extra>'}}
 plot('citizen-gap','3. Könsskillnad – kvinnor minus män',regions.map(r=>delta(y=>get(r,y,'kvinnor'),y=>get(r,y,'män'),data.regions[r],colors[r])),'Procentenheter',{shapes:zero});
 plot('citizen-ref','4. Luleå minus jämförelseområde – '+sex,regions.filter(r=>r!=='2580').map(r=>delta(y=>get('2580',y,sex),y=>get(r,y,sex),'Luleå – '+data.regions[r],colors[r])),'Procentenheter',{shapes:zero});
 const latest=years.filter(y=>regions.some(r=>get(r,y,sex))).at(-1), lr=regions.map(r=>get(r,latest,sex)).filter(Boolean);
 plot('citizen-latest','5. Senaste referensår '+(latest??'–')+' – '+sex,[{type:'bar',x:lr.map(r=>data.regions[r.region]),y:lr.map(r=>r.value),marker:{color:lr.map(r=>colors[r.region])},error_y:{type:'data',array:lr.map(r=>r.uncertainty??null),visible:true},hovertemplate:'%{x}: %{y:.1f} %<extra></extra>'}],'Andel (%)',{yaxis:{title:'Andel (%)',rangemode:'tozero'}});
 function rankTrace(key){return {x:years,y:years.map(y=>annual[y]?.[key]??null),type:'scatter',mode:'lines+markers',name:'Luleå · samtliga',line:{color:colors['2580']},customdata:years.map(y=>annual[y]?annual[y].n+' deltagande · '+(annual[y].ties??'–')+' med samma värde':''),hovertemplate:'%{x}: %{y:.1f} · %{customdata}<extra></extra>'}}
 plot('citizen-rank','6. Kommunranking – samtliga', [rankTrace('rank')],'Placering (1 bäst)',{yaxis:{title:'Placering (1 bäst)',autorange:'reversed'}});
 plot('citizen-percentile','7. Percentilranking – samtliga',[rankTrace('percentile')],'Percentil',{yaxis:{title:'Percentil (100 bäst)',range:[0,100]}});
 const a=$('citizen-from'),b=$('citizen-to'),oldA=Number(a.value),oldB=Number(b.value);
 a.replaceChildren(...years.slice(0,-1).map(y=>new Option(y,y)));
 a.value=years.slice(0,-1).includes(oldA)?String(oldA):String(years[0]??'');
 const ya=Number(a.value),validB=years.filter(y=>y>ya);
 b.replaceChildren(...validB.map(y=>new Option(y,y)));b.value=validB.includes(oldB)?String(oldB):String(validB.at(-1)??'');
 const yb=Number(b.value),pairs=regions.map(r=>({r,a:get(r,ya,sex),b:get(r,yb,sex)})).filter(p=>p.a&&p.b&&yb>ya);
 plot('citizen-change','8. Förändring '+(ya||'–')+'–'+(yb||'–')+' – '+sex,[{type:'bar',x:pairs.map(p=>data.regions[p.r]),y:pairs.map(p=>p.b.value-p.a.value),marker:{color:pairs.map(p=>colors[p.r])}}],'Procentenheter',{shapes:zero});
 $('status').textContent=state?.ok?'Senast hämtat: '+state.updated.slice(0,10):state?.retained?'Tidigare data behålls – senaste hämtning misslyckades.':'Statistik ännu inte hämtad.';
 $('note').textContent='SCB '+(state?.table??'')+' · '+(state?.question_label??labels[code])+'. Andel höga betyg. Åldersavgränsning mot kommunens 18–84 år ännu inte oberoende verifierad. Metodbrott 2021: äldre data sammanfogas inte. Ranker avser deltagande kommuner, delade placeringar; percentil = 100 × (antal lägre + halva antalet övriga lika)/(antal deltagande − 1). Rankdiagram gäller samtliga oavsett könsval. SCB:s publicerade riks- och länsvärden används, inte ovägda kommunmedel. Skillnader är deskriptiva, inte signifikanstest.';
 $('index-note').textContent=indexed?'Index endast i huvuddiagrammet. Övriga diagram visar originalvärden.':'Originalvärden. Saknade punkter lämnas tomma.';
 $('index-heading').hidden=!indexed;
 $('values').innerHTML=rows.filter(r=>regions.includes(r.region)&&r.year>=from).sort((a,b)=>b.year-a.year).map(r=>'<tr><td>'+r.year+'</td><td>'+esc(data.regions[r.region]+' · '+r.sex)+'</td><td>'+fmt(r.value)+'</td><td'+(indexed?'':' hidden')+'>'+fmt(indexed&&r.sex===sex&&base!==undefined&&r.year>=base?100*r.value/get(r.region,base,sex).value:null)+'</td><td>'+esc(r.source+' · osäkerhet ± '+fmt(r.uncertainty))+'</td></tr>').join('');
};