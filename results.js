/* Aggregates use unrounded episode scores. The independent PPO reference is
   transcribed from the measurement_conditions figure in the supplied paper. */
(() => {
  'use strict';
  const {runs,$,$$,icon,switcher,taskNames,status,csv,download,clamp}=window.FUA;
  const metrics={
    q:'Percentage of planned time when every control target is within tolerance. Higher is better.',
    sr:'Percentage of the planned simulation time completed, regardless of tracking accuracy.',
    score:'Tracking credit across individual targets, scaled to 100 points. Partial tracking earns credit.'
  };
  const reference={
    High:{q:[91.69,96.50,55.34,95.00],sr:[100,100,100,100],score:[83.08,95.36,69.36,93.22]},
    Half:{q:[92.38,97.25,54.31,98.07],sr:[100,100,100,100],score:[84.05,94.86,70.06,94.58]},
    Zero:{q:[92.25,97.38,56.88,99.43],sr:[100,100,100,100],score:[84.60,91.92,70.24,94.89]}
  };
  const display=x=>(Math.round((x+1e-10)*100)/100).toFixed(2);
  const mean=(rows,key)=>rows.reduce((sum,r)=>sum+r[key],0)/rows.length;
  const library=$('library');
  const main=$('compare-plot');
  const efforts={GPT:['Ultra','Max','xhigh'],DeepSeek:['low','high','max']};
  const conditions=['High','Half','Zero'];
  const protocols=['All','A1','A2','A3'];
  const conditionCopy={High:'Full measurement noise, 6 ms delay.',Half:'Half the noise standard deviation, 3 ms delay.',Zero:'No measurement noise or delay.'};
  let study='main',metric='q',protocol='All',noise='High';
  const textMetric=x=>display(x)+(metric==='score'?'':'%');
  const tasks=[1,2,3,4];
  const groups=tasks.map((t)=>{
    const bars=[0,1].map(()=>'<div class="metric-row"><div class="track"><div class="bar-fill" style="--value:0%"></div></div><b></b></div>').join('');
    return '<div class="comp-row"><div class="comp-name"><small>T'+t+'</small>'+taskNames[t]+'</div><div class="duo">'+bars+'</div></div>';
  });
  main.innerHTML='<div class="compare-axis" aria-hidden="true"><div class="axis-keys">'+[0,25,50,75,100].map(x=>'<span>'+x+'</span>').join('')+'</div></div>'+groups.join('');
  function refresh(){
    const comparePPO=study==='reference',other=comparePPO?'PPO':'DeepSeek';
    const condition=comparePPO?noise:'High';
    const pr=comparePPO?'A1':protocol;
    const set=runs.filter(r=>r.condition===condition&&(pr==='All'||r.protocol===pr));
    $('metric-copy').textContent=metrics[metric];
    $('other-agent').textContent=other;
    $('by-noise').hidden=!comparePPO;$('by-protocol').hidden=comparePPO;
    $('effort-details').hidden=comparePPO;
    $('compare-runs').innerHTML=(comparePPO?'View GPT episodes':'View episodes')+' '+icon('go');
    const count=pr==='All'?54:18;
    $('compare-note').textContent=comparePPO?
      'A1 only. '+conditionCopy[condition]+' Per task, GPT averages 18 episodes and PPO averages '+(condition==='High'?'8':'4')+'. Each task has its own trained PPO controller. This comparison is descriptive.':
      (pr==='All'?'All three protocols. ':pr+' only. ')+count+' episodes per agent and task, averaged over two starting equilibria, three seeds and three effort settings. High measurement noise and 6 ms delay.';
    $$('#compare-plot .comp-row').forEach((row,i)=>{
      const matched=set.filter(r=>r.t===i+1);
      const values=[mean(matched.filter(r=>r.agent==='GPT'),metric),
        comparePPO?reference[condition][metric][i]:mean(matched.filter(r=>r.agent==='DeepSeek'),metric)];
      row.querySelectorAll('.metric-row').forEach((el,j)=>{
        el.querySelector('.bar-fill').style.setProperty('--value',values[j]+'%');
        el.querySelector('b').innerHTML='<span class="sr-only">'+(j?other:'GPT')+' </span>'+textMetric(values[j]);
      });
    });
    if(!comparePPO){
      $('effort-table').innerHTML=Object.entries(efforts).map(([agent,levels])=>{
        const head='<tr><th scope="col">'+agent+'</th>'+levels.map(e=>'<th scope="col">'+e+'</th>').join('')+'</tr>';
        const entries=tasks.map(t=>{
          const cells=levels.map(e=>{
            const subset=set.filter(r=>r.t===t&&r.agent===agent&&r.effort===e);
            return '<td>'+textMetric(mean(subset,metric))+'</td>';
          });
          return '<tr><td>T'+t+'</td>'+cells.join('')+'</tr>';
        });
        return '<table><caption>'+count/3+' episodes per cell</caption><thead>'+head+'</thead><tbody>'+entries.join('')+'</tbody></table>';
      }).join('');
    }
  }
  switcher('protocol-filter',i=>{protocol=protocols[i];refresh();},null);
  switcher('noise-filter',i=>{noise=conditions[i];refresh();},null);
  switcher('results-tabs',(_,btn)=>{study=btn.dataset.study;refresh();});
  $('metric').addEventListener('change',e=>{metric=e.target.value;refresh();});
  const findingWords=[
    'On T3, removing measurement noise and delay raises GPT’s joint tracking rate from 2.01% to 39.49%. The agent has to maintain all four X-points while controlling the current and both radii.',
    'On T4, the same change raises GPT’s joint tracking rate from 12.63% to 41.54%. The power supplies still delay the commands, even when the agent sees the latest measurements.'
  ];
  function showTrackingMap(t){
    const x=t===3;
    const length=x?400:350,clock=x?0:150;
    const colors=['#09121d','#314756','#e59c60','#5cead5'];
    const cases=runs.filter(r=>r.t===t&&r.agent==='GPT'&&r.protocol==='A1');
    const grid=$('map-grid'),tip=$('map-tip');
    const states=['Unexecuted',x?'Fewer than four valid X-points':'Current outside tolerance',x?'Four X-points, other targets missed':'Current in range, other targets missed','All targets met'];
    $('map-title').textContent='T'+t+' tracking map';
    $('map-intro').textContent=x?
      'Under Zero, GPT maintained four valid X-points for 4,346 of 7,200 ms (60.36%). During those intervals it met all seven requirements 65.42% of the time. The PPO reference reached 87.75% and 64.81%, respectively.':
      'Under Zero, GPT held the current within tolerance for 5,665 of 6,300 ms. The current and all three shape targets were in range together for 2,617 ms.';
    $('map-partial').textContent=x?'Four X-points, incomplete tracking':'Current in range, shape incomplete';
    $('map-out').textContent=states[1];
    const byKey=r=>[r.shot,r.seed,r.effort].join('|');
    const rows=cases.filter(r=>r.condition==='High').sort((a,b)=>a.initial.localeCompare(b.initial)||a.seedSet.localeCompare(b.seedSet)||efforts.GPT.indexOf(a.effort)-efforts.GPT.indexOf(b.effort));
    grid.replaceChildren();
    const row=document.createElement('div');row.className='map-row map-head';
    row.innerHTML='<div class="map-id"><span>Initial</span><span>Seed</span><span>Effort</span></div>'+conditions.map(c=>'<div>'+c+'</div>').join('');
    grid.append(row);
    const hint='T'+t+'  ·  '+clock+'–'+(clock+length)+' ms  ·  Select a strip to open the replay';
    tip.textContent=hint;
    rows.forEach((base,i)=>{
      const group=document.createElement('div');
      group.className='map-row map-set'+(i%3?'':' seed-start');
      group.innerHTML='<div class="map-id"><span>'+(i%9?'':base.initial)+'</span><span>'+(i%3?'':base.seedSet)+'</span><span>'+base.effort+'</span></div>';
      conditions.forEach(condition=>{
        const r=cases.find(s=>s.condition===condition&&byKey(s)===byKey(base));
        const bits=atob(window.FUA.intervals[r.id]);
        const state=i=>(bits.charCodeAt(i>>2)>>((i%4)*2))&3;
        const canvas=document.createElement('canvas');canvas.width=r.planned;canvas.height=1;
        canvas.setAttribute('aria-hidden','true');
        const c=canvas.getContext('2d');
        for(let k=0;k<r.planned;k++){c.fillStyle=colors[state(k)];c.fillRect(k,0,1,1);}
        const button=document.createElement('button');
        button.className='map-strip';button.append(canvas);
        const title='T'+t+', '+condition+', '+r.initial+' (#'+parseInt(r.shot)+'), '+r.seedSet+', '+r.effort;
        button.setAttribute('aria-label','Inspect '+title);
        button.setAttribute('aria-describedby','map-tip');
        let ms=Math.max(1,Math.floor(r.steps*.5));
        const point=e=>{
          const rect=button.getBoundingClientRect();
          return clamp(1+Math.floor((e.clientX-rect.left)/rect.width*length),1,length);
        };
        function mark(n){
          ms=clamp(n,1,length);
          group.style.setProperty('--cursor',(ms-.5)*100/length+'%');
          group.classList.add('tracking');
          tip.textContent=condition+' · '+r.initial+' (#'+parseInt(r.shot)+') · '+r.seedSet+' · '+r.effort+' · '+(ms+clock)+' ms · '+states[state(ms-1)]+(ms>r.steps?' (open final state)':'');
        }
        const blur=()=>{group.classList.remove('tracking');tip.textContent=hint;};
        button.addEventListener('focus',()=>mark(ms));
        button.addEventListener('pointermove',e=>mark(point(e)));
        button.addEventListener('pointerleave',blur);
        button.addEventListener('blur',blur);
        button.addEventListener('keydown',e=>{
          if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;
          e.preventDefault();
          mark(e.key==='Home'?1:e.key==='End'?length:ms+(e.key==='ArrowLeft'?-1:1)*(e.shiftKey?10:1));
        });
        button.addEventListener('click',e=>{
          if(e.detail)mark(point(e));
          window.FUA.showEpisode(r.id,false,ms);
        });
        group.append(button);
      });
      grid.append(group);
    });
    const axis=document.createElement('div');axis.className='map-row map-axis';
    axis.innerHTML='<div>Time (ms)</div>'+conditions.map(()=>'<div><span>'+clock+'</span><span>'+(clock+length/2)+'</span><span>'+(clock+length)+'</span></div>').join('');
    grid.append(axis);
  }
  const insights=$('finding-bars');
  insights.innerHTML=conditions.map((c,i)=>'<div class="fcolumn"><b></b><i aria-hidden="true"></i><span class="condition">'+c+'</span><small>'+['100% · 6 ms','50% · 3 ms','0% · 0 ms'][i]+'</small></div>').join('');
  switcher('finding-switch',i=>{
    $('finding-body').textContent=findingWords[i];
    showTrackingMap(3+i);
    [...insights.children].forEach((el,k)=>{
      const group=runs.filter(r=>r.t===3+i&&r.agent==='GPT'&&r.protocol==='A1'&&r.condition===conditions[k]);
      const q=mean(group,'q');
      el.querySelector('b').textContent=display(q)+'%';
      el.querySelector('i').style.height=q*3.2+'px';
    });
  });

  // The library contains the 432 main and 144 measurement episodes only.
  const filters=[
    ['t','Task',tasks],['agent','Agent',['GPT','DeepSeek']],['protocol','Protocol',protocols.slice(1)],
    ['effort','Effort',[...efforts.GPT,...efforts.DeepSeek]],['condition','Measurement',conditions],
    ['initial','Equilibrium',['I1','I2','I3','I4']],['seedSet','Seed set',['seed01','seed02','seed03']],
    ['status','Outcome',Object.keys(status)],['sort','Sort by',['Episode ID','Joint tracking ↓','Joint tracking ↑','Survival ↓','Score ↓']]
  ];
  const inputs={};
  const equilibrium=r=>r.initial+' · '+parseInt(r.shot)+' @ '+r.equilibriumTimeMs+' ms';
  for(const [key,title,options] of filters){
    const wrap=document.createElement('label');wrap.innerHTML='<span>'+title+'</span><span class="select-label"><select></select></span>';
    const select=wrap.querySelector('select');inputs[key]=select;select.id='filter-'+key;
    if(key!=='sort')select.append(new Option('All',''));
    for(const x of options)select.append(new Option(key==='t'?'T'+x:key==='status'?status[x]:key==='initial'?equilibrium(runs.find(r=>r.initial===x)):String(x),String(x)));
    select.addEventListener('change',()=>applyFilters());
    $('library-filters').append(wrap);
  }
  let rows=[],page=0;
  const pageSize=8;
  function applyFilters(defaults){
    if(defaults)Object.entries(inputs).forEach(([k,el])=>{
      el.value=defaults[k]??(k==='sort'?'Episode ID':'');
    });
    rows=runs.filter(r=>filters.every(([k])=>k==='sort'||!inputs[k].value||String(r[k])===inputs[k].value));
    const sort=inputs.sort.selectedIndex;
    if(sort)rows.sort((a,b)=>{
      const k=['id','q','q','sr','score'][sort];
      return (a[k]-b[k])*(sort===2?1:-1)||a.id-b.id;
    });
    populate(0);
  }
  function populate(number){
    const pages=Math.ceil(rows.length/pageSize);
    page=clamp(number,0,Math.max(0,pages-1));
    const chunk=rows.slice(page*pageSize,(page+1)*pageSize);
    $('count').textContent=rows.length+' matching episode'+(rows.length===1?'':'s');
    $('page-n').textContent=(pages?page+1:0)+' / '+pages;
    $('page-prev').disabled=page===0;$('page-next').disabled=page>=pages-1;
    $('show-in-gallery').disabled=$('filter-download').disabled=!rows.length;$('empty-list').hidden=!!rows.length;
    $('library-rows').innerHTML=chunk.map(r=>{
      const label='Episode '+r.id+', T'+r.t+', '+r.agent+', '+r.protocol+', '+r.effort+', '+r.condition+', '+equilibrium(r)+', '+r.seedSet;
      const cells=['T'+r.t,r.agent,r.protocol,r.effort,r.condition,r.initial+' · '+parseInt(r.shot)+'<small> '+r.equilibriumTimeMs+' ms</small>',r.seedSet,r.steps+'/'+r.planned,display(r.q)+'%',status[r.status]];
      return '<tr data-id="'+r.id+'" title="'+label+'">'+cells.map((value,i)=>'<td class="cell-'+i+'">'+value+'</td>').join('')+
        '<td class="cell-action"><button class="icon-button small" aria-label="'+(r.steps?'Replay ':'Inspect initial state of ')+label+'">'+icon(r.steps?'play':'eye')+'</button></td></tr>';
    }).join('');
    $('table-holder').scrollTop=0;
  }
  function open(defaults={}){
    window.FUA.stopReplay?.();applyFilters(defaults);library.showModal();library.scrollTop=0;
  }
  $('clear-filter').addEventListener('click',()=>applyFilters({}));
  $('page-prev').addEventListener('click',()=>populate(page-1));
  $('page-next').addEventListener('click',()=>populate(page+1));
  $$('[data-library]').forEach(b=>b.addEventListener('click',()=>open()));
  window.FUA.openLibrary=open;
  $('show-in-gallery').addEventListener('click',()=>{
    if(!rows.length)return;
    const selection=Object.fromEntries(Object.entries(inputs).map(([key,el])=>[key,el.value]));
    library.close();
    window.FUA.filteredGallery(rows.slice(),selection);
  });
  $('compare-runs').addEventListener('click',()=>open(study==='reference'?{agent:'GPT',condition:noise,protocol:'A1'}:
    {condition:'High',protocol:protocol==='All'?'':protocol}));
  $('library-rows').addEventListener('click',e=>{
    const row=e.target.closest('tr');if(!row)return;
    library.close();
    window.FUA.showEpisode(Number(row.dataset.id),true);
    $('play').focus({preventScroll:true});
  });
  $('filter-download').addEventListener('click',()=>{
    const header=['episode','task','agent','measurement','protocol','effort','shot','seed','status','executed_ms','planned_ms','joint_ms','Q_percent','SR_percent','S100','initial_equilibrium','seed_set','equilibrium_time_ms'];
    const body=rows.map(r=>[r.id,'T'+r.t,r.agent,r.condition,r.protocol,r.effort,r.shot,r.seed,r.status,r.steps,r.planned,r.hits,r.q,r.sr,r.score,r.initial,r.seedSet,r.equilibriumTimeMs]);
    download('FUABench-selection-'+rows.length+'.csv',csv([header,...body]));
  });
})();
