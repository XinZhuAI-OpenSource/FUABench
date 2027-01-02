/* Recorded episode viewer. No simulator, network API or client session is involved. */
(() => {
  'use strict';
  const app=window.FUA;
  const {$,icon,switcher,clamp,csv,download,status}=app;
  const names={
    Ip:['Plasma current','kA',15],R:['Axis radius','mm',10],Z:['Axis height','mm',5],
    Rmin:['Inner radius','mm',20],Rmax:['Outer radius','mm',30],kappa:['Elongation','',.08],
    pp:['Primary position error','mm',30],pf:['Primary flux error','µWb/rad',200],
    sp:['Secondary position error','mm',50],sf:['Secondary flux error','µWb/rad',200]
  };
  const fields=[[],['Ip','R','Z'],['Ip','Rmin','Rmax','kappa'],['Ip','Rmin','Rmax','pp','pf','sp','sf'],['Ip','Rmin','Rmax','kappa']];
  const goals=['',
    'Hold 400 kA and keep the magnetic axis within 10 mm of its radial target and 5 mm of its vertical target.',
    'Hold the plasma current, both boundary radii and elongation within tolerance at the same time.',
    'Establish four X-points. Keep both pairs close to their target positions and boundary flux while controlling current and radii.',
    'Follow the current ramp from 320 to 500 kA as the shape changes, then hold all four targets through the flat-top.'
  ];
  const teal='#5ef1d9',gold='#ffb576',muted='#94aabc',grid='#19303d',blue='#83afff';
  const byId=new Map(app.runs.map(r=>[r.id,r]));
  const profiles=new Map(),inflight=new Map();
  const round=(n,d=2)=>Math.round((n+Number.EPSILON)*10**d)/10**d;
  const format=(n,d=2)=>round(n,d).toFixed(d);
  const shotClock=r=>r.t===4?150:0;
  const voltageNames=r=>['CS',...[1,3,5,7,9].map(i=>(r.t===4?'PF':'PS')+i+'–'+(i+1)),'VS'];
  const coilNames=['CS',...Array.from({length:10},(_,i)=>'PF'+(i+1)),'VS'];
  const xTargets=[[.70368,1.30934],[.62747,1.01523],[.62392,-1.01825],[.70334,-1.30857]];
  const selected=id=>byId.get(Number(id));
  function decode(encoded,r){
    const bytes=atob(encoded),N=fields[r.t].length;
    const width=22+2*N+(r.t===4?N:r.t===3?8:0)+64;
    const prev=new Int32Array(width);
    let ptr=0;
    function item(j){
      let v=0,k=0,b;
      do {
        if(ptr>=bytes.length||k>28)throw Error('Invalid trace length');
        b=bytes.charCodeAt(ptr++);v|=(b&127)<<k;k+=7;
      } while(b&128);
      if(!v)return null;
      v--;
      prev[j]+=(v>>>1)^-(v&1);
      return prev[j];
    }
    const list=[];
    const fixed=[null,[400,840,r.shot==='21747_lin'?-5:-15],[400,290,1290,1.8],[400,297.38,1254.55,0,0,0,0]][r.t];
    for(let step=0;step<=r.steps;step++){
      let pos=0;
      const take=(size,scale)=>Array.from({length:size},()=>{
        const x=item(pos++);return x===null?null:x/scale;
      });
      const mask=item(pos++),axis=take(2,10000),v=take(7,100),applied=take(12,10000);
      const truth=take(N,10000),observed=take(N,10000);
      const target=r.t===4?take(N,10000):fixed;
      const xp=r.t===3?take(8,10000):[];
      const geo=take(64,10000);
      const hit=mask===(1<<N)-1, joint=(list.at(-1)?.joint||0)+Number(hit);
      list.push({step,mask,axis,v,applied,truth,observed,target,xp,geo,hit,joint});
    }
    if(ptr!==bytes.length||list.filter(f=>f.hit).length!==r.hits)throw Error('Inconsistent trace');
    return list;
  }
  function fetchTrace(r){
    if(profiles.has(r.id))return Promise.resolve(profiles.get(r.id));
    if(inflight.has(r.id))return inflight.get(r.id);
    const read=encoded=>{
      const rows=decode(encoded,r);
      profiles.set(r.id,rows);
      if(profiles.size>24)profiles.delete(profiles.keys().next().value);
      return rows;
    };
    if(app.embedded)return Promise.resolve().then(()=>read(app.embedded[r.id]));
    // Standalone classic scripts load in file:// as well as on a static web server.
    const job=new Promise((resolve,reject)=>{
      const el=document.createElement('script');
      el.src='assets/records/'+String(r.id).padStart(3,'0')+'.js';
      el.async=true;
      el.onload=()=>{
        try{
          resolve(read(app.traces[r.id]));
        }catch(e){reject(e);}
        finally{delete app.traces[r.id];el.remove();}
      };
      el.onerror=()=>{el.remove();reject(Error('Missing trace file'));};
      document.head.append(el);
    }).finally(()=>inflight.delete(r.id));
    inflight.set(r.id,job);return job;
  }
  app.decode=decode;
  app.traceById=id=>fetchTrace(selected(id));
  app.channelNames=voltageNames;
  let run,frames=[],step=0,variant=0,auto=false,requestNo=0,playToken=0, showObserved=false;
  let startMs=0,startFrame=0,traceMargins=null,series=null,ylims=null,pendingPlay=false;
  const boundary=$('geometry'),signal=$('signal'),trace=$('trace'),slider=$('scrub');
  const visibleValue=n=>n===null?'—':String(round(n,2)).replace('-','−');
  function context(canvas){
    const width=canvas.clientWidth,height=canvas.clientHeight;
    const dpr=Math.min(window.devicePixelRatio||1,2);
    if(canvas.width!==Math.round(width*dpr)||canvas.height!==Math.round(height*dpr)){
      canvas.width=Math.round(width*dpr);canvas.height=Math.round(height*dpr);
    }
    const ctx=canvas.getContext('2d');
    ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,width,height);
    ctx.lineWidth=1;ctx.lineJoin='round';ctx.lineCap='round';ctx.textBaseline='middle';
    ctx.font='11px Geist, monospace';
    return [ctx,width,height];
  }
  function line(c,a,b,x,y,color,width=1,dash=[]){
    c.save();c.strokeStyle=color;c.lineWidth=width;c.setLineDash(dash);
    c.beginPath();c.moveTo(a,b);c.lineTo(x,y);c.stroke();c.restore();
  }
  function dot(c,x,y,r,color){c.fillStyle=color;c.beginPath();c.arc(x,y,r,0,Math.PI*2);c.fill();}
  function label(c,text,x,y,align='center',color=muted){
    c.fillStyle=color;c.textAlign=align;c.fillText(app.trans(text),x,y);
  }
  function drawGeometry(f){
    const [c,w,h]=context(boundary);
    if(w<86||h<64) return;
    const lim=run.t===3?1.47:1.12, sc=Math.min((w-64)/1.86,(h-36)/(2*lim));
    const X=x=>w*.5+8+(x-.81)*sc, Y=y=>(h-6)*.5-y*sc;
    const left=X(-.025),right=X(1.65), top=Y(lim),bottom=Y(-lim);
    for(let i=0;i<7;i++){
      const x=X(i*.25);
      line(c,x,top,x,bottom,i%2?grid:'#1e3c47',.85,[1,4]);
      if(i%2===0)label(c,(i*.25).toFixed(1),x,bottom+14);
    }
    for(let i=-4;i<=4;i++){
      const y=Y(i*.25);
      line(c,left,y,right,y,i===0?'#315160':grid,.9,[2,4]);
      if(!(i%2))label(c,(i*.25).toFixed(1).replace('-','−'),left-9,y,'right');
    }
    label(c,'Z (m)',left-7,top-8,'left');label(c,'R (m)',right,top-8,'right');
    function outline(g,initial){
      if(g.some(x=>x===null))return false;
      c.beginPath();
      for(let i=0;i<64;i+=2){
        if(!i)c.moveTo(X(g[i]),Y(g[i+1]));else c.lineTo(X(g[i]),Y(g[i+1]));
      }
      c.closePath();c.save();
      if(!initial){
        const fill=c.createRadialGradient(X(.79),Y(0),0,X(.79),Y(0),sc*1.04);
        fill.addColorStop(0,'#21989d20');fill.addColorStop(.64,'#1dafa950');fill.addColorStop(1,'#53efda69');
        c.fillStyle=fill;c.fill();c.shadowBlur=11;c.shadowColor='#36eadb9a';
      }
      c.setLineDash(initial?[4,4]:[]);c.strokeStyle=initial?gold:teal;c.lineWidth=initial?1.4:2.15;c.stroke();c.restore();
      if(!initial)for(let i=0;i<64;i+=2)dot(c,X(g[i]),Y(g[i+1]),1.75,'#a8fff0');
      return true;
    }
    if(!outline(f.geo,false))label(c,'Boundary unavailable',w/2,h/2,'center','#dedede');
    outline(frames[0].geo,true);
    if(run.t===3){
      c.strokeStyle=gold;c.lineWidth=1.5;
      for(const [r,z] of xTargets){
        c.beginPath();c.arc(X(r),Y(z),6,0,Math.PI*2);c.stroke();
      }
      for(let i=0;i<8;i+=2)if(f.xp[i]!==null){
        const x=X(f.xp[i]),y=Y(f.xp[i+1]);
        line(c,x-4,y-4,x+4,y+4,'#fff',1.8);line(c,x-4,y+4,x+4,y-4,'#fff',1.8);
      }
    }else if(run.t===1&&f.axis.every(Number.isFinite)){
      c.strokeStyle=gold;c.lineWidth=1.5;c.beginPath();
      c.arc(X(f.target[1]/1000),Y(f.target[2]/1000),7.5,0,Math.PI*2);c.stroke();
      const [r,z]=f.axis;
      const x=X(r),y=Y(z);
      dot(c,x,y,4,'#effffe');dot(c,x,y,2,'#142b31');
      line(c,x-10,y,x+10,y,'#e8fff9',1);line(c,x,y-10,x,y+10,'#e8fff9',1);
    }
    boundary.setAttribute('aria-label','Simulated boundary at '+(f.step+shotClock(run))+' ms. '+
      (f.geo[0]===null?'Boundary unavailable.':run.t===3?f.xp.filter(Number.isFinite).length/2+' valid X-points.':
       run.t===1?'Axis radius '+visibleValue(f.truth[1])+' millimetres, height '+visibleValue(f.truth[2])+' millimetres.':
       'Radii '+visibleValue(f.truth[1])+' and '+visibleValue(f.truth[2])+' millimetres.'));
  }
  // Scalar signals use the reference at the same simulated step. Pair errors
  // already represent RMS distances and have no signed variant.
  function configureSignal(){
    const voltage=variant>=10&&variant<20,joint=variant===40;
    const signed=variant>=20&&variant<30,absolute=variant>=30&&variant<40;
    const j=variant%10;
    const key=fields[run.t][j],pair=run.t===3&&j>2&&!voltage;
    const [signalName,unit,tol]=voltage?[voltageNames(run)[j],'V',null]:joint?['On target','ms',null]:names[key];
    const name=signalName+(signed?' signed error':absolute?' absolute error':'');
    const error=pair||absolute;
    const scalar=(f,v)=>v===null?null:signed?v-f.target[j]:absolute?Math.abs(v-f.target[j]):v;
    const y=frames.map(f=>voltage?f.v[j]:joint?f.joint:scalar(f,f.truth[j]));
    const measure=voltage||joint?[]:frames.map(f=>scalar(f,f.observed[j]));
    const observation=measure.some(Number.isFinite);
    const lower=voltage||joint?[]:frames.map(f=>error?0:(signed?0:f.target[j])-tol);
    const upper=voltage||joint?[]:frames.map(f=>error||signed?tol:f.target[j]+tol);
    const target=voltage?[]:frames.map(f=>joint?f.step:error?tol:signed?0:f.target[j]);
    const coils=[];
    if(voltage){
      const indices=j===0?[0]:j===6?[11]:[2*j-1,2*j];
      for(const i of indices){
        const values=frames.map(f=>f.applied[i]);
        if(coils.length && values.every((v,n)=>v===coils[0].values[n])){
          coils[0].label+='–'+i;
        }else{
          coils.push({label:coilNames[i],values,color:coils.length?gold:blue});
        }
      }
    }
    series={voltage,joint,error,signed,pair,name,unit,tol,observation,measure,lower,upper,target,y,coils};
    const data=[...y,...lower,...upper,...target,...coils.flatMap(s=>s.values),...(showObserved&&observation?measure:[])].filter(Number.isFinite);
    let lo=0,hi=1;
    if(data.length){
      lo=Math.min(...data);hi=Math.max(...data);
      if(voltage){lo=Math.min(lo,0);hi=Math.max(hi,0);}
      if(Math.abs(hi-lo)<.0001){lo-=1;hi+=1;}
    }
    const span=hi-lo;
    ylims=[error||joint?0:lo-span*.116,hi+span*.14];
    const keyEl=$('chart-key');
    const initial=text=>'<span class="initial"><i></i>'+text+'</span>';
    keyEl.innerHTML=voltage?'<span><i></i>Requested</span>'+coils.map((s,k)=>
      '<span class="applied applied-'+k+'"><i></i>'+s.label+' to HFM <b></b></span>').join(''):
      joint?'<span><i></i>Joint tracking time</span>'+initial('Elapsed time'):
      '<span><i></i>'+(pair?'Pair RMS':error||signed?'True error':'True state')+'</span>'+initial(error?'Limit':'Target')+'<span class="band"><i></i>Tolerance</span>';
    if(observation){
      const label=document.createElement('label');
      label.innerHTML='<input type="checkbox">Measured';
      const cb=label.querySelector('input');cb.checked=showObserved;
      cb.addEventListener('change',()=>{
        showObserved=cb.checked;configureSignal();drawTrace();
        $('chart-key').querySelector('input')?.focus({preventScroll:true});
      });
      keyEl.append(label);
    }
    $('request-caption').textContent=voltage?'Select again to reset':'Select a channel';
    [...$('voltages').children].forEach((btn,i)=>btn.setAttribute('aria-pressed',String(variant===10+i)));
    $('series-note').textContent=voltage?'The model requests seven voltages. The chart compares this request with the corresponding inputs sent to HFM.':
      joint?'The solid line counts the milliseconds when every target was met. The dashed line counts all executed milliseconds.':
      pair?'Pair errors are root mean squares. Gaps indicate a missing X-point or an unavailable measurement.':
      signed?'Signed error is the signal minus its reference at that time. Scoring uses the true state.':
      absolute?'Absolute error measures distance from the reference. Scoring uses the true state.':
      'The shaded band marks the scoring tolerance. Enable Measured to see the sensor signal available to the controller.';
  }
  function drawTrace(){
    if(!frames.length||!series)return;
    const [c,w,h]=context(trace);
    if(w<25||h<40)return;
    const {y,measure,observation,lower,upper,target,unit,name,voltage,coils,joint}=series;
    const [low,high]=ylims,span=high-low,top=8,bottom=h-25;
    const start=shotClock(run),n=Math.max(run.steps,1);
    const places=span<1?2:span<15?1:0;
    const vals=Array.from({length:5},(_,i)=>(low+span*i/4).toFixed(places).replace('-','−'));
    const l=9+Math.ceil(Math.max(...vals.map(v=>c.measureText(v).width))),right=w-25;
    traceMargins=[l,right];
    const X=i=>l+(right-l)*(i/n),Y=v=>top+(bottom-top)*(1-(v-low)/span);
    vals.forEach((v,i)=>{
      const py=bottom-(bottom-top)*i/4;
      label(c,v,l-9,py,'right');line(c,l,py,right,py,grid);
    });
    const ticks=run.steps===0?0:Math.min(run.steps,w<410?4:5);
    for(let i=0;i<=ticks;i++){
      const k=ticks?Math.round(i*run.steps/ticks):0;
      const px=X(k);
      line(c,px,top,px,bottom,grid,.92,[2,4]);label(c,String(k+start)+(i===ticks?' ms':''),px,bottom+15);
    }
    function curve(arr,col,size=1.7,dash=[],stairs=false){
      c.save();c.beginPath();c.strokeStyle=col;c.lineWidth=size;c.setLineDash(dash);
      let move=true;
      arr.forEach((v,i)=>{
        if(v===null){move=true;return;}
        if(move){c.moveTo(X(i),Y(v));move=false;}
        else{
          if(stairs)c.lineTo(X(i),Y(arr[i-1]));
          c.lineTo(X(i),Y(v));
        }
      });
      c.stroke();c.restore();
    }
    if(joint){
      curve(target,gold,1.3,[5,4]);
    }else if(!voltage){
      c.beginPath();c.fillStyle='rgba(240,170,107,.092)';
      for(let k=0;k<lower.length;k++)c.lineTo(X(k),Y(lower[k]));
      for(let k=upper.length-1;k>=0;k--)c.lineTo(X(k),Y(upper[k]));
      c.closePath();c.fill();curve(target,gold,1.3,[5,4]);
      if(observation&&showObserved)curve(measure,'#82adffb5',1.05);
    }else{
      line(c,l,Y(0),right,Y(0),'#49617a',1);
      coils.forEach((s,i)=>{
        const v=s.values[step];
        $('chart-key').querySelector('.applied-'+i+' b').textContent=v===null?'—':visibleValue(v)+' V';
        curve(s.values,s.color,1.35,i?[4,2]:[],true);
        if(v!==null)dot(c,X(step),Y(v),3,s.color);
      });
    }
    curve(y,teal,1.75,[],voltage||joint);
    const px=X(step),v=y[step];
    line(c,px,top,px,bottom,'#d1ede883',1.15,[2,3]);
    if(v!==null){dot(c,px,Y(v),8,'#5ef1d92c');dot(c,px,Y(v),4.3,teal);dot(c,px,Y(v),2,'#f2fffe');}
    const value=v===null?'N/A':visibleValue(v)+(unit?' '+unit:'');
    $('trace-value').textContent=value;
    const voice=name+', '+(v===null?'unavailable':value)+' at '+(step+start)+' ms.';
    trace.setAttribute('aria-label',voice+' Click to seek or use the time slider.');
    $('trace-value').title=voice+(!voltage&&!joint?' '+(series.error?'Limit '+series.tol:'Target '+visibleValue(target[step])+' ± '+series.tol)+' '+unit:'');
    if(observation&&showObserved&&measure[step]!==null){
      dot(c,px,Y(measure[step]),2.7,blue);
      $('trace-value').title+=' Measured '+visibleValue(measure[step])+' '+unit+'.';
    }
  }
  function showFrame(i){
    if(!frames.length)return;
    step=clamp(Math.round(i),0,run.steps);
    const f=frames[step];
    slider.value=String(step);
    slider.style.setProperty('--progress',(run.steps?step/run.steps*100:0)+'%');
    slider.setAttribute('aria-valuetext',step+' of '+run.steps+' milliseconds elapsed');
    $('elapsed').textContent=step+' / '+run.steps+' ms';
    $('time-readout').textContent=(run.t===4?'Discharge ':'t = ')+(shotClock(run)+step)+' ms';
    $('prev').disabled=!step;$('next').disabled=step===run.steps;
    [...$('voltages').children].forEach((button,j)=>{
      const v=f.v[j];
      const text=v===null?'—':v>0?'+'+visibleValue(v):visibleValue(v);
      button.querySelector('b').textContent=text;
      button.classList.toggle('negative',v<0);
      button.setAttribute('aria-label','Plot '+button.dataset.name+' voltage. '+(v===null?'No request':text+' V'));
    });
    drawGeometry(f);drawTrace();app.surface(run,f);
  }
  function pause(){
    auto=false;pendingPlay=false;cancelAnimationFrame(playToken);
    $('play').innerHTML=icon('play');$('play').title='Play episode';$('play').setAttribute('aria-label','Play episode');
  }
  function animate(now){
    if(!auto)return;
    const n=startFrame+(now-startMs)*Number($('speed').value)/1000;
    if(n>=run.steps){showFrame(run.steps);pause();return;}
    if(Math.floor(n)!==step)showFrame(Math.floor(n));
    playToken=requestAnimationFrame(animate);
  }
  function play(){
    if(!frames.length){pendingPlay=true;return;}
    if(run.steps===0||auto)return;
    if(step>=run.steps)showFrame(0);
    $('play').innerHTML=icon('pause');$('play').title='Pause episode';$('play').setAttribute('aria-label','Pause episode');
    auto=true;startMs=performance.now();startFrame=step;
    playToken=requestAnimationFrame(animate);
  }
  function seek(i){pause();showFrame(i);}
  function changeSignal(index){variant=index;signal.value=String(index);configureSignal();drawTrace();}
  function setup(){
    const items=fields[run.t],channels=voltageNames(run);
    signal.replaceChildren();
    const scalar=items.slice(0,run.t===3?3:items.length).map(k=>names[k][0]);
    for(const [title,keys,offset] of [['Tracking signals',items.map(k=>names[k][0]),0],['Performance',['Joint tracking time'],40],
      ['Signed error',scalar.map(x=>x+' · signed error'),20],['Absolute error',scalar.map(x=>x+' · absolute error'),30],
      ['Voltage requests and inputs',channels.map(x=>x+' voltage'),10]]){
      const group=document.createElement('optgroup');group.label=title;
      keys.forEach((name,j)=>group.append(new Option(name,String(j+offset))));
      signal.append(group);
    }
    const buttons=$('voltages');buttons.replaceChildren();
    channels.forEach((name,j)=>{
      const b=document.createElement('button');b.dataset.name=name;b.type='button';b.title='Plot '+name+' voltage';
      b.innerHTML='<span>'+name+'</span><b></b>';
      b.addEventListener('click',()=>changeSignal(variant===10+j?0:10+j));
      buttons.append(b);
    });
    $('geom-special').innerHTML=(run.t===3?'<b>×</b> X-points':'<b>⊕</b> Axis')+'<b class="ring">○</b> Target';
    $('geom-special').hidden=![1,3].includes(run.t);
    slider.max=String(run.steps||1);
    for(const id of ['scrub','play','speed']) $(id).disabled=!run.steps;
    const verb=run.steps?'':' Initial state only.';
    const out=run.status==='completed'?'':status[run.status]+' at '+run.steps+' ms.'+verb+' ';
    $('run-note').textContent=(run.featured?'Selected high-performing GPT episode from Appendix D. ':'Episode '+String(run.id).padStart(3,'0')+'. ')+out+
      run.hits+' of '+run.planned+' planned milliseconds meet all targets. '+
      (run.t===4?'Chart time starts at 150 ms. ':'')+'The curves show this episode only.';
    $('run-q').textContent=format(run.q)+'%';
    $('run-goal').textContent=goals[run.t];
    $('run-id').innerHTML='<strong>T'+run.t+' · '+run.agent+'</strong>'+[run.protocol,run.effort,run.condition+' noise',run.initial+' · #'+parseInt(run.shot)+' @ '+run.equilibriumTimeMs+' ms',run.seedSet].map(s=>'<span>'+s+'</span>').join('');
    variant=0;configureSignal();
    $('run-csv').disabled=false;$('surface-open').disabled=false;
    showFrame(pendingPlay?0:run.t===3?Math.max(0,frames.findIndex(f=>f.hit)):Math.floor(run.steps*.38));
  }
  async function loadRun(r,autoplay=false,at=null,highlight=null){
    pause();const token=++requestNo;
    pendingPlay=autoplay;run=r;frames=[];series=null;
    $('player-error').hidden=true;$('player-body').hidden=false;
    $('instrument').setAttribute('aria-busy','true');
    $('run-csv').disabled=true;$('surface-open').disabled=true;
    app.setPressed($('task-tabs'),r.t-1);
    try{
      const data=await fetchTrace(r);
      if(token!==requestNo)return;
      frames=data;setup();
      if(at!==null){
        showFrame(at);
        if(r.t===3){
          if(highlight==='flux')showObserved=true;
          changeSignal(highlight==='flux'?6:5);
        }
        if(at>r.steps)$('run-note').textContent+=' The selected step was never executed. Showing the final recorded state.';
      }
      if(pendingPlay){pendingPlay=false;play();}
    }catch(e){
      if(token!==requestNo)return;
      console.error(e);
      $('player-body').hidden=true;$('player-error').hidden=false;
      $('run-id').textContent='Episode '+r.id;$('run-goal').textContent='';$('run-q').textContent='—';
    }finally{if(token===requestNo)$('instrument').removeAttribute('aria-busy');}
  }
  app.showEpisode=(id,autoplay=false,at=null,highlight=null)=>{
    const r=selected(id);if(!r)return;
    loadRun(r,autoplay,at,highlight);
    if(location.hash!=='#instrument')location.hash='instrument';
    else $('instrument').scrollIntoView({block:'start'});
  };
  app.stopReplay=pause;
  app.openRecordedEpisode=(id,autoplay=true)=>loadRun(selected(id),autoplay,autoplay?null:0);
  switcher('task-tabs',i=>loadRun(app.runs.find(r=>r.t===i+1&&r.featured)),0);
  $('retry').addEventListener('click',()=>loadRun(run));
  $('hero-play').addEventListener('click',()=>{
    if(!run.steps||!$('player-error').hidden)loadRun(app.runs.find(r=>r.t===run.t&&r.featured),true);
    else if(frames.length){seek(0);play();}
    else pendingPlay=true;
  });
  $('play').addEventListener('click',()=>auto?pause():play());
  $('speed').addEventListener('change',()=>{startMs=performance.now();startFrame=step;});
  $('prev').addEventListener('click',()=>seek(step-1));
  $('next').addEventListener('click',()=>seek(step+1));
  slider.addEventListener('input',()=>seek(+slider.value));
  signal.addEventListener('change',()=>changeSignal(+signal.value));
  document.addEventListener('visibilitychange',()=>{if(document.hidden)pause();});
  window.addEventListener('pagehide',pause);
  const jump=event=>{
    if(!traceMargins||!frames.length)return;
    const [a,b]=traceMargins;
    seek((event.clientX-trace.getBoundingClientRect().left-a)/(b-a)*run.steps);
  };
  trace.addEventListener('pointerdown',e=>{ if(!e.isPrimary)return;trace.setPointerCapture(e.pointerId);jump(e); });
  trace.addEventListener('pointermove',e=>{ if(trace.hasPointerCapture(e.pointerId))jump(e); });
  const observer=new ResizeObserver(()=>{if(frames.length){drawGeometry(frames[step]);drawTrace();}});
  observer.observe(boundary);observer.observe(trace);
  document.fonts.ready.then(()=>{if(frames.length)showFrame(step);});
  $('run-csv').addEventListener('click',()=>{
    if(!frames.length)return;
    const namesFor=prefix=>fields[run.t].map(key=>prefix+key+('_'+names[key][1]).replace('µWb/rad','uWb_per_rad').replace(/_$/,''));
    const xpCols=run.t===3?['secondary_upper','primary_upper','primary_lower','secondary_lower'].flatMap(x=>['R','Z'].map(coord=>x+'_'+coord+'_m')):[];
    const header=['step','time_ms','joint_hit','cumulative_joint_ms',...voltageNames(run).map(x=>'requested_'+x.replace('–','_')+'_V'),
      ...coilNames.map(x=>'sent_to_HFM_'+x+'_V'),...namesFor('true_'),...namesFor('measured_'),...namesFor('reference_'),...namesFor('tolerance_'),...xpCols,'initial_equilibrium','shot','seed_set','seed','equilibrium_time_ms'];
    const rows=frames.map(f=>[f.step,shotClock(run)+f.step,f.step?Number(f.hit):null,f.joint,...f.v,...f.applied,...f.truth,...f.observed,...f.target,...fields[run.t].map(k=>names[k][2]),...f.xp,run.initial,run.shot,run.seedSet,run.seed,run.equilibriumTimeMs]);
    download('FUABench-T'+run.t+'-episode-'+run.id+'.csv',csv([header,...rows]));
  });
})();
