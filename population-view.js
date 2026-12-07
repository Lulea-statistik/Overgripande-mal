(async()=>{
  const $=id=>document.getElementById(id);
  let data;
  try {
    const response=await fetch('population-series.json',{cache:'no-cache'});
    if(!response.ok) throw Error('HTTP '+response.status);
    data=await response.json();
  } catch(e) {
    $('status').textContent='Statistikfilen är ännu inte tillgänglig. Kör SCB-pilotens GitHub Action efter merge.';
    return;
  }
  const labels={'6.1':'Trygghetsindex','5.8':'Antal laddpunkter för elbilar','5.7':'Koldioxidekvivalenter från transporter per invånare','5.6':'Installerad effekt solceller','5.5':'Andel fossiloberoende personbilar','5.3':'Total energianvändning per invånare','5.2':'Energianvändning för värme och el i bostaden per kvadratmeter','4.7':'Boendes medelavstånd till skyddad natur','4.3':'Andel av kommunens areal som är skyddad natur','2.6':'Andel kvinnor på kommunala ordförandeposter','2.1':'Valdeltagande i kommunfullmäktigeval','1.5':'Andel barn och unga 0–19 år i hushåll med låg ekonomisk standard','1.3':'Medellivslängd vid födseln','6.6':'Bostäder per 1 000 invånare','6.7':'Färdigställda lägenheter i nybyggda hus','8.4':'Antal invånare','8.5':'Utflyttningar','8.7':'Demografisk försörjningskvot'};
  const colors={'2580':'#005aa7','25':'#d97706','00':'#666666'};
  const fmt=(v,c)=>v.toLocaleString('sv-SE',{maximumFractionDigits:(c==='6.1'||c==='5.7'||c==='5.6')?2:c==='5.5'?1:c==='5.3'?1:c==='4.7'?1:c==='4.3'?1:c==='2.6'?1:c==='2.1'?2:c==='8.7'?3:c==='6.6'||c==='1.3'||c==='1.5'?1:0});
  const fmtIndex=v=>v.toLocaleString('sv-SE',{minimumFractionDigits:1,maximumFractionDigits:1});
  const preferences={'6.1':'original','5.8':'original','5.7':'original','5.6':'original','5.5':'original','5.3':'original','5.2':'original','4.7':'original','4.3':'original','2.6':'original','2.1':'original','1.5':'original','1.3':'original','6.6':'original','6.7':'original','8.4':'index','8.5':'index','8.7':'original'};
  function render(){
    const c=$('measure').value;
    const life=c==='1.3';
    const solar=c==='5.6';
    const solarMeasure=$('solar').value;
    $('solar-label').hidden=!solar;
    const energy=c==='5.3';
    const energyMeasure=$('energy').value;
    $('energy-label').hidden=!energy;
    const housingEnergy=c==='5.2';
    const safety=c==='6.1';
    const localOnly=housingEnergy||safety||c==='5.8';
    $('ref-county').disabled=localOnly;
    const distance=c==='4.7';
    const distanceMeasure=$('distance').value;
    $('distance-label').hidden=!distance;
    const distanceTitle=$('distance').selectedOptions[0].textContent;
    const election=c==='2.1';
    const chairs=c==='2.6';
    const quadrennial=election||chairs;
    $('sex-label').hidden=!life;
    const from=Math.max(2010,Math.trunc(Number($('start').value)||2010));
    const indexed=$('display-mode').value==='index';
    const per1000=c==='6.7'&&$('display-mode').value==='per1000';
    $('display-mode').querySelector('[value="per1000"]').hidden=c!=='6.7';
    const population=new Map((data.series['8.4']||[]).map(r=>[r.region+':'+r.year,r.value]));
    const rate=r=>{const p=population.get(r.region+':'+r.year);return p>0?1000*r.value/p:null};
    const regions=['2580',...(!localOnly&&$('ref-county').checked?['25']:[]),...(!localOnly&&c!=='8.5'&&$('ref-country').checked?['00']:[])];
    const rows=(data.series[c]||[]).filter(r=>(life?r.period_start>=from&&r.sex===$('sex').value:r.year>=from)&&(!solar||r.measure===solarMeasure)&&(!energy||r.measure===energyMeasure)&&(!distance||r.measure===distanceMeasure)&&regions.includes(r.region)&&Number.isFinite(r.value));
    const years=[...new Set(rows.map(r=>r.year))].sort((a,b)=>a-b);
    const lookup=new Map(rows.map(r=>[r.region+':'+r.year,r]));
    const active=regions.filter(r=>rows.some(x=>x.region===r));
    const missing=regions.filter(r=>!active.includes(r));
    const base= indexed&&active.length ? years.find(y=>active.every(r=>lookup.get(r+':'+y)?.value>0)) : undefined;
    const indexOf=r=>base===undefined||r.year<base?null:100*r.value/lookup.get(r.region+':'+base).value;
    $('country-label').hidden=c==='8.5'||localOnly;
    $('ref-country').disabled=c==='8.5'||localOnly;
    const state=data.status?.[c];
    $('status').textContent=state?.ok===false?(state.retained?'Tidigare data behålls – senaste hämtning misslyckades.':'Statistik saknas – hämtningen misslyckades.'):'Senast hämtat: '+(state?.updated||data.updated).slice(0,10);
    if(localOnly&&state?.mode==='manual_snapshot') $('status').textContent='Källuttag '+state.updated+' · manuellt dokumenterad serie, ej automatiskt uppdaterad.';
    if(!state) $('status').textContent='Statistik ännu inte hämtad.';
    if(missing.length) $('status').textContent+=' | Saknar data för valt intervall: '+missing.map(r=>data.regions[r]).join(', ');
    $('note').textContent=safety?'Kommunens och Polisens generella problemindex (0–6), lägre är bättre. Historiken är omräknad enligt analysmodellen införd 2023; äldre rapportdiagram använde tidigare modell. Endast undersökningsår, inga interpolerade värden. Resultatet 2025 är 1,05 enligt kommunens publicerade rapport; ändrat områdesurval kan påverka jämförbarhet. Manuellt källuttag; läns- och riksvärden ej verifierade.':c==='5.8'?'Energimyndigheten via Luleå kommuns målwebb, publicerad 8 juli 2026. Offentligt tillgängliga laddpunkter oavsett ägare, inte laddstationer. Registertäckning och kvalitetsförändringar kan påverka utvecklingen. Manuellt verifierat källuttag 2023–2025; jämförbara läns- och riksvärden saknas i källtabellen.':c==='5.7'?'Kolada N85073, Nationella emissionsdatabasen och SCB. Geografiska utsläpp från transporter, ton CO₂e per invånare; inte konsumtionsbaserade utsläpp. Genomfartstrafik ingår. Historiska värden kan revideras vid ny publicering. Uppgifter saknas 2011–2014.':solar?'Energimyndigheten via Kolada N45970–N45977: nätanslutna solcellsanläggningar. Publicerade totaler används separat från effektklasserna; avrundning kan ge små skillnader. Rapportens källa är Luleå Energi AB; kontroll mot 9,8 MW år 2024. W per invånare beräknas från folkmängd 31 december. CKM gäller befolkningsnämnaren från 2025. Saknade värden ersätts inte.':c==='5.5'?'Miljöfordon Sverige via Kolada. Personbilar i hela geografiska området som kan köras med förnybara drivmedel, inklusive HVO100-godkända bilar och laddhybrider. Faktisk bränsleanvändning mäts inte. Jämförbar serie från 2020. Länsvärde saknas tills viktat underlag verifierats. Kommunorganisationens personbilar redovisas separat i rapporten.':energy?'SCB TAB3654, slutlig energianvändning dividerad med folkmängden 31 december. Huvudmåttet omfattar alla sektorer. Kompletterande mått subtraherar industri och byggverksamhet endast när båda källvärden finns. Sekretessmarkerade uppgifter lämnas tomma.':housingEnergy?'Luleå kommuns målwebb: småhus i stadsdelarna i stadsbygden, fjärrvärme och el inklusive hushållsel. Avser inte hela kommunens bostadsbestånd. Län och rike saknar jämförbar serie. Källvärden 2019–2022, ingen automatisk uppdatering.':distance?'SCB TAB4422. Medelavstånd är rapportens huvudindikator; zonandelar är kompletterande. Från 2018 ingår även biotopskyddsområden och Kungliga nationalstadsparken. Metodbrottet påverkar jämförbarheten. Saknade värden ersätts inte.':c==='4.3'?'SCB TAB6828: nationalparker, naturreservat, naturvårdsområden och biotopskyddsområden utan överlapp. Andel av total areal inklusive vatten. Från 2023 ändrat arealunderlag (Topografi 10). Natura 2000 ingår inte som separat skyddsform.':chairs?'Källa: Kolada N05816 (SCB). Ordförandeposter i kommunstyrelse, nämnder och beredningar direkt under fullmäktige. Endast valår visas; upprepade årsdata utelämnas. Rapporttexten anger 58 % för Luleå 2022 och kommunens webbsida 60 %. Norrbotten utelämnas tills antal ordförandeposter finns för viktning.':election?'Andel röstberättigade som röstat i kommunfullmäktigeval. Norrbotten och riket avser kommunval, inte region- eller riksdagsval. Endast ordinarie valår visas.':c==='1.5'?'Andel personer 0–19 år med ekonomisk standard under 60 procent av rikets median. Statistik från 2011.':life?'SCB TAB4394: överlappande femårsperioder. Från år avser periodens första år. Perioder är inte oberoende årsobservationer.':c==='8.7'?'Kvot: (0–19 år + 65 år och äldre) / 20–64 år. SCB:s officiella kvot dividerad med 100 för Luleå och riket. Norrbotten beräknas från SCB:s åldersstatistik och kontrolljämförs.':c==='8.5'?'SCB:s samtliga utflyttningar inklusive utvandringar enligt regionens avgränsning. Riket utelämnas eftersom inrikes flyttningar inte är jämförbara på riksnivå. Rapportdefinitionen återstår att kontrollera.':c==='6.6'?'Bostadsbestånd inklusive specialbostäder och övriga hus dividerat med folkmängden den 31 december, multiplicerat med 1 000. Serien börjar 2013. CKM gäller befolkningsnämnaren från 2025.':c==='6.7'?'Färdigställda lägenheter i nybyggda hus (SCB). Kompletterande mått per 1 000 invånare använder folkmängden 31 december.':'Folkmängd 31 december.';
    $('index-note').textContent=indexed?(base===undefined?'Index kan inte beräknas: gemensamt år med positiva basvärden saknas.':'Gemensamt basår för visade serier: '+base+' = 100. Basåret kan ändras med års- och områdesval. Värden före basåret visas endast som originalvärden i tabellen.'):per1000?'Antal färdigställda lägenheter per 1 000 invånare.':'Originalvärden, utan indexering.';
    const plotYears=safety?years:quadrennial?(years.length?Array.from({length:1+(years[years.length-1]-years[0])/4},(_,i)=>years[0]+4*i):[]):years.length?Array.from({length:years[years.length-1]-years[0]+1},(_,i)=>years[0]+i):[];
    const traces=active.map(r=>{
      const a=plotYears.map(y=>lookup.get(r+':'+y));
      return {x:life?plotYears.map(y=>`${y-4}–${y}`):plotYears,y:a.map(x=>!x?null:indexed?indexOf(x):per1000?rate(x):x.value),name:data.regions[r],type:(quadrennial||safety)?'bar':'scatter',mode:'lines+markers',connectgaps:false,line:{color:colors[r]},marker:{color:colors[r]},customdata:a.map(x=>x?fmt(x.value,c):''),hovertemplate:per1000?'%{x}: %{customdata} lägenheter (%{y:.2f} per 1 000 invånare)<extra>%{fullData.name}</extra>':indexed?'%{x}: %{customdata} (index %{y:.1f})<extra>%{fullData.name}</extra>':'%{x}: %{customdata}<extra>%{fullData.name}</extra>'};
    });
    const shapes=[];
    if(distance&&plotYears[0]<2018&&plotYears[plotYears.length-1]>=2018)shapes.push({type:'line',x0:2018,x1:2018,y0:0,y1:1,yref:'paper',line:{dash:'dash',color:'#777'}});
    if((!solar||solarMeasure==='per_capita')&&c!=='5.5'&&c!=='5.7'&&c!=='5.8'&&!safety&&!energy&&!localOnly&&!distance&&!life&&!quadrennial&&c!=='4.3'&&c!=='1.5'&&c!=='6.7'&&plotYears.length&&plotYears[0]<=2025&&plotYears[plotYears.length-1]>=2025)shapes.push({type:'line',x0:2025,x1:2025,y0:0,y1:1,yref:'paper',line:{dash:'dot',color:'#777'}});
    if(indexed&&base!==undefined)shapes.push({type:'line',xref:'paper',x0:0,x1:1,y0:100,y1:100,line:{dash:'dot',color:'#999'}});
    Plotly.react('chart',traces,{title:solar?$('solar').selectedOptions[0].textContent:energy?$('energy').selectedOptions[0].textContent:distance?distanceTitle:labels[c],barmode:'group',xaxis:life?{type:'category',title:'Femårsperiod'}:safety?{tickmode:'array',tickvals:plotYears,title:'Undersökningsår'}:quadrennial?{tickmode:'array',tickvals:plotYears,title:'Valår'}:{dtick:1},yaxis:{title:indexed?(base===undefined?'Index':'Index ('+base+' = 100)'):safety?'Problemindex (0–6)':c==='5.8'?'Antal laddpunkter':c==='5.7'?'Ton CO₂e per invånare':solar?(solarMeasure.startsWith('mw')?'MW':solarMeasure==='per_capita'?'W per invånare':'Antal anläggningar'):energy?'MWh per invånare':housingEnergy?'kWh/m²':distance?(distanceMeasure==='mean'?'Medelavstånd (km)':'Andel (%)'):per1000?'Lägenheter per 1 000 invånare':c==='6.6'?'Bostäder per 1 000 invånare':c==='6.7'?'Antal lägenheter':c==='8.7'?'Försörjningskvot':life?'År':(c==='5.5'||c==='1.5'||c==='4.3'||quadrennial)?'Andel (%)':'Antal personer'},shapes,margin:{t:50,b:50,l:75,r:75}},{responsive:true,displaylogo:false});
    $('index-heading').hidden=!indexed;
    $('values').innerHTML=rows.sort((a,b)=>b.year-a.year).map(r=>'<tr><td>'+(life?r.period:r.year)+'</td><td>'+data.regions[r.region]+'</td><td>'+fmt(r.value,c)+'</td><td'+(indexed?'':' hidden')+'>'+(indexed&&indexOf(r)!==null?fmtIndex(indexOf(r)):'–')+'</td><td>'+((r.method==='energy_per_capita'?'MWh: '+fmt(r.energy_mwh,'8.4')+' / invånare: '+fmt(r.population,'8.4')+' · ':r.method==='housing_per_1000'?'Bostäder: '+fmt(r.housing_count,'6.7')+' / invånare: '+fmt(r.population,'8.4')+' · ':r.method==='calculated_age_groups'?'Beräknad från åldersdata · ':'')+(solar?r.source+(r.ckm?' · CKM-nämnare':''):(safety||c==='5.5'||c==='5.7'||c==='5.8')?r.source:housingEnergy?'Luleå kommuns målwebb (manuellt källuttag)':life?'SCB femårsperiod':chairs?'Kolada N05816 (SCB)':election?(r.method==='weighted_election_turnout'?'Viktad länsandel: '+r.votes.toLocaleString('sv-SE')+' / '+r.eligible.toLocaleString('sv-SE'):'SCB valstatistik'):r.ckm===null?'SCB årsstatistik':r.ckm?'CKM':'Före CKM'))+'</td></tr>').join('');
  }
  $('measure').onchange=()=>{if($('measure').value==='5.6')$('solar').value='mw';if($('measure').value==='5.3')$('energy').value='total';if($('measure').value==='4.7')$('distance').value='mean';$('display-mode').value=preferences[$('measure').value];render()};
  $('display-mode').onchange=()=>{preferences[$('measure').value]=$('display-mode').value;render()};
  for(const id of ['ref-county','ref-country','start','sex','distance','energy','solar'])$(id).onchange=render;
  $('focus').onclick=()=>{const chart=$('chart');if(document.fullscreenElement)document.exitFullscreen();else chart.requestFullscreen?.()};
  render();
})();
