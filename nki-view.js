window.renderNki=function(data){
  const $=id=>document.getElementById(id);
  const rows=data.series['8.2']||[], state=data.status?.['8.2'];
  const names={U07446:'Brandskydd',U07447:'Bygglov',U07448:'Markupplåtelse',U07449:'Miljö- och hälsoskydd',U07450:'Serveringstillstånd',U07455:'Livsmedelskontroll',U07459:'Upphandling (NUI)',U07508:'Tillgänglighet',U07509:'Information',U07510:'Bemötande',U07511:'Kompetens',U07512:'Rättssäkerhet',U07513:'Effektivitet'};
  const methods={direct:'Direktpublicerat',unweighted:'Ovägt kommunmedel',weighted:'Svarsviktat kommunmedel',sum:'Summa rapporterande kommuner'};
  const regions=['2580',...($('ref-county').checked?['25']:[]),...($('ref-country').checked?['00']:[])];
  const colors={'2580':'#005aa7','25':'#d97706','00':'#666666'};
  const from=Math.max(2010,Number($('start').value)||2010), indexed=$('display-mode').value==='index';
  const method=$('nki-method').value, area=$('nki-area').value, aspect=$('nki-aspect').value, model=$('nki-definition').value;
  const years=Array.from({length:Math.max(0,Math.max(from,...rows.map(r=>r.year))-from+1)},(_,i)=>from+i);
  const lookup=new Map(rows.map(r=>[[r.region,r.year,r.kpi,r.method].join(':'),r]));
  const get=(r,y,k,m)=>lookup.get([r,y,k,m].join(':'));
  const cfg={responsive:true,displaylogo:false};
  const fmt=v=>v==null?'–':v.toLocaleString('sv-SE',{maximumFractionDigits:2});
  const table=[];
  function plot(id,title,ks,unit,selectMethod,allowIndex=false){
    const traces=[];
    for(const [k,label] of ks){
      const sels=regions.map(r=>({r,m:selectMethod(r,k)})).filter(s=>s.m);
      const active=sels.filter(s=>years.some(y=>get(s.r,y,k,s.m)));
      const base=allowIndex&&indexed&&active.length?years.find(y=>active.every(s=>get(s.r,y,k,s.m)?.value>0)):undefined;
      for(const {r,m} of active){
        const rr=years.map(y=>get(r,y,k,m));
        const values=rr.map(x=>!x?null:allowIndex&&indexed?(base===undefined||x.year<base?null:100*x.value/get(r,base,k,m).value):x.value);
        rr.forEach((x,i)=>{if(x)table.push({chart:title,label,region:data.regions[r],row:x,index:allowIndex&&indexed?values[i]:null})});
        traces.push({x:years,y:values,name:data.regions[r]+' · '+label+(r==='2580'?'':' · '+(methods[m]||m))+(base===undefined?'':' · basår '+base),type:'scatter',mode:'lines+markers',connectgaps:false,line:{color:colors[r],dash:k==='U07453'||k==='U07554'||k==='U07553'?'dash':'solid'},marker:{symbol:rr.map(x=>x&&x.municipality_count&&x.reporting_count/x.municipality_count<0.8?'circle-open':'circle')},customdata:rr.map(x=>x?fmt(x.value)+' '+unit+(x.reporting_count!=null?' · '+x.reporting_count+'/'+x.municipality_count+' kommuner':'')+(x.responses!=null?' · '+x.responses+' svar':''):''),
        hovertemplate:'%{x}: %{customdata}<extra>%{fullData.name}</extra>'});
      }
    }
    const split=id==='chart'||id==='nki-underlag'||(id==='nki-area-chart'&&area==='U07449');
    const shapes=split?[{type:'line',xref:'x',yref:'paper',x0:id==='nki-area-chart'?2015:2024,x1:id==='nki-area-chart'?2015:2024,y0:0,y1:1,line:{dash:'dot',color:'#777'}}]:[];
    Plotly.react(id,traces,{title,xaxis:{dtick:1},yaxis:{title:allowIndex&&indexed?'Index (separata basår)':unit},shapes,annotations:traces.length?[]:[{text:'Inga värden för valt urval',showarrow:false,xref:'paper',yref:'paper',x:.5,y:.5}],margin:{t:60,l:75,r:30,b:50}},cfg);
  }
  const mainKs=(model==='old'?[['U07451','Gammal definition']]:model==='new'?[['U07453','Ny definition']]:[['U07451','Gammal definition'],['U07453','Ny definition']]);
  const mainMethod=r=>r==='2580'?'direct':method==='direct'?(r==='00'?'direct':null):method;
  const detailMethod=r=>r==='2580'?'direct':method==='direct'?(r==='00'?'direct':null):'unweighted';
  $('status').textContent=state?.ok?'Senast hämtat: '+state.updated.slice(0,10):state?.retained?'Tidigare data behålls – senaste hämtning misslyckades.':'Statistik ännu inte hämtad.';
  $('note').textContent='SKR Insikt via Kolada. Total-NKI: sex områden till 2024, fyra från 2024; båda visas separat. Minst 20 svar för totalmåttet, 10 för myndighetsområden. Öppna punkter: under 80 % kommunrapportering (lokal kvalitetsmarkering). Svarsviktning är diagnostisk, inte officiellt NKI. För delområden och serviceaspekter används ovägda kommunmedel när svarsviktning valts; direktpublicerade länsvärden saknas. Miljö- och hälsoskydd exklusive livsmedelskontroll från 2015. Serviceaspekternas metodstabilitet är inte verifierad.';
  $('index-note').textContent=indexed?'Index tillämpas endast på huvuddiagrammet, separat för varje definition och gemensamt basår bland tillgängliga valda geografier.':'Originalvärden. Metodserier sammanfogas inte.';
  plot('chart','1. NKI – historisk utveckling',mainKs,'NKI (0–100)',mainMethod,true);
  plot('nki-area-chart','2. '+names[area],[[area,names[area]]],area==='U07459'?'NUI (0–100)':'NKI (0–100)',detailMethod);
  plot('nki-aspect-chart','3. '+names[aspect],[[aspect,names[aspect]]],'Index (0–100)',detailMethod);
  const counts=$('nki-underlag-measure').value==='count';
  const old=counts?'U07551':'U07552', newer=counts?'U07554':'U07553';
  plot('nki-underlag','4. '+(counts?'Antal svar':'Svarsfrekvens'),[[old,'Gammal definition'],[newer,'Ny definition']],counts?'Antal svar':'Procent',r=>r==='2580'?'direct':counts?'sum':'unweighted');
  const cov=[];
  for(const [k,label] of mainKs)for(const r of regions.filter(r=>r!=='2580')){
    cov.push({x:years,y:years.map(y=>get(r,y,k,'coverage')?.value??null),name:data.regions[r]+' · '+label,type:'scatter',mode:'lines+markers',connectgaps:false,line:{color:colors[r],dash:k==='U07453'?'dash':'solid'},customdata:years.map(y=>{const x=get(r,y,k,'coverage');return x?x.reporting_count+'/'+x.municipality_count:''}),hovertemplate:'%{x}: %{y:.1f} % (%{customdata})<extra>%{fullData.name}</extra>'});
  }
  Plotly.react('nki-coverage',cov,{title:'5. Geografisk rapporteringstäckning – total-NKI',yaxis:{title:'Andel kommuner (%)',range:[0,100]},xaxis:{dtick:1},shapes:[{type:'line',xref:'paper',x0:0,x1:1,y0:80,y1:80,line:{dash:'dot',color:'#777'}}]},cfg);
  const pairs=state?.overlap||[], selected=pairs.filter(p=>regions.includes('00')||regions.includes('25')&&p.county||p.code==='2580');
  const l=pairs.find(p=>p.code==='2580');
  Plotly.react('nki-overlap',selected.length?[{type:'histogram',x:selected.map(p=>p.value),name:'Parvis förändring',marker:{color:'#888'}},...(l?[{type:'scatter',mode:'markers',x:[l.value],y:[0],name:'Luleå',marker:{color:colors['2580'],size:12}}]:[])]:[],{title:'6. Metodbyte 2024 – samma kommuner ('+selected.length+')',xaxis:{title:'Ny minus gammal definition (indexenheter)'},yaxis:{title:'Antal kommuner'},shapes:l?[{type:'line',x0:l.value,x1:l.value,y0:0,y1:1,yref:'paper',line:{color:colors['2580'],dash:'dash'}}]:[]},cfg);
  $('index-heading').hidden=!indexed;
  $('values').innerHTML=table.sort((a,b)=>b.row.year-a.row.year).map(t=>'<tr><td>'+t.row.year+'</td><td>'+t.region+' · '+t.label+'</td><td>'+fmt(t.row.value)+'</td><td'+(indexed?'':' hidden')+'>'+fmt(t.index)+'</td><td>'+t.row.source+' · '+(methods[t.row.method]||t.row.method)+(t.row.reporting_count!=null?' · '+t.row.reporting_count+'/'+t.row.municipality_count:'')+'</td></tr>').join('');
};