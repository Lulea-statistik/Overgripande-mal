window.renderPublicHealth=function(data,code){
 const $=id=>document.getElementById(id), measure=code==='3.6'?$('health-measure').value:'main';
 const rows=(data.series[code]||[]).filter(r=>r.measure===measure), state=data.status?.[code];
 const regions=['2580',...($('ref-county').checked?['25']:[]),...($('ref-country').checked?['00']:[])];
 const sex=$('health-sex').value, from=Math.max(2010,Number($('start').value)||2010), indexed=$('display-mode').value==='index';
 const labels={'1.1':'Självskattad god hälsa','1.9':'Gott psykiskt välbefinnande','2.3':'Avsaknad av tillit','3.4':'Fysisk aktivitet minst 150 min/vecka','3.6':measure==='main'?'Fetma (BMI ≥ 30)':'Övervikt inklusive fetma (BMI ≥ 25)'};
 const colors={'2580':'#005aa7','25':'#d97706','00':'#666666'}, cfg={responsive:true,displaylogo:false};
 const fmt=v=>v==null?'–':v.toLocaleString('sv-SE',{maximumFractionDigits:2});
 const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const years=Array.from({length:Math.max(0,Math.max(from,...rows.map(r=>r.year))-from+1)},(_,i)=>from+i);
 const lookup=new Map(rows.map(r=>[[r.region,r.year,r.sex].join('|'),r]));
 const get=(r,y,g)=>lookup.get([r,y,g].join('|'));
 const axis={dtick:2}, base=years.find(y=>regions.every(r=>get(r,y,sex)?.value>0));
 function tracesFor(r,g,index=false){
   const rr=years.map(y=>get(r,y,g)), vals=rr.map(x=>!x?null:index?(base===undefined||x.year<base?null:100*x.value/get(r,base,g).value):x.value);
   return {x:years,y:vals,type:'scatter',mode:'lines+markers',name:data.regions[r]+' · '+g,line:{color:colors[r],dash:g==='män'?'dash':'solid'},connectgaps:false,error_y:{type:'data',array:rr.map(x=>x?.uncertainty??null),visible:!index},customdata:rr.map(x=>x?x.period+' · '+fmt(x.value)+' % · osäkerhet ± '+fmt(x.uncertainty):''),hovertemplate:'%{customdata}<extra>%{fullData.name}</extra>'};
 }
 function plot(id,title,traces,unit,zero=false){
   Plotly.react(id,traces,{title,xaxis:axis,yaxis:{title:unit},shapes:zero?[{type:'line',xref:'paper',x0:0,x1:1,y0:0,y1:0,line:{color:'#888',dash:'dot'}}]:[],margin:{t:65,l:75,r:30,b:55},annotations:traces.length?[]:[{text:'Inga värden för valt urval',xref:'paper',yref:'paper',x:.5,y:.5,showarrow:false}]},cfg);
 }
 plot('chart','1. '+labels[code]+' – '+sex,regions.map(r=>tracesFor(r,sex,indexed)),indexed?'Index (gemensamt basår '+(base??'saknas')+')':'Andel (%)');
 plot('health-gender','2. Utveckling efter kön',regions.flatMap(r=>['kvinnor','män'].map(g=>tracesFor(r,g))),'Andel (%)');
 function delta(r,a,b,name,color){
   const pairs=years.map(y=>[a(y),b(y)]);
   return {x:years,y:pairs.map(([x,z])=>x&&z?x.value-z.value:null),type:'scatter',mode:'lines+markers',connectgaps:false,name,line:{color},customdata:pairs.map(([x,z])=>x&&z?x.period+' / '+z.period:''),hovertemplate:'%{x}: %{y:.1f} procentenheter · %{customdata}<extra>%{fullData.name}</extra>'};
 }
 plot('health-gap','3. Könsskillnad – kvinnor minus män',regions.map(r=>delta(r,y=>get(r,y,'kvinnor'),y=>get(r,y,'män'),data.regions[r],colors[r])),'Procentenheter',true);
 plot('health-ref','4. Luleå minus jämförelseområde – '+sex,regions.filter(r=>r!=='2580').map(r=>delta(r,y=>get('2580',y,sex),y=>get(r,y,sex),'Luleå – '+data.regions[r],colors[r])),'Procentenheter',true);
 const latest=years.filter(y=>regions.some(r=>get(r,y,sex))).at(-1);
 const latestRows=regions.map(r=>get(r,latest,sex)).filter(Boolean);
 Plotly.react('health-uncertainty',[{type:'bar',x:latestRows.map(r=>data.regions[r.region]),y:latestRows.map(r=>r.value),marker:{color:latestRows.map(r=>colors[r.region])},error_y:{type:'data',array:latestRows.map(r=>r.uncertainty??null),visible:true},customdata:latestRows.map(r=>r.period+' · ± '+fmt(r.uncertainty)),hovertemplate:'%{x}: %{y:.1f} % · %{customdata}<extra></extra>'}],{title:'5. Senaste referensår '+(latest??'–')+' – publicerade osäkerhetstal',yaxis:{title:'Andel (%)',rangemode:'tozero'}},cfg);
 $('status').textContent=state?.ok?'Senast hämtat: '+state.updated.slice(0,10):state?.retained?'Tidigare data behålls – senaste hämtning misslyckades.':'Statistik ännu inte hämtad.';
 $('note').textContent='Folkhälsomyndigheten via Kolada. Luleå och Norrbotten: överlappande fyraårsmedel enligt metadata, inte oberoende årsobservationer. Riket visas som referensår; exakt periodisering ej oberoende verifierad. Osäkerhetstal kopplas endast till samma nyckeltal, geografi, kön och referensår. Skillnader är deskriptiva, inte signifikanstest. Ålder 16–84 enligt huvudmåttens metadata; eventuell ändring i undersökningens urval måste beaktas.'+(code==='3.6'?' Rapportens BMI >30 skiljer sig från källans BMI ≥30. Övervikt inklusive fetma är separat mått (BMI ≥25), 16 år och äldre efter 2020; metodbrott.':'');
 $('index-note').textContent=indexed?'Index endast i huvuddiagrammet; osäkerhetstal visas i originalenheter i övriga diagram.':'Originalvärden. Saknade punkter och osäkerhetstal lämnas tomma.';
 $('index-heading').hidden=!indexed;
 $('values').innerHTML=rows.filter(r=>regions.includes(r.region)&&r.year>=from).sort((a,b)=>b.year-a.year).map(r=>'<tr><td>'+esc(r.period)+'</td><td>'+esc(data.regions[r.region]+' · '+r.sex)+'</td><td>'+fmt(r.value)+'</td><td'+(indexed?'':' hidden')+'>'+fmt(indexed&&r.sex===sex&&base!==undefined&&r.year>=base?100*r.value/get(r.region,base,sex).value:null)+'</td><td>'+esc(r.source+' · '+r.age+' · osäkerhet ± '+fmt(r.uncertainty))+'</td></tr>').join('');
};