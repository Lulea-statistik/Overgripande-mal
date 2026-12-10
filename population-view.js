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
  const labels={'2.4':'Påverka politiska beslut','2.5':'Påverka kommunal verksamhet','3.5':'Nyttja idrotts- och motionsanläggningar','3.8':'Kultur- och nöjesliv','1.1':'Självskattad hälsa','1.9':'Psykiskt välbefinnande','2.3':'Avsaknad av tillit','3.4':'Fysisk aktivitet','3.6':'Fetma','8.3':'Antal nyregistrerade företag – källmått nystartade företag','8.2':'Företagares bedömning av service i myndighetsutövning','7.9':'Andel jordbruksmark som brukas med ekologiska metoder','7.8':'Cykelvägssträcka per invånare','7.7':'Körd sträcka med personbil per invånare','7.6':'Andel invånare med hållplats inom 500 meter','7.3':'Insamlat kommunalt avfall per justerat invånarantal','6.9':'Andel invånare med dagligvarubutik inom 2 km','6.8':'Planberedskap för nya bostäder per 1 000 invånare','6.4':'Andel vuxna som rekommenderar andra att flytta till kommunen','6.3':'Anmälda våldsbrott per 100 000 invånare','6.2':'Andel 16–84 år som ibland eller ofta avstår från att gå ut på grund av rädsla','6.1':'Trygghetsindex','5.8':'Antal laddpunkter för elbilar','5.7':'Koldioxidekvivalenter från transporter per invånare','5.6':'Installerad effekt solceller','5.5':'Andel fossiloberoende personbilar','5.3':'Total energianvändning per invånare','5.2':'Energianvändning för värme och el i bostaden per kvadratmeter','4.7':'Boendes medelavstånd till skyddad natur','4.3':'Andel av kommunens areal som är skyddad natur','2.6':'Andel kvinnor på kommunala ordförandeposter','2.1':'Valdeltagande i kommunfullmäktigeval','1.5':'Andel barn och unga 0–19 år i hushåll med låg ekonomisk standard','1.3':'Medellivslängd vid födseln','6.6':'Bostäder per 1 000 invånare','6.7':'Färdigställda lägenheter i nybyggda hus','8.4':'Antal invånare','8.5':'Utflyttningar','8.7':'Demografisk försörjningskvot'};
  const colors={'2580':'#005aa7','25':'#d97706','00':'#666666'};
  const fmt=(v,c)=>v.toLocaleString('sv-SE',{maximumFractionDigits:(c==='6.1'||c==='5.7'||c==='5.6')?2:(c==='6.9'||c==='6.8'||c==='6.4'||c==='6.2'||c==='5.5')?1:c==='5.3'?1:c==='4.7'?1:c==='4.3'?1:c==='2.6'?1:c==='2.1'?2:c==='8.7'?3:c==='6.6'||c==='1.3'||c==='1.5'?1:0});
  const fmtIndex=v=>v.toLocaleString('sv-SE',{minimumFractionDigits:1,maximumFractionDigits:1});
  const preferences={'9.1':'original','9.2':'original','9.9':'original','2.4':'original','2.5':'original','3.5':'original','3.8':'original','1.1':'original','1.9':'original','2.3':'original','3.4':'original','3.6':'original','8.3':'original','8.2':'original','7.9':'original','7.8':'original','7.7':'original','7.6':'original','7.3':'original','6.9':'original','6.8':'original','6.4':'original','6.3':'original','6.2':'original','6.1':'original','5.8':'original','5.7':'original','5.6':'original','5.5':'original','5.3':'original','5.2':'original','4.7':'original','4.3':'original','2.6':'original','2.1':'original','1.5':'original','1.3':'original','6.6':'original','6.7':'original','8.4':'index','8.5':'index','8.7':'original'};
  function render(){
    const c=$('measure').value;
    $('nki-filters').hidden=c!=='8.2';
    $('nki-charts').hidden=c!=='8.2';
    $('enterprise-charts').hidden=c!=='8.3';
    const health=['1.1','1.9','2.3','3.4','3.6'].includes(c);
    $('health-filters').hidden=!health;
    $('health-charts').hidden=!health;
    $('health-measure-label').hidden=c!=='3.6';
    const citizen=['2.4','2.5','3.5','3.8'].includes(c);
    $('citizen-filters').hidden=!citizen;
    $('citizen-charts').hidden=!citizen;
    const labour=['9.1','9.2','9.9'].includes(c);
    $('labour-charts').hidden=!labour;
    if(labour){
      for(const id of ['organic-filters','cycle-filters','transit-filters','fear-sex-label','solar-label','energy-label','distance-label','sex-label','cycle-composition-section','waste-coverage-section'])$(id).hidden=true;
      $('ref-county').disabled=false;$('ref-country').disabled=false;$('country-label').hidden=false;
      $('start').min=c==='9.1'?2004:c==='9.2'?2000:2023;
      $('display-mode').querySelector('[value="per1000"]').hidden=true;
      if($('display-mode').value==='per1000')$('display-mode').value='original';
      window.renderLabour(data,c);return;
    }
    if(citizen){
      for(const id of ['organic-filters','cycle-filters','transit-filters','fear-sex-label','solar-label','energy-label','distance-label','sex-label','cycle-composition-section','waste-coverage-section'])$(id).hidden=true;
      $('ref-county').disabled=false;$('ref-country').disabled=false;$('country-label').hidden=false;
      $('start').min=2021;
      $('display-mode').querySelector('[value="per1000"]').hidden=true;
      if($('display-mode').value==='per1000')$('display-mode').value='original';
      window.renderCitizen(data,c);return;
    }
    if(health){
      for(const id of ['organic-filters','cycle-filters','transit-filters','fear-sex-label','solar-label','energy-label','distance-label','sex-label','cycle-composition-section','waste-coverage-section'])$(id).hidden=true;
      $('ref-county').disabled=false;$('ref-country').disabled=false;$('country-label').hidden=false;
      $('start').min=2010;
      $('display-mode').querySelector('[value="per1000"]').hidden=true;
      if($('display-mode').value==='per1000')$('display-mode').value='original';
      window.renderPublicHealth(data,c);return;
    }
    if(c==='8.3'){
      for(const id of ['organic-filters','cycle-filters','transit-filters','fear-sex-label','solar-label','energy-label','distance-label','sex-label','cycle-composition-section','waste-coverage-section'])$(id).hidden=true;
      $('ref-county').disabled=false;$('ref-country').disabled=false;$('country-label').hidden=false;
      $('start').min=2010;
      $('display-mode').querySelector('[value="per1000"]').hidden=true;
      if($('display-mode').value==='per1000')$('display-mode').value='original';
      window.renderEnterprises(data);return;
    }
    if(c==='8.2'){
      for(const id of ['organic-filters','cycle-filters','transit-filters','fear-sex-label','solar-label','energy-label','distance-label','sex-label','cycle-composition-section','waste-coverage-section'])$(id).hidden=true;
      $('ref-county').disabled=false;$('ref-country').disabled=false;$('country-label').hidden=false;
      $('start').min=2010;
      $('display-mode').querySelector('[value="per1000"]').hidden=true;
      if($('display-mode').value==='per1000')$('display-mode').value='original';
      window.renderNki(data);return;
    }
    const life=c==='1.3';
    const plan=c==='6.8';
    const grocery=c==='6.9';
    const waste=c==='7.3';
    const transit=c==='7.6';
    const driving=c==='7.7';
    const cycle=c==='7.8';
    const organic=c==='7.9';
    $('organic-filters').hidden=!organic;
    const om=$('organic-measure').value, ol=$('organic-land').value, os=$('organic-conversion').value;
    const organicTitle=(om==='share'?'Andel':'Areal')+' ekologisk '+$('organic-land').selectedOptions[0].textContent.toLowerCase()+' – '+$('organic-conversion').selectedOptions[0].textContent.toLowerCase();
    const organicInfo=r=>(r.method==='calculated_share'?' · '+r.numerator.toLocaleString('sv-SE')+' / '+r.denominator.toLocaleString('sv-SE')+' ha':'')+(r.quality_flag==='denominator_discrepancy'?' · Avvikelse mot egen beräkning: '+r.calculated_share.toLocaleString('sv-SE',{maximumFractionDigits:2})+' %; publicerad andel används':'');
    $('cycle-filters').hidden=!cycle;
    const cm=$('cycle-measure').value, co=$('cycle-owner').value;
    const cycleTitle='Cykelvägssträcka – '+$('cycle-owner').selectedOptions[0].textContent+' – '+(cm==='ratio'?'meter per invånare':'kilometer');
    $('transit-filters').hidden=!transit;
    const tm=$('transit-measure').value, td=$('transit-distance').value, tu=$('transit-urban').value, ts=$('transit-sex').value;
    const transitTitle=(tm==='share'?'Andel':'Antal')+' invånare med hållplats inom '+Number(td).toLocaleString('sv-SE')+' meter – '+$('transit-urban').selectedOptions[0].textContent+', '+$('transit-sex').selectedOptions[0].textContent;
    const formatValue=v=>organic?v.toLocaleString('sv-SE',{maximumFractionDigits:om==='share'?2:0}):cycle?v.toLocaleString('sv-SE',{maximumFractionDigits:2}):transit?v.toLocaleString('sv-SE',{maximumFractionDigits:tm==='share'?1:0}):driving?v.toLocaleString('sv-SE',{maximumFractionDigits:1}):fmt(v,c);
    const wasteInfo=r=>r.region==='2580'?'':' · '+r.reporting_count+' av '+r.municipality_count+' kommuner'+(r.quality_flag==='low_coverage'?' · Låg täckning (<80 %)':'');
    const regionName=r=>data.regions[r]+(((plan||waste)&&r!=='2580'||driving&&r==='25')?' (ovägt kommunmedel)':'');
    const planInfo=r=>(r.reporting_count!=null?' · '+r.reporting_count+' av '+r.municipality_count+' kommuner':'')+(r.quality_flag==='questioned_2023'?' · Ifrågasatt källvärde':r.quality_flag==='includes_questioned_2023'?' · Inkluderar ifrågasatt Luleåvärde':'');
    const fear=c==='6.2';
    const recommendation=c==='6.4';
    const survey=fear||recommendation;
    $('fear-sex-label').hidden=!fear;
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
    $('start').min=cycle?'2017':driving?'1999':'2010';
    if(cycle&&Number($('start').value)<2017)$('start').value=2017;
    const from=Math.max(cycle?2017:driving?1999:2010,Math.trunc(Number($('start').value)||2010));
    const indexed=$('display-mode').value==='index';
    const per1000=c==='6.7'&&$('display-mode').value==='per1000';
    $('display-mode').querySelector('[value="per1000"]').hidden=c!=='6.7';
    const population=new Map((data.series['8.4']||[]).map(r=>[r.region+':'+r.year,r.value]));
    const rate=r=>{const p=population.get(r.region+':'+r.year);return p>0?1000*r.value/p:null};
    const regions=['2580',...(!localOnly&&$('ref-county').checked?['25']:[]),...(!localOnly&&c!=='8.5'&&$('ref-country').checked?['00']:[])];
    const rows=(data.series[c]||[]).filter(r=>(life?r.period_start>=from&&r.sex===$('sex').value:r.year>=from)&&(!organic||(r.measure===om&&r.land===ol&&r.conversion===os))&&(!cycle||(r.year<=2025&&r.measure===cm&&r.owner===co))&&(!transit||(r.measure===tm&&r.distance===td&&r.urban===tu&&r.sex===ts))&&(!fear||r.sex===$('fear-sex').value)&&(!solar||r.measure===solarMeasure)&&(!energy||r.measure===energyMeasure)&&(!distance||r.measure===distanceMeasure)&&regions.includes(r.region)&&Number.isFinite(r.value));
    const years=[...new Set(rows.map(r=>r.year))].sort((a,b)=>a-b);
    const lookup=new Map(rows.map(r=>[r.region+':'+r.year,r]));
    const active=regions.filter(r=>rows.some(x=>x.region===r));
    const missing=regions.filter(r=>!active.includes(r));
    const base= indexed&&active.length ? years.find(y=>active.every(r=>lookup.get(r+':'+y)?.value>0&&(!plan||!lookup.get(r+':'+y)?.quality_flag))) : undefined;
    const modelBases=Object.fromEntries(['old','new'].map(m=>[m,years.find(y=>active.every(r=>lookup.get(r+':'+y)?.model===m&&lookup.get(r+':'+y)?.value>0))]));
    const indexOf=r=>driving?(modelBases[r.model]===undefined||r.year<modelBases[r.model]?null:100*r.value/lookup.get(r.region+':'+modelBases[r.model]).value):base===undefined||r.year<base||(plan&&r.quality_flag)?null:100*r.value/lookup.get(r.region+':'+base).value;
    $('country-label').hidden=c==='8.5'||localOnly;
    $('ref-country').disabled=c==='8.5'||localOnly;
    const state=data.status?.[c];
    $('status').textContent=state?.ok===false?(state.retained?'Tidigare data behålls – senaste hämtning misslyckades.':'Statistik saknas – hämtningen misslyckades.'):'Senast hämtat: '+(state?.updated||data.updated).slice(0,10);
    if(localOnly&&state?.mode==='manual_snapshot') $('status').textContent='Källuttag '+state.updated+' · manuellt dokumenterad serie, ej automatiskt uppdaterad.';
    if(!state) $('status').textContent='Statistik ännu inte hämtad.';
    if(missing.length) $('status').textContent+=' | Saknar data för valt intervall: '+missing.map(r=>data.regions[r]).join(', ');
    $('note').textContent=organic?'Jordbruksverket: JO0104C3 (kommun), JO0104C06 (län och rike), JO0104B2/B7 (kommunens totala åker- och betesareal). Huvudindikator: helt omställd jordbruksmark, stöds av Luleås avrundade 9 % 2025. Kommunens andelar beräknas, länets och rikets andelar hämtas direkt. Norrbottens betesmark 2024 har två avvikelser mellan publicerade och beräknade andelar; öppna symboler markerar dessa. Saknade värden ersätts inte; avrundning kan påverka summeringar.':cycle?'Kolada/NVDB och SCB. Endast 2017–2025; tidigare år uteslutna på grund av misstänkt registreringsbrott. Luleå och riket: publicerade värden. Norrbotten: summan av samtliga 14 kommuners längder, dividerad med SCB:s länsbefolkning för meter/invånare. Länskvoter saknas när absoluta längder är ofullständiga. CKM gäller den beräknade länskvotens nämnare från 2025. Registrerad längd är inte samma sak som nybyggnation.':driving?'Kolada U07917 (Trafikanalys) till och med 2024; N07934 (Länsstyrelserna) från 2025, ny beräkningsmodell. Ingen jämförbar överlappning. Registrerade personbilars körsträcka per invånare, inklusive företagsbilar, inte trafikarbete inom området. Norrbotten är ovägt medel av 14 kommuner; riket är direktpublicerat. Luckor lämnas tomma.':transit?'SCB TAB4948. Fågelavstånd till hållplats med minst en avgång per timme vardagar kl. 06–20; samtliga trafikslag. Direktpublicerade värden för kommun, län och rike. Andel av vald befolkningsgrupp enligt SCB. CKM från 2024 för samtliga värden; delgrupper summeras inte. Ingen interpolering.':waste?'Kolada U07801 (Avfall Sverige). Kommunalt avfall inklusive producentansvar, kg per invånarantal justerat för fritidshus, gästnätter och pendling. Län och rike är ovägda kommunmedel. Urvalet varierar; under 80 % täckning markeras med öppna symboler. Gränsen är en lokal kvalitetsmarkering, inte ett officiellt kriterium. Ingen imputering.':grocery?'Kolada N07530 (Tillväxtverket/Pipos). Andel folkbokförda invånare med kortare än 2 km till närmaste dagligvarubutik. Publicerade läns- och riksvärden används direkt. Statistik från 2017; 2020 och 2021 saknas i verifierad historik. Avståndsmetod och butiksklassificering specificeras inte i Koladas metadata. Ingen interpolering.':plan?'Kolada N07923 (SKR). Bostäder möjliga enligt lagakraftvunna detaljplaner 31 december per 1 000 invånare. Norrbotten och riket: ovägda medel för rapporterande kommuner, inte befolkningsviktade kvoter. Urvalet varierar mellan åren. Luleå 2023 är ifrågasatt; originalvärdet och kommunmedlen inklusive detta värde visas markerade men utesluts från index. Ingen trendlinje eller interpolation. Kvalitetsmarkeringen behålls tills en korrigering har verifierats.':recommendation?'SCB:s medborgarundersökning TAB5878, fråga 1240, samtliga, andel höga betyg. Jämförbar serie från 2021; äldre metod sammanfogas inte. Län och rike avser SCB:s publicerade undersökningsaggregat, inte egen viktning. Felstaplar visar SCB:s osäkerhetstal i procentenheter, endast i originalvisning. Deltagande kommuner kan variera mellan år.':c==='6.3'?'Kolada N07403 (Brå och SCB). Försök till mord eller dråp, misshandel inklusive grov, våldtäkt inklusive grov, grov kvinnofridskränkning, grov fridskränkning, våld mot tjänsteman och rån inklusive grovt. Anmälda brott, inte faktisk brottslighet. Kommunstatistiken har varierande bortfall när brottsplats saknas. Luleå 2013 saknas i verifierat källuttag. Mindre avvikelser mot tidigare kontrollvärden på målwebben; orsaken är inte fastställd. Koladas publicerade kvoter används utan omräkning.':fear?'Kolada U01420 (Folkhälsomyndigheten). Luleå och Norrbotten: 16–84 år, fyraårsperiod T−3 till T. Riket: blandade undersökningar och delvis 18–84 år; referensår, inte identisk period. Överlappande perioder är inte oberoende. Felstaplar visar publicerat osäkerhetstal U01532 i procentenheter, endast i originalvisning. Saknade osäkerhetstal lämnas tomma. Från år avser referensåret.':safety?'Kommunens och Polisens generella problemindex (0–6), lägre är bättre. Historiken är omräknad enligt analysmodellen införd 2023; äldre rapportdiagram använde tidigare modell. Endast undersökningsår, inga interpolerade värden. Resultatet 2025 är 1,05 enligt kommunens publicerade rapport; ändrat områdesurval kan påverka jämförbarhet. Manuellt källuttag; läns- och riksvärden ej verifierade.':c==='5.8'?'Energimyndigheten via Luleå kommuns målwebb, publicerad 8 juli 2026. Offentligt tillgängliga laddpunkter oavsett ägare, inte laddstationer. Registertäckning och kvalitetsförändringar kan påverka utvecklingen. Manuellt verifierat källuttag 2023–2025; jämförbara läns- och riksvärden saknas i källtabellen.':c==='5.7'?'Kolada N85073, Nationella emissionsdatabasen och SCB. Geografiska utsläpp från transporter, ton CO₂e per invånare; inte konsumtionsbaserade utsläpp. Genomfartstrafik ingår. Historiska värden kan revideras vid ny publicering. Uppgifter saknas 2011–2014.':solar?'Energimyndigheten via Kolada N45970–N45977: nätanslutna solcellsanläggningar. Publicerade totaler används separat från effektklasserna; avrundning kan ge små skillnader. Rapportens källa är Luleå Energi AB; kontroll mot 9,8 MW år 2024. W per invånare beräknas från folkmängd 31 december. CKM gäller befolkningsnämnaren från 2025. Saknade värden ersätts inte.':c==='5.5'?'Miljöfordon Sverige via Kolada. Personbilar i hela geografiska området som kan köras med förnybara drivmedel, inklusive HVO100-godkända bilar och laddhybrider. Faktisk bränsleanvändning mäts inte. Jämförbar serie från 2020. Länsvärde saknas tills viktat underlag verifierats. Kommunorganisationens personbilar redovisas separat i rapporten.':energy?'SCB TAB3654, slutlig energianvändning dividerad med folkmängden 31 december. Huvudmåttet omfattar alla sektorer. Kompletterande mått subtraherar industri och byggverksamhet endast när båda källvärden finns. Sekretessmarkerade uppgifter lämnas tomma.':housingEnergy?'Luleå kommuns målwebb: småhus i stadsdelarna i stadsbygden, fjärrvärme och el inklusive hushållsel. Avser inte hela kommunens bostadsbestånd. Län och rike saknar jämförbar serie. Källvärden 2019–2022, ingen automatisk uppdatering.':distance?'SCB TAB4422. Medelavstånd är rapportens huvudindikator; zonandelar är kompletterande. Från 2018 ingår även biotopskyddsområden och Kungliga nationalstadsparken. Metodbrottet påverkar jämförbarheten. Saknade värden ersätts inte.':c==='4.3'?'SCB TAB6828: nationalparker, naturreservat, naturvårdsområden och biotopskyddsområden utan överlapp. Andel av total areal inklusive vatten. Från 2023 ändrat arealunderlag (Topografi 10). Natura 2000 ingår inte som separat skyddsform.':chairs?'Källa: Kolada N05816 (SCB). Ordförandeposter i kommunstyrelse, nämnder och beredningar direkt under fullmäktige. Endast valår visas; upprepade årsdata utelämnas. Rapporttexten anger 58 % för Luleå 2022 och kommunens webbsida 60 %. Norrbotten utelämnas tills antal ordförandeposter finns för viktning.':election?'Andel röstberättigade som röstat i kommunfullmäktigeval. Norrbotten och riket avser kommunval, inte region- eller riksdagsval. Endast ordinarie valår visas.':c==='1.5'?'Andel personer 0–19 år med ekonomisk standard under 60 procent av rikets median. Statistik från 2011.':life?'SCB TAB4394: överlappande femårsperioder. Från år avser periodens första år. Perioder är inte oberoende årsobservationer.':c==='8.7'?'Kvot: (0–19 år + 65 år och äldre) / 20–64 år. SCB:s officiella kvot dividerad med 100 för Luleå och riket. Norrbotten beräknas från SCB:s åldersstatistik och kontrolljämförs.':c==='8.5'?'SCB:s samtliga utflyttningar inklusive utvandringar enligt regionens avgränsning. Riket utelämnas eftersom inrikes flyttningar inte är jämförbara på riksnivå. Rapportdefinitionen återstår att kontrollera.':c==='6.6'?'Bostadsbestånd inklusive specialbostäder och övriga hus dividerat med folkmängden den 31 december, multiplicerat med 1 000. Serien börjar 2013. CKM gäller befolkningsnämnaren från 2025.':c==='6.7'?'Färdigställda lägenheter i nybyggda hus (SCB). Kompletterande mått per 1 000 invånare använder folkmängden 31 december.':'Folkmängd 31 december.';
    $('index-note').textContent=driving&&indexed?'Separata gemensamma basår: tidigare metod '+(modelBases.old??'saknas')+'; ny metod '+(modelBases.new??'saknas')+'. Index 100 inom respektive metod; nivåer över metodbrottet kan inte jämföras.':indexed?(base===undefined?'Index kan inte beräknas: gemensamt år med positiva basvärden saknas.':'Gemensamt basår för visade serier: '+base+' = 100. Basåret kan ändras med års- och områdesval. Värden före basåret visas endast som originalvärden i tabellen.'):per1000?'Antal färdigställda lägenheter per 1 000 invånare.':'Originalvärden, utan indexering.';
    const plotYears=(safety||plan)?years:quadrennial?(years.length?Array.from({length:1+(years[years.length-1]-years[0])/4},(_,i)=>years[0]+4*i):[]):years.length?Array.from({length:years[years.length-1]-years[0]+1},(_,i)=>years[0]+i):[];
    let traces=active.map(r=>{
      const a=plotYears.map(y=>lookup.get(r+':'+y));
      return {...(survey&&!indexed?{error_y:{type:'data',array:a.map(x=>Number.isFinite(x?.uncertainty)?x.uncertainty:null),visible:true}}:{}),x:life?plotYears.map(y=>`${y-4}–${y}`):plotYears,y:a.map(x=>!x?null:indexed?indexOf(x):per1000?rate(x):x.value),name:regionName(r),type:(quadrennial||safety||plan)?'bar':'scatter',mode:'lines+markers',connectgaps:false,line:{color:colors[r]},marker:{color:colors[r],...(organic?{symbol:a.map(x=>x?.quality_flag?'circle-open':'circle'),size:8}:{}),...(waste?{symbol:a.map(x=>x?.quality_flag==='low_coverage'?'circle-open':'circle'),size:8}:{}),...(plan?{pattern:{shape:a.map(x=>x?.quality_flag?'/':'')}}:{})},customdata:a.map(x=>x?(survey?fmt(x.value,c)+' % · '+(x.period||x.year)+(Number.isFinite(x.uncertainty)?' · ±'+fmt(x.uncertainty,c)+' procentenheter':' · osäkerhetstal saknas'):formatValue(x.value)+(organic?(om==='share'?' %':' ha')+organicInfo(x):'')+(cycle?(cm==='ratio'?' m/inv.':' km')+(x.ckm?' · CKM-nämnare':''):'')+(driving?' mil/inv. · '+x.source:'')+(transit?(tm==='share'?' %':' personer')+(x.ckm?' · CKM':''):'')+(plan?planInfo(x):waste?' kg'+wasteInfo(x):'')):''),hovertemplate:per1000?'%{x}: %{customdata} lägenheter (%{y:.2f} per 1 000 invånare)<extra>%{fullData.name}</extra>':indexed?'%{x}: %{customdata} (index %{y:.1f})<extra>%{fullData.name}</extra>':'%{x}: %{customdata}<extra>%{fullData.name}</extra>'};
    });
    if(driving) traces=traces.flatMap(t=>['old','new'].map(m=>({...t,name:t.name+(m==='old'?' · tidigare metod':' · ny metod'),y:t.y.map((v,i)=>(plotYears[i]<2025?'old':'new')===m?v:null),line:{...t.line,dash:m==='new'?'dash':'solid'}})).filter(t=>t.y.some(v=>v!==null)));
    const shapes=[];
    if(driving&&plotYears[0]<2025&&plotYears[plotYears.length-1]>=2025)shapes.push({type:'line',x0:2024.5,x1:2024.5,y0:0,y1:1,yref:'paper',line:{dash:'dash',color:'#777'}});
    if(transit&&plotYears.length&&plotYears[0]<=2024&&plotYears[plotYears.length-1]>=2024)shapes.push({type:'line',x0:2024,x1:2024,y0:0,y1:1,yref:'paper',line:{dash:'dot',color:'#777'}});
    if(distance&&plotYears[0]<2018&&plotYears[plotYears.length-1]>=2018)shapes.push({type:'line',x0:2018,x1:2018,y0:0,y1:1,yref:'paper',line:{dash:'dash',color:'#777'}});
    if((!solar||solarMeasure==='per_capita')&&c!=='5.5'&&c!=='5.7'&&c!=='5.8'&&c!=='6.3'&&!organic&&!cycle&&!driving&&!plan&&!transit&&!waste&&!grocery&&!survey&&!safety&&!energy&&!localOnly&&!distance&&!life&&!quadrennial&&c!=='4.3'&&c!=='1.5'&&c!=='6.7'&&plotYears.length&&plotYears[0]<=2025&&plotYears[plotYears.length-1]>=2025)shapes.push({type:'line',x0:2025,x1:2025,y0:0,y1:1,yref:'paper',line:{dash:'dot',color:'#777'}});
    if(indexed&&base!==undefined)shapes.push({type:'line',xref:'paper',x0:0,x1:1,y0:100,y1:100,line:{dash:'dot',color:'#999'}});
    Plotly.react('chart',traces,{title:organic?organicTitle:cycle?cycleTitle:transit?transitTitle:solar?$('solar').selectedOptions[0].textContent:energy?$('energy').selectedOptions[0].textContent:distance?distanceTitle:labels[c],barmode:'group',xaxis:life?{type:'category',title:'Femårsperiod'}:fear?{dtick:1,title:'Referensår (period i tabell)'}:(safety||plan)?{tickmode:'array',tickvals:plotYears,title:'Undersökningsår'}:quadrennial?{tickmode:'array',tickvals:plotYears,title:'Valår'}:{dtick:1},yaxis:{title:indexed?(driving?'Index (separata basår)':base===undefined?'Index':'Index ('+base+' = 100)'):organic?(om==='share'?'Andel (%)':'Hektar'):cycle?(cm==='ratio'?'Meter per invånare':'Kilometer'):driving?'Mil per invånare':transit?(tm==='share'?'Andel (%)':'Antal personer'):waste?'Kg per justerad invånare':plan?'Bostäder per 1 000 invånare':c==='6.3'?'Anmälda våldsbrott per 100 000 invånare':safety?'Problemindex (0–6)':c==='5.8'?'Antal laddpunkter':c==='5.7'?'Ton CO₂e per invånare':solar?(solarMeasure.startsWith('mw')?'MW':solarMeasure==='per_capita'?'W per invånare':'Antal anläggningar'):energy?'MWh per invånare':housingEnergy?'kWh/m²':distance?(distanceMeasure==='mean'?'Medelavstånd (km)':'Andel (%)'):per1000?'Lägenheter per 1 000 invånare':c==='6.6'?'Bostäder per 1 000 invånare':c==='6.7'?'Antal lägenheter':c==='8.7'?'Försörjningskvot':life?'År':(grocery||survey||c==='5.5'||c==='1.5'||c==='4.3'||quadrennial)?'Andel (%)':'Antal personer'},shapes,margin:{t:50,b:50,l:75,r:75}},{responsive:true,displaylogo:false});
    $('cycle-composition-section').hidden=!cycle;
    if(cycle){
      const parts=['municipal','state','private'];
      const all=(data.series[c]||[]).filter(x=>x.measure==='km'&&x.year>=Math.max(from,2020)&&x.year<=2025);
      const map=new Map(all.map(x=>[x.region+':'+x.year+':'+x.owner,x.value]));
      const xs=[], vals=parts.map(()=>[]), labels=[];
      for(const r of active)for(let y=Math.max(from,2020);y<=2025;y++){
        const total=map.get(r+':'+y+':total'), p=parts.map(o=>map.get(r+':'+y+':'+o));
        if(!(total>0)||p.some(v=>!Number.isFinite(v))||Math.abs(p.reduce((a,b)=>a+b,0)-total)>0.02)continue;
        xs.push(data.regions[r]+' '+y);p.forEach((v,i)=>vals[i].push(100*v/total));
      }
      Plotly.react('cycle-composition',parts.map((o,i)=>({name:['Kommunal','Statlig','Enskild'][i],x:xs,y:vals[i],type:'bar',hovertemplate:'%{x}: %{y:.1f} %<extra>%{fullData.name}</extra>'})),{title:'Fördelning efter väghållare',barmode:'stack',yaxis:{title:'Andel (%)',range:[0,100]},xaxis:{type:'category'},margin:{t:50,b:120,l:70,r:30}},{responsive:true,displaylogo:false});
    }
    $('waste-coverage-section').hidden=!waste;
    if(waste) Plotly.react('waste-coverage',active.filter(r=>r!=='2580').map(r=>({name:regionName(r),x:plotYears,y:plotYears.map(y=>{const x=lookup.get(r+':'+y);return x?100*x.reporting_count/x.municipality_count:null}),type:'bar',marker:{color:colors[r]},customdata:plotYears.map(y=>{const x=lookup.get(r+':'+y);return x?x.reporting_count+' av '+x.municipality_count:''}),hovertemplate:'%{x}: %{y:.1f} % (%{customdata})<extra>%{fullData.name}</extra>'})),{barmode:'group',title:'Rapporteringstäckning',xaxis:{dtick:1},yaxis:{title:'Andel rapporterande kommuner (%)',range:[0,100]},shapes:[{type:'line',xref:'paper',x0:0,x1:1,y0:80,y1:80,line:{dash:'dot',color:'#777'}}],margin:{t:50,b:50,l:75,r:75}},{responsive:true,displaylogo:false});
    $('index-heading').hidden=!indexed;
    $('values').innerHTML=rows.sort((a,b)=>b.year-a.year).map(r=>'<tr><td>'+((life||fear)?r.period:r.year)+'</td><td>'+regionName(r.region)+'</td><td>'+formatValue(r.value)+'</td><td'+(indexed?'':' hidden')+'>'+(indexed&&indexOf(r)!==null?fmtIndex(indexOf(r)):'–')+'</td><td>'+((r.method==='energy_per_capita'?'MWh: '+fmt(r.energy_mwh,'8.4')+' / invånare: '+fmt(r.population,'8.4')+' · ':r.method==='housing_per_1000'?'Bostäder: '+fmt(r.housing_count,'6.7')+' / invånare: '+fmt(r.population,'8.4')+' · ':r.method==='calculated_age_groups'?'Beräknad från åldersdata · ':'')+(solar?r.source+(r.ckm?' · CKM-nämnare':''):survey?r.source+(Number.isFinite(r.uncertainty)?' · ±'+fmt(r.uncertainty,c)+' procentenheter':' · osäkerhetstal saknas'):organic?r.source+organicInfo(r):cycle?r.source+(r.ckm?' · CKM-nämnare':''):driving?r.source+(r.region==='25'?' · ovägt kommunmedel':''):transit?r.source+(r.ckm?' · CKM':' · Före CKM'):plan?r.source+planInfo(r):waste?r.source+wasteInfo(r):(grocery||c==='6.3'||safety||c==='5.5'||c==='5.7'||c==='5.8')?r.source:housingEnergy?'Luleå kommuns målwebb (manuellt källuttag)':life?'SCB femårsperiod':chairs?'Kolada N05816 (SCB)':election?(r.method==='weighted_election_turnout'?'Viktad länsandel: '+r.votes.toLocaleString('sv-SE')+' / '+r.eligible.toLocaleString('sv-SE'):'SCB valstatistik'):r.ckm===null?'SCB årsstatistik':r.ckm?'CKM':'Före CKM'))+'</td></tr>').join('');
  }
  $('measure').onchange=()=>{if(['9.1','9.2','9.9'].includes($('measure').value))$('start').value={'9.1':2004,'9.2':2000,'9.9':2023}[$('measure').value];if($('measure').value==='7.9'){$('start').value=2010;$('organic-measure').value='share';$('organic-land').value='total';$('organic-conversion').value='converted';}if($('measure').value==='6.2')$('fear-sex').value='totalt';if($('measure').value==='5.6')$('solar').value='mw';if($('measure').value==='5.3')$('energy').value='total';if($('measure').value==='4.7')$('distance').value='mean';$('display-mode').value=preferences[$('measure').value];render()};
  $('display-mode').onchange=()=>{preferences[$('measure').value]=$('display-mode').value;render()};
  for(const id of ['ref-county','ref-country','start','sex','fear-sex','distance','energy','solar','transit-measure','transit-distance','transit-urban','transit-sex','cycle-measure','cycle-owner','organic-measure','organic-land','organic-conversion','nki-method','nki-definition','nki-area','nki-aspect','nki-underlag-measure','health-sex','health-measure','citizen-sex','citizen-from','citizen-to'])$(id).onchange=render;
  $('focus').onclick=()=>{const chart=$('chart');if(document.fullscreenElement)document.exitFullscreen();else chart.requestFullscreen?.()};
  render();
})();
