/* Track II. The paired case studies, supervised comparison and extended P0
 * explorer have distinct sample definitions. No scores are inferred from
 * illustrations. Every plotted point comes from the Track II results. */
(() => {
  'use strict';
  const A=window.FUA,{$,l,taskLabel,icon,clamp,track2:D}=A;
  const {esc,fmt}=A.chart;
  const tasks=D.tasks,all=D.models;
  const compact=n=>Number.isInteger(n)?String(n):String(+n.toFixed(2));
  const format=n=>n.toLocaleString('en-US');
  const count=t=>D.scores[t][6][1];
  const models=['Reference','GPT Max','LightGBM'];
  const colors={'Reference':'#62e9d8','GPT Max':'#c5aaff','LightGBM':'#ffbb77','Last observation':'#9db0c3',
    'HM10/T':'#76e9ef','Linear':'#7abaff','MLP':'#68e8c3','DeepSeek max':'#85b8ff'};
  const color=k=>colors[k]||(k.startsWith('GPT')?'#b7a6ff':'#85b8ff');
  const seriesName=k=>k==='Reference'?l('Reference','参考值'):k==='Last observation'?l('Last observation','最后一次观测'):
    k==='Linear'?l('Linear','线性模型'):k.replace(' xhigh',' Extra High').replace(/ (high|low|max)$/,s=>' '+s[1].toUpperCase()+s.slice(2));
  const legend=keys=>keys.map(k=>'<span style="--c:'+color(k)+'"><i></i>'+seriesName(k)+'</span>').join('');
  const title=t=>t+' · '+taskLabel(t);
  const button=(id,label,ico)=>'<button class="icon-button" id="'+id+'" title="'+label+'" aria-label="'+label+'">'+icon(ico)+'</button>';
  const about={
    E01:[
      ['When will the plasma disrupt?','等离子体何时破裂？'],
      ['Disruption probability','破裂概率'],['Forecast horizon (ms)','预警时距 (ms)'],['Time to disruption · ms','距破裂时间 · ms'],2,
      ['The plasma disrupted within 10 ms. GPT Max raised an alarm at that horizon. LightGBM first crossed 0.5 at 100 ms.','等离子体在 10 ms 内破裂。GPT Max 在这一时距发出警报，LightGBM 到 100 ms 时距才越过 0.5 阈值。'],
      ['Both models raised a 50 ms alarm. The disruption occurred more than 80 ms after the last observation.','两个模型均给出 50 ms 预警，而实际破裂发生在最后一次观测的 80 ms 之后。']
    ],
    E02:[
      ['Where does the boundary drift?','边界重建的偏差集中在哪里？'],
      ['Distance to EFIT (mm)','与 EFIT 的距离 (mm)'],['Boundary point','边界点序号'],['Mean distance · mm','平均距离 · mm'],1,
      ['Both models have their largest errors near points 9 and 10. Points start at the outermost radius and run counterclockwise.','两个模型的最大偏差都出现在第 9、10 点附近。边界点从最外侧沿逆时针方向编号。'],
      ['GPT Max missed the outermost point by 109 mm. LightGBM kept its mean distance below 15 mm.','GPT Max 在最外点的误差达 109 mm。LightGBM 的平均距离误差小于 15 mm。']
    ],
    E03:[
      ['Will the current rise or fall?','电流会上升还是下降？'],
      ['Plasma current (kA)','等离子体电流 (kA)'],['Time after observation (ms)','观测结束后时间 (ms)'],['Final requested sample · kA','最后一个采样点 · kA'],1,
      ['Current rose from 227.5 to 371.4 kA. Both models followed the rise and underestimated its final value by about 22 kA.','电流从 227.5 kA 升至 371.4 kA。两个模型都预测到了上升趋势，末点均低估了约 22 kA。'],
      ['Current fell by 90 kA. LightGBM predicted a rise. GPT Max anticipated a drop, but predicted it too early.','电流下降约 90 kA。LightGBM 预测电流将上升。GPT Max 预判到了下降，但预测的下降时间偏早。']
    ],
    E04:[
      ['How does the temperature profile change?','温度剖面如何演化？'],
      ['Temperature (eV)','温度 (eV)'],['Major radius (m)','大半径 (m)'],['Relative L₂ error','相对 L₂ 误差'],3,
      ['At +47.8 ms, the measured electron temperature peaks farther from the machine axis than either model predicts.','在 +47.8 ms 时，电子温度实测峰值所在半径大于两个模型的预测半径。'],
      ['At +45.2 ms, both models overestimate the ion temperature at 1.06 m. LightGBM also misses the cooling at the outermost channel.','在 +45.2 ms 时，两个模型均高估了 1.06 m 处的离子温度。LightGBM 还漏掉了最外通道的降温。']
    ],
    E05:[
      ['Can missing signals be recovered?','缺测的诊断信号能否重建？'],
      ['Relative L₂ error','相对 L₂ 误差'],['Diagnostic','诊断量'],['Flux-loop relative L₂ error','磁通环相对 L₂ 误差'],3,
      ['For a 10 ms gap, both models had more difficulty recovering electron density than flux-loop signals or poloidal flux.','对于 10 ms 的缺口，两个模型恢复电子密度的误差都高于磁通环信号和极向磁通。'],
      ['This discharge lacks entire diagnostic groups over 50 ms. Errors are larger for all three signals. The two discharges also differ.','这一炮连续 50 ms 缺少整组诊断。三项误差均更大，两例的放电条件也有所不同。']
    ],
    E06:[
      ['Can the model identify confinement?','模型能识别约束模式吗？'],
      ['Dα · HM10/T (V)','Dα · HM10/T (V)'],['Time from window center (ms)','相对窗口中心时间 (ms)'],['Confinement regime','约束模式'],0,
      ['This 10 ms window is in L-mode. LightGBM classified it correctly. GPT Max predicted H-mode.','这一段 10 ms 窗口处于 L 模。LightGBM 判断正确，GPT Max 预测为 H 模。'],
      ['The same discharge reaches H-mode. GPT Max again reverses the label, while LightGBM identifies the change.','同一炮稍后进入 H 模。GPT Max 再次给出相反标签，LightGBM 识别出了变化。']
    ],
    E07:[
      ['Is there an edge-localized mode?','窗口内是否存在边界局域模？'],
      ['Dα · HM10/T (V)','Dα · HM10/T (V)'],['Time from window center (ms)','相对窗口中心时间 (ms)'],['ELM present','存在 ELM'],0,
      ['Both models detect the ELM. The peak rises more than three times as far above the median here as in B.','两个模型都识别到了 ELM。该窗口峰值高出中位数的幅度超过 B 的三倍。'],
      ['GPT Max detects the lower-contrast ELM. LightGBM misses it. This view shows one of the three Dα inputs.','GPT Max 识别到了对比度较低的 ELM，LightGBM 漏报。图中展示三路 Dα 输入中的一路。']
    ],
    S01:[
      ['Does the mode shape reveal instability?','模结构能揭示不稳定性吗？'],
      ['Coefficient magnitude','系数模长'],['Poloidal harmonic m','极向谐波 m'],['Minimum δW','最小 δW'],3,
      ['Both models find the peak at m = 14. Only GPT Max recovers the negative sign of δW that signals instability.','两个模型都找到了 m = 14 的峰。只有 GPT Max 正确预测了 δW 为负，表明该模不稳定。'],
      ['DCON predicts stability. LightGBM locates the peak at m = 7. GPT Max shifts it to m = 8 and predicts instability.','DCON 给出稳定结果。LightGBM 在 m = 7 处找到峰值。GPT Max 将峰值移至 m = 8，并误判为不稳定。']
    ],
    S02:[
      ['How strong is the magnetic response?','磁场响应有多强？'],
      ['RMS perturbation (µT)','扰动均方根 (µT)'],['Flux region','磁通区域'],['Edge amplitude · µT','边缘幅值 · µT'],3,
      ['LightGBM matches the GPEC edge amplitude within 0.003 µT. GPT Max predicts almost six times the reference value.','LightGBM 的边缘幅值与 GPEC 相差不到 0.003 µT，GPT Max 给出的数值接近参考值的六倍。'],
      ['Both models expect a stronger edge than core response. Both substantially underestimate the edge amplitude.','两个模型预测的边缘响应均强于芯部，但都大幅低估了边缘幅值。']
    ],
    S03:[
      ['Does the growth rate tell the whole story?','增长率能完整描述演化吗？'],
      ['Magnetic energy / JOREK','磁能与 JOREK 之比'],['Time after observation (ms)','观测结束后时间 (ms)'],['Growth rate · s⁻¹','增长率 · s⁻¹'],2,
      ['LightGBM predicts the growth rate closely, yet overshoots final energy by 35%. GPT Max ends below half the JOREK energy.','LightGBM 的增长率预测接近参考值，末时刻磁能却高出约 35%。GPT Max 给出的末态磁能低于 JOREK 的一半。'],
      ['Both estimates of the growth rate are close to JOREK. The final energy ratios are 0.996 and 1.037.','两个模型的增长率都接近 JOREK 的结果，末时刻磁能比分别为 0.996 和 1.037。']
    ]
  };
  const contexts={S01:['q₀ = 2.61 · n = 3','q₀ = 1.84 · n = 2'],S02:['q₀ = 2.04 · n = 1','q₀ = 2.45 · n = 1'],S03:['η = 6.75 × 10⁻⁷','η = 1.308 × 10⁻⁶']};
  const ab=['A','B'];
  const caseFor=(t,i)=>D.cases[t+'-'+ab[i]];
  function pairInfo(t,index){
    const c=caseFor(t,index);
    return c.shot?'MAST #'+c.shot+' · '+compact(c.time)+' ms':({S01:'DCON',S02:'GPEC',S03:'JOREK'})[t]+' · '+contexts[t][index];
  }
  const axisName=x=>typeof x==='number'?fmt(x,4):({'Loops':l('Loops','磁通环'),'Core':l('Core','芯部'),'Edge':l('Edge','边缘')})[x]||(x.includes('psi')?'ψ':'nₑ');
  const paths=(xy,X,Y)=>xy.map(([x,y],i)=>(i?'L':'M')+X(x).toFixed(2)+' '+Y(y).toFixed(2)).join('');
  const clean=n=>Number(n.toPrecision(7));
  // Charts retain the original abscissae. Keyboard and pointer inspection
  // snaps to a measured x value and never interpolates a model prediction.
  function plot(el,{id,sets,xlabel,ylabel,domain,xticks,guide,bars=false,area=false,training=false}){
    const keys=Object.keys(sets),samples=sets[keys[0]],small=el.clientWidth<420;
    const w=Math.max(220,el.clientWidth),h=training?(small?235:274):(small?196:218);
    const a=small?45:53,b=w-14,c=12,d=h-48;
    const cats=samples.map(p=>p[0]);
    let x0=bars?-.5:Math.min(...Object.values(sets).flat().map(p=>p[0]));
    let x1=bars?cats.length-.5:Math.max(...Object.values(sets).flat().map(p=>p[0]));
    if(training){x0=0;x1=cats.length-1;}
    const vals=Object.values(sets).flat().map(p=>p[1]);
    const high=Math.max(...vals),low=bars?0:Math.min(...vals);
    let [min,max]=domain||[Math.max(0,low-.12*(high-low)),high+.12*(high-low)];
    if(high===low&&!domain){max=high+.5;min=low-.5;}
    if(low<0&&!domain)min=low-.1*(high-low);
    const X=x=>a+((bars||training?cats.indexOf(x):x)-x0)/(x1-x0)*(b-a);
    const Y=y=>d-(y-min)/(max-min)*(d-c);
    const xValues=xticks||((bars||training)?cats:Array.from({length:5},(_,i)=>x0+(x1-x0)*i/4));
    const text=(x,y,s,anchor='start',cls='')=>'<text class="'+cls+'" x="'+x+'" y="'+y+'" text-anchor="'+anchor+'">'+esc(s)+'</text>';
    const grid=(x,y,r,t)=>'<path d="M'+x+' '+y+' L'+r+' '+t+'" class="s-grid"/>';
    let lines='',frame='',defs='';
    for(let i=0;i<=4;i++){
      const val=clean(min+(max-min)*i/4),y=Y(val);
      frame+=grid(a,y,b,y)+text(a-8,y+3,fmt(val,3),'end');
    }
    for(const val of xValues){
      const x=X(val);
      frame+=grid(x,c,x,d)+text(x,d+17,axisName(val),'middle');
    }
    // Anchor labels at their x position even on narrow screens.
    frame+=text((a+b)/2,h-5,xlabel,'middle','s-axis');
    if(guide!==undefined)frame+='<path d="M'+a+' '+Y(guide)+'H'+b+'" class="s-guide"/>';
    keys.forEach((key,i)=>{
      const data=sets[key],hue=color(key);
      if(bars){
        const bar=Math.min(28,(b-a)/cats.length*.7/keys.length);
        data.forEach(([x,y])=>{
          lines+='<rect x="'+(X(x)+bar*(i-keys.length*.5)+1)+'" y="'+Y(y)+'" width="'+(bar-2)+'" height="'+Math.max(0,d-Y(y))+'" rx="2.5" fill="'+hue+'" opacity=".93"/>';
        });
        return;
      }
      const path=paths(data,X,Y),dash=key==='Last observation'||(training&&key==='GPT Max');
      if(area){
        defs+='<linearGradient x1="0" y1="0" x2="0" y2="1" id="glow-'+id+'"><stop stop-color="'+hue+'" stop-opacity=".38"/><stop offset="1" stop-color="'+hue+'" stop-opacity=".02"/></linearGradient>';
        lines+='<path fill="url(#glow-'+id+')" d="'+path+'L'+b+' '+d+'H'+a+'Z"/>';
      }
      lines+='<path fill="none" stroke="'+hue+'" stroke-width="'+(dash?1.35:area?1.5:2.25)+'" stroke-linecap="round" stroke-linejoin="round" '+(dash?'stroke-dasharray="5 4"':'')+' d="'+path+'"/>';
      if(!dash&&data.length<24)data.forEach(([x,y])=>{
        const r=(data.length<5?4.2:3.2)-(i===2?.6:0);
        lines+=key==='Reference'?'<rect x="'+(X(x)-r)+'" y="'+(Y(y)-r)+'" width="'+(2*r)+'" height="'+(2*r)+'" rx="1" fill="'+hue+'"/>':
          '<circle cx="'+X(x)+'" cy="'+Y(y)+'" r="'+r+'" fill="#0a1321" stroke="'+hue+'" stroke-width="1.8"/>';
      });
    });
    el.innerHTML='<div class="s-yaxis">'+ylabel+'</div><div class="s-graph" role="slider" tabindex="0" aria-label="'+esc(ylabel+' · '+xlabel)+'" aria-valuemin="0" aria-valuemax="'+(cats.length-1)+'"><svg role="presentation" viewBox="0 0 '+w+' '+h+'"><defs>'+defs+'</defs>'+frame+'<g class="s-curves">'+lines+'</g><g class="s-cursor" visibility="hidden"></g></svg><div class="s-tooltip" hidden></div></div>';
    const box=el.querySelector('.s-graph'),tooltip=box.querySelector('.s-tooltip'),cross=box.querySelector('.s-cursor');
    let index=0;
    function inspect(n,visible=true){
      index=clamp(n,0,cats.length-1);
      const x=cats[index],u=X(x),rows=[];
      let cursor='<line x1="'+u+'" x2="'+u+'" y1="'+c+'" y2="'+d+'" stroke="#c2e0f583" stroke-dasharray="2 2"/>';
      for(const key of keys){
        const hit=sets[key].find(p=>p[0]===x);
        if(!hit)continue;
        rows.push([key,fmt(hit[1],6)]);
        if(!bars)cursor+='<circle cx="'+u+'" cy="'+Y(hit[1])+'" r="4" fill="'+color(key)+'" stroke="#09121d" stroke-width="1.4"/>';
      }
      const tag=axisName(x);
      box.setAttribute('aria-valuenow',index);box.setAttribute('aria-valuetext',[tag,...rows.map(([k,v])=>seriesName(k)+' '+v)].join(' · '));
      if(!visible)return;
      cross.innerHTML=cursor;cross.setAttribute('visibility','visible');
      tooltip.innerHTML='<b>'+tag+'</b>'+rows.map(([k,v])=>'<div><span style="color:'+color(k)+'">'+seriesName(k)+'</span><strong>'+v+'</strong></div>').join('');
      tooltip.hidden=false;
      tooltip.style.left=clamp(u+(u>w*.55?-tooltip.offsetWidth-10:10),0,w-tooltip.offsetWidth)+'px';
    }
    function point(e){
      const boxRect=box.getBoundingClientRect(),pos=(e.clientX-boxRect.left)/boxRect.width*w;
      let best=0;
      for(let i=1;i<cats.length;i++)if(Math.abs(X(cats[i])-pos)<Math.abs(X(cats[best])-pos))best=i;
      inspect(best);
    }
    function clear(){tooltip.hidden=true;cross.setAttribute('visibility','hidden');}
    box.addEventListener('pointermove',point);box.addEventListener('pointerdown',point);
    box.addEventListener('focus',()=>inspect(index));box.addEventListener('blur',clear);
    box.addEventListener('pointerleave',e=>{if(e.pointerType!=='touch')clear();});
    box.addEventListener('keydown',e=>{
      if(e.key==='Escape'){clear();return;}
      if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;
      e.preventDefault();
      inspect(e.key==='End'?cats.length-1:e.key==='Home'?0:index+(e.key==='ArrowLeft'?-1:1));
    });
    inspect(0,false);
  }
  const stories=$('stories'),study=$('study-lab');
  let task='E03',onScreen=false,hover=false,interacting=false;
  let stop=document.documentElement.classList.contains('still'),total=0,previousTime=0,raf=0;
  const cycle=12500;
  function paintPair(){
    const t=task,meta=about[t],wave=['E06','E07'].includes(t);
    let domain;
    if(t==='E01')domain=[0,1];
    if(wave){
      const data=ab.flatMap((_,i)=>caseFor(t,i).series['HM10/T'].map(p=>p[1]));
      const hi=Math.max(...data),lo=Math.min(...data);
      domain=[Math.floor((lo-(hi-lo)*.08)*10)/10,Math.ceil((hi+(hi-lo)*.08)*10)/10];
    }
    ab.forEach((part,i)=>{
      const sets=caseFor(t,i).series;
      const pointRange=Object.values(sets)[0];
      const ticks=t==='E01'?[10,20,50,100]:t==='E02'?[1,3,6,9,12]:t==='S01'?pointRange.filter((_,j)=>j%2===0).map(d=>d[0]):undefined;
      let y=l(...meta[1]);
      if(t==='E04')y=i?l('Ion temperature (eV)','离子温度 (eV)'):l('Electron temperature (eV)','电子温度 (eV)');
      plot($('study-plot-'+part),{id:t+part,sets,xlabel:l(...meta[2]),ylabel:y,domain,xticks:ticks,guide:t==='E01'?.5:undefined,bars:['E05','S02'].includes(t),area:wave});
    });
  }
  function pair(){
    const t=task,meta=about[t],key=t[0]==='E'?'MAST':({S01:'DCON',S02:'GPEC',S03:'JOREK'})[t];
    for(const b of $('story-picker').children)b.setAttribute('aria-pressed',String(b.dataset.task===t));
    $('story-label').textContent=title(t)+'  /  '+key;
    $('story-title').textContent=l(...meta[0]);
    $('story-legend').innerHTML=legend(Object.keys(caseFor(t,0).series));
    $('story-grid').innerHTML=ab.map((letter,i)=>{
      const rec=caseFor(t,i);
      const values=rec.values.map((n,j)=>{
        const k=models[j];
        const v=t==='E06'?n+tMode():t==='E07'?(n?l('Yes','是'):l('No','否')):n.toFixed(meta[4]);
        return '<div style="--c:'+color(k)+'"><dt>'+seriesName(k)+'</dt><dd>'+v+'</dd></div>';
      }).join('');
      function tMode(){return l('-mode',' 模');}
      return '<article class="story-card" data-case="'+t+'-'+letter+'"><div class="s-source"><b>'+letter+'</b><span>'+pairInfo(t,i)+'</span></div><div class="study-plot" id="study-plot-'+letter+'"></div><div class="s-metric">'+l(...meta[3])+'</div><dl class="s-values">'+values+'</dl><p>'+l(...meta[i+5])+'</p></article>';
    }).join('');
    paintPair();
  }
  function autoplay(){
    const btn=$('story-play');
    const label=stop?l('Play case studies','自动切换案例'):l('Pause case studies','暂停切换案例');
    btn.title=label;btn.setAttribute('aria-label',label);btn.innerHTML=icon(stop?'play':'pause');
    $('story-progress').style.transform='scaleX('+(stop?0:total/cycle)+')';
    tick();
  }
  function selectTask(t,manual){
    task=t;total=0;
    if(manual)stop=true;
    pair();autoplay();
  }
  function next(dir,user=true){
    const n=tasks.indexOf(task);
    selectTask(tasks[(n+dir+tasks.length)%tasks.length],user);
  }
  function renderStories(){
    const play=l('Play case studies','自动切换案例');
    stories.innerHTML='<div id="story-picker" class="task-atlas" role="group" aria-label="'+l('Choose a task for paired case studies','选择对照案例的任务')+'">'+tasks.map(t=>'<button data-task="'+t+'" title="'+title(t)+'" aria-label="'+title(t)+'">'+A.taskFigure(t)+'</button>').join('')+'</div>'+
      '<div class="story-inner"><div class="story-top"><div><span id="story-label" class="mono"></span><h3 id="story-title"></h3></div><div class="story-controls">'+button('story-prev',l('Previous task','上一个任务'),'chevron')+button('story-play',play,'play')+button('story-next',l('Next task','下一个任务'),'chevron')+'</div></div><div class="s-legend" id="story-legend"></div><div id="story-grid"></div><div class="story-tail"><span>'+l('20 selected cases · Hover, tap or use the arrow keys to inspect samples.','20 个精选案例 · 悬停、轻触或用方向键查看采样值。')+'</span><button id="story-explore" class="text-link">'+l('Explore more examples','查看更多样例')+icon('go')+'</button></div><span id="story-progress" aria-hidden="true"></span></div>';
    A.watchTaskFigures($('story-picker'));
    $('story-picker').addEventListener('click',e=>{
      const b=e.target.closest('button');if(!b)return;
      selectTask(b.dataset.task,true);
      const charts=stories.querySelector('.story-inner');
      if(charts.getBoundingClientRect().top>innerHeight*.47||innerWidth<=780)charts.scrollIntoView({block:'start'});
    });
    $('story-picker').addEventListener('keydown',e=>{
      if(!['ArrowRight','ArrowLeft','Home','End'].includes(e.key))return;
      e.preventDefault();
      if(e.key==='Home'||e.key==='End')selectTask(e.key==='Home'?tasks[0]:tasks.at(-1),true);
      else next(e.key==='ArrowRight'?1:-1);
      $('story-picker').querySelector('[aria-pressed=true]').focus({preventScroll:true});
    });
    $('story-prev').onclick=()=>next(-1);
    $('story-next').onclick=()=>next(1);
    $('story-play').onclick=()=>{stop=!stop;hover=interacting=false;autoplay();};
    $('story-explore').onclick=()=>{
      const sel=$('pred-task');
      sel.value=task;sel.dispatchEvent(new Event('change'));
      $('prediction-examples').scrollIntoView({block:'start'});
      sel.focus({preventScroll:true});
    };
    const grid=$('story-grid');
    grid.addEventListener('pointerenter',e=>{if(e.pointerType==='mouse')hover=true;});
    grid.addEventListener('pointerleave',()=>{hover=false;tick();});
    grid.addEventListener('focusin',()=>{interacting=true;});
    grid.addEventListener('focusout',()=>{interacting=false;tick();});
    grid.addEventListener('pointerdown',()=>{stop=true;autoplay();});
    pair();autoplay();
  }
  function step(now){
    raf=0;
    if(!onScreen||stop||document.hidden||hover||interacting||document.querySelector('dialog[open]')){
      previousTime=0;return;
    }
    if(previousTime)total+=Math.min(100,now-previousTime);
    previousTime=now;
    if(total>=cycle)next(1,false);
    $('story-progress').style.transform='scaleX('+total/cycle+')';
    tick();
  }
  function tick(){if(!raf&&onScreen&&!stop&&!document.hidden)raf=requestAnimationFrame(step);}
  new IntersectionObserver(entries=>{onScreen=entries[0].isIntersecting;tick();},{threshold:.3}).observe(stories);
  // This illustration encodes counts only. The apparent orbit is a layout,
  // independent of plasma geometry and the coordinates in the case plots.
  const sources=['MAST','DCON','GPEC','JOREK'],rays=['#b6a5ff','#6ce8d7','#ffc181','#7bbcff'];
  const groups=tasks.map((t,i)=>({t,n:count(t),source:Math.max(0,i-6)}));
  const samples=groups.flatMap(({n,source},i)=>Array.from({length:n},(_,j)=>({i,source,a:Math.PI*2*j/n})));
  let focus=-1,fieldVisible=false,fieldTime=0,drawAt=0,fieldRequest=0;
  let still=document.documentElement.classList.contains('still');
  const canvas=document.createElement('canvas');
  canvas.setAttribute('aria-hidden','true');canvas.id='source-orbit';
  const ctx=canvas.getContext('2d');
  function orbit(now=0){
    const w=canvas.clientWidth,h=canvas.clientHeight;
    if(!w||!h)return;
    const dpr=Math.min(2,devicePixelRatio||1);
    if(canvas.width!==Math.round(w*dpr)||canvas.height!==Math.round(h*dpr)){
      canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);
    }
    ctx.setTransform(dpr,0,0,dpr,w*dpr/2,h*dpr/2);
    ctx.clearRect(-w/2,-h/2,w,h);
    const unit=Math.min(w/5.98,h/4.65);
    const phase=fieldTime*.00017;
    const light=ctx.createRadialGradient(0,0,unit,0,0,unit*2.54);
    const accent=focus<0?'#9972ff':rays[focus];
    light.addColorStop(0,accent+'04');light.addColorStop(.5,accent+'28');light.addColorStop(1,accent+'00');
    ctx.save();ctx.scale(1,.8);ctx.fillStyle=light;ctx.fillRect(-w/2,-h,h*3,h*2);ctx.restore();
    ctx.globalCompositeOperation='lighter';
    for(const {i,source,a} of samples){
      const angle=a+phase*(.6+i*.09),v=3*angle-2.5*phase+i*Math.PI/5;
      const r=unit*(2.03+.54*Math.cos(v)),z=.41*unit*Math.sin(v);
      const x=r*Math.cos(angle),y=r*Math.sin(angle)*.68+z;
      const depth=.5+.5*Math.sin(angle+.24);
      const size=(.7+depth*.69)*Math.min(1.3,w/430)*(i>6?1.24:1);
      ctx.fillStyle=rays[source];
      ctx.globalAlpha=focus<0||source===focus?.54+.45*depth:.081;
      ctx.beginPath();ctx.arc(x,y,size,0,Math.PI*2);ctx.fill();
    }
    ctx.globalAlpha=1;ctx.globalCompositeOperation='source-over';
  }
  function animateField(time){
    fieldRequest=0;
    if(!fieldVisible||still||document.hidden||document.querySelector('dialog[open]')){drawAt=0;return;}
    if(time-drawAt>=40){fieldTime+=drawAt?Math.min(110,time-drawAt):0;drawAt=time;orbit();}
    startField();
  }
  function startField(){
    if(!fieldRequest&&fieldVisible&&!still&&!document.hidden)fieldRequest=requestAnimationFrame(animateField);
  }
  const galaxy=new IntersectionObserver(entries=>{fieldVisible=entries[0].isIntersecting;if(fieldVisible){orbit();startField();}});
  function emphasize(i){
    focus=i;
    const selected=groups.filter(g=>i<0||g.source===i);
    const total=selected.reduce((sum,g)=>sum+g.n,0);
    $('source-n').textContent=format(total);
    $('source-label').textContent=i===-1?l('questions','道题'):sources[i];
    [...$('source-list').children].forEach((el,j)=>el.setAttribute('aria-pressed',String(j===focus)));
    orbit();
  }
  function renderSources(){
    const descriptions=[
      l('451 experimental discharges','451 次实验放电'),
      l('Ideal MHD stability','理想磁流体稳定性'),
      l('Response to coil perturbations','线圈扰动下的等离子体响应'),
      l('Tearing-mode evolution','撕裂模演化')
    ];
    $('data-sources').innerHTML='<div id="source-disk"><div class="source-amount"><strong id="source-n"></strong><span id="source-label"></span></div><p>'+l('One point per question. Select a source to highlight it.','每个光点代表一道题。选择来源即可高亮。')+'</p></div>'+
      '<div class="source-detail"><div id="source-list" role="group" aria-label="'+l('Question sources','题目来源')+'">'+sources.map((key,i)=>{
        const total=groups.reduce((n,g)=>n+(g.source===i?g.n:0),0);
        return '<button style="--c:'+rays[i]+'" data-set="'+i+'"><b>'+key+'</b><span><em>'+(i?tasks[i+6]:'E01–E07')+'</em>'+descriptions[i]+'</span><strong>'+format(total)+'</strong></button>';
      }).join('')+'</div></div>'+
      '<div class="study-methods">'+[
        [l('Zero-shot language models','零样本大模型'),l('Each model sees only the question. The evaluator checks the response format and requested dimensions before scoring a response.','每个模型只看到题面。评分前，评测器检查回答格式和所需维度。')],
        [l('Supervised models','监督学习模型'),l('Linear models, LightGBM and an MLP use features from the same inputs. Five test folds hold out whole discharges, equilibrium families or parameter combinations.','线性模型、LightGBM 和多层感知机从相同输入提取特征。五折测试按完整放电、平衡态家族或参数组合划分。')],
        [l('Scoring','计分'),l('Each task combines its component scores on a 0–100 scale. Invalid answers incur a penalty. The overall score gives each of the ten tasks equal weight.','每项任务将各分量汇总为 0–100 分，无效回答会受罚。总分对十项任务等权平均。')]
      ].map(([h,p],i)=>'<div><span class="mono">0'+(i+1)+'</span><h3>'+h+'</h3><p>'+p+'</p></div>').join('')+'</div>';
    $('source-disk').prepend(canvas);
    $('source-list').onclick=e=>{
      const b=e.target.closest('button');if(b)emphasize(+b.dataset.set===focus?-1:+b.dataset.set);
    };
    emphasize(focus);galaxy.observe(canvas);
  }
  let view=0,rankTask='',inspectTask='E05',budget=5;
  const trio=['GPT Max','LightGBM','DeepSeek max'];
  const scores=t=>t?D.scores[t]:D.means.map((score,j)=>[score,D.valid[j]]);
  const f2=n=>n.toFixed(2);
  const mean=n=>n.reduce((a,b)=>a+b,0)/n.length;
  function ranking(t){
    const data=scores(t),n=t?count(t):1595;
    const rows=data.map(([score,valid],j)=>({j,score,valid,k:all[j]})).sort((a,b)=>b.score-a.score);
    const family=t?D.families[t]:[0,1].map(j=>mean(tasks.map(k=>D.families[k][j])));
    const baseline=rows.find(r=>r.j>=6),delta=data[1][0]-baseline.score;
    const head=t?title(t):l('Ten-task mean','十项等权均值');
    return '<div class="rank-wrap"><div class="rank-list"><div class="rank-row rank-h"><span>'+l('Configuration','配置')+'</span><span>0 – 100</span><span>'+l('Score','分数')+'</span><span>'+l('Valid','有效回答')+'</span></div>'+
      rows.map(({j,score,valid,k},i)=>'<div data-rank="'+j+'" class="rank-row" style="--c:'+color(k)+';--delay:'+i*40+'ms"><strong>'+seriesName(k)+'</strong><span class="rank-bar" aria-hidden="true"><i style="width:'+score+'%"></i></span><b>'+f2(score)+'</b><small>'+format(valid)+' / '+format(n)+'</small></div>').join('')+
      '</div><aside class="rank-note"><span class="s-kicker">'+head+'</span><strong>'+f2(data[1][0])+' <small>/ 100</small></strong>'+
      '<p>'+l('GPT Max scores '+f2(Math.abs(delta))+' points '+(delta<0?'below':'above')+' '+seriesName(baseline.k)+', the leading supervised model.','GPT Max 比最高分的监督模型 '+seriesName(baseline.k)+(delta<0?' 低 ':' 高 ')+f2(Math.abs(delta))+' 分。')+'</p>'+
      '<div class="study-families"><div><span>GPT</span><b>'+f2(family[0])+'</b></div><div><span>DeepSeek</span><b>'+f2(family[1])+'</b></div></div>'+
      '<p class="note">'+l('Each family mean covers three reasoning settings. Differences use unrounded scores.','每个大模型家族取三档推理强度的均值。分差使用取整前的数值计算。')+'</p></aside></div>'+
      '<p class="study-explain">'+l('Six zero-shot settings and three supervised models. Each supervised model uses the full training pool available in each fold. Valid shows the number of valid answers out of all questions in the selection.','六档零样本大模型与三种监督模型。监督模型每折使用全部可用训练组。“有效回答”列表示有效回答数与所选范围内总题数。')+'</p>';
  }
  function drawLearning(){
    const t=inspectTask,el=$('training-plot');
    if(view!==1||!el)return;
    const sets={};
    D.learning[t].forEach((curve,i)=>{sets[all[i+6]]=curve.map(([x,y])=>[x,y]);});
    sets['GPT Max']=sets.Linear.map(([x])=>[x,D.scores[t][1][0]]);
    const max=10*Math.ceil(Math.max(...Object.values(sets).flat().map(v=>v[1]))/10);
    plot(el,{id:'learn-'+t,sets,xlabel:l('Mean training groups per fold','每折平均训练组数'),ylabel:l('Score','分数'),
      domain:[0,max],training:true});
  }
  function training(t){
    return '<div class="training-wrap"><div><div class="s-legend">'+legend([...all.slice(6),'GPT Max'])+'</div><div class="study-plot" id="training-plot"></div></div>'+
      '<aside class="rank-note"><label class="s-kicker" for="training-size">'+l('Training groups per fold','每折训练组数')+'</label>'+
      '<strong id="group-value"></strong><input type="range" min="0" max="5" step="1" id="training-size" value="'+budget+'"><div id="group-results"></div></aside></div>'+
      '<p class="study-explain">'+l('The chart spaces all six training sizes equally. The first five show the mean and standard deviation across three subsampling seeds. The final size uses the full training pool in each fold. The dashed line marks GPT Max.','横轴等距排列六档训练规模。前五档展示三组抽样种子的均值与标准差，最后一档使用全部可用训练组，只有一次结果。虚线表示 GPT Max 的分数。')+'</p>';
  }
  function budgetView(){
    const t=inspectTask,curves=D.learning[t],x=curves[0][budget][0];
    const label=t.startsWith('E')?l('discharges','次放电'):t==='S03'?l('parameter pairs','组参数对'):l('families','个平衡态家族');
    $('training-size').setAttribute('aria-valuetext',compact(x)+' '+label);
    $('group-value').innerHTML=compact(x)+' <small>'+label+'</small>';
    const items=curves.map((curve,i)=>[all[i+6],...curve[budget].slice(1)]);
    items.push(['GPT Max',D.scores[t][1][0],null]);
    $('group-results').innerHTML=items.map(([k,s,sd])=>'<div><span style="color:'+color(k)+'">'+seriesName(k)+'</span><b>'+f2(s)+(sd===null?'':' ± '+f2(sd))+'</b></div>').join('');
  }
  function component(key){
    const names={
      ap_skill:['Precision skill','平均精度技能分'],brier_skill:['Brier skill','Brier 技能分'],alarm:['Alarm','预警'],time:['Time to disruption','距破裂时间'],
      lcfs:['Boundary','边界'],magnetic_axis:['Magnetic axis','磁轴'],shape:['Shape','形状'],ip:['Current','电流'],
      electron:['Electron profiles','电子剖面'],ion:['Ion profiles','离子剖面'],
      channel:['Channel','通道'],gap:['Time interval','时间区间'],group:['Diagnostic group','诊断组'],
      matched:['Stability','稳定性'],deltaW:['Minimum energy','最小势能'],mode:['Mode structure','模结构'],
      deltaB_T:['Magnetic field','磁场'],xi_m:['Displacement','位移'],Phi_res_T:['Resonant field','共振场'],strength:['Amplitudes','幅值'],
      psi:['Flux','磁通'],u:['Stream function','流函数'],energy:['Energy','能量'],growth:['Growth rate','增长率']
    };
    return l(...names[key]);
  }
  function table(head,rows){
    return '<div class="study-scroll"><table class="study-table"><thead><tr>'+head.map(x=>'<th scope="col">'+x+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr><th scope="row">'+row[0]+'</th>'+row.slice(1).map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
  }
  function details(t){
    const parts=D.components[t],cf=D.confusion[t],phys=D.boundary[t];
    let html='';
    if(parts){
      html+='<h4>'+l('What contributes to the score?','哪些指标构成任务得分？')+'</h4>'+
        table([l('Component','分量'),l('Weight','权重'),...trio.map(seriesName)],
          [...parts[0].map(([key,w],i)=>[component(key),Math.abs(w-1/3)<1e-6?'⅓':compact(100*w)+'%',...parts.map((cols,j)=>{
            const val=cols[i][2];
            return '<span class="pts" style="--c:'+color(trio[j])+';--p:'+val+'%">'+f2(val)+'</span>';
          })]),[l('Weighted score','加权分数'),'100%',...trio.map(k=>f2(D.scores[t][all.indexOf(k)][0]))]])+
        '<p class="study-explain">'+l('The evaluator weights component scores before rounding. Zero includes performance at or below the reference level.','评分器先对各分量加权，再对结果取整。低于或等于基准水平的分量均记为零分。')+'</p>';
    }
    if(cf){
      const labels=t==='S01'?[l('Stable','稳定'),l('Unstable','不稳定')]:t==='E06'?[l('L-mode','L 模'),l('H-mode','H 模')]:[l('No ELM','无 ELM'),l('ELM','有 ELM')];
      html+='<h4>'+l('Classifications on valid answers','有效回答的分类结果')+'</h4><div class="cf-grid">'+trio.map(k=>{
        const m=cf[k],n=m.reduce((a,b)=>a+b);
        return '<div class="cf-case" style="--c:'+color(k)+'"><b>'+seriesName(k)+' <span>'+n+' / '+count(t)+'</span></b>'+
          table([l('True ↓ / Pred. →','真实 ↓ / 预测 →'),...labels],labels.map((v,i)=>[v,m[2*i],m[2*i+1]]))+'</div>';
      }).join('')+'</div><p class="study-explain">'+l('Rows give true classes and columns give predictions. The counts exclude invalid responses. Scoring counts each invalid response as a miss for its true class.','行表示真实类别，列表示模型预测。此表仅统计有效回答。计算得分时，无效回答计作真实类别的漏判。')+'</p>';
    }
    if(t==='E01'){
      html+='<h4>'+l('Average precision at each horizon','各预警时距的平均精度')+'</h4>'+
        table([l('Horizon','时距'),l('Event rate','事件率'),...trio.map(seriesName)],
          D.warning['GPT Max'].map(([ms,p],i)=>[ms+' ms',compact(p*100)+'%',...trio.map(k=>D.warning[k][i][2].toFixed(3))]));
    }
    if(phys){
      html+='<h4>'+l('Boundary distance in millimeters','边界距离（毫米）')+'</h4>'+
        table([l('Model','模型'),l('Valid','有效数'),l('Mean','均值'),'P25',l('Median','中位数'),'P75','P90'],
          Object.entries(phys).map(([k,[n,...v]])=>[seriesName(k),n,...v.map(x=>x.toFixed(1))]))+
        '<p class="study-explain">'+l('Distances are calculated for valid answers. Lower values indicate closer agreement with the reference boundary.','仅对有效回答计算距离。数值越小，预测边界越接近参考边界。')+'</p>';
    }
    return '<div class="score-detail">'+html+'</div>';
  }
  function renderStudy(){
    const labels=[l('Compare models','模型对比'),l('Learning curves','学习曲线'),l('Score breakdown','评分明细')];
    study.innerHTML='<div class="study-tools"><div class="segmented" role="group" id="study-views" aria-label="'+l('Result view','结果视图')+'">'+labels.map(s=>'<button>'+s+'</button>').join('')+'</div>'+
      '<label><span class="sr-only">'+l('Task for comparison','选择对比任务')+'</span><select id="study-task"></select></label></div><div id="study-content"></div>';
    function refresh(){
      const sel=$('study-task'),t=view===0?rankTask:inspectTask;
      sel.innerHTML=(view===0?'<option value="">'+l('All tasks · mean','所有任务 · 均值')+'</option>':'')+
        tasks.map(k=>'<option value="'+k+'">'+title(k)+'</option>').join('');
      sel.value=t;
      $('study-content').innerHTML=[ranking,training,details][view](t);
      if(view===1){
        $('training-size').oninput=e=>{budget=+e.target.value;budgetView();};
        drawLearning();budgetView();
      }
    }
    A.switcher('study-views',i=>{view=i;refresh();},view);
    $('study-task').onchange=e=>{
      const t=e.target.value;
      rankTask=t;if(t)inspectTask=t;refresh();
    };
  }
  const render=()=>{renderStories();renderSources();renderStudy();};
  render();
  const sizes=new WeakMap();
  const resize=new ResizeObserver(entries=>{
    for(const {target,contentRect} of entries){
      if(sizes.get(target)===contentRect.width)continue;
      sizes.set(target,contentRect.width);
      if(target===stories)paintPair();
      else if(target===canvas)orbit();
      else drawLearning();
    }
  });
  [stories,study,canvas].forEach(el=>resize.observe(el));
  window.addEventListener('fua:lang',render);
  const resume=()=>{tick();startField();};
  document.addEventListener('visibilitychange',resume);
  document.querySelectorAll('dialog').forEach(d=>d.addEventListener('close',resume));
  new MutationObserver(()=>{
    const flag=document.documentElement.classList.contains('still');
    if(still===flag)return;
    stop=still=flag;autoplay();startField();orbit();
  }).observe(document.documentElement,{attributes:true,attributeFilter:['class']});
})();
