/* The gallery and the instrument share one decoder. A card always describes
 * one recorded frame, including its geometry, voltages and scoring mask. */
(() => {
  'use strict';
  const A=window.FUA,{$,l,icon,clamp}=A;
  const ring=$('ring'),track=$('ring-track'),range=$('ring-position'),viewer=$('ring-player');
  const tint=['','#60f2da','#73baff','#c4a6ff','#ffb670'];
  const taskNames=[[],['R','Z'],['Rmin','Rmax','κ'],['Rmin','Rmax','X₁ Δd','X₁ Δψ','X₂ Δd','X₂ Δψ'],['Rmin','Rmax','κ']];
  const symbols={R:'R',Z:'Z',Rmin:'Rmin',Rmax:'Rmax','κ':'κ'};
  const mod=(n,k)=>(n%k+k)%k;
  const W=320,H=218;
  const cards=new Map();
  let visible=false,active=false,paused=document.documentElement.classList.contains('still'),hover=false;
  let selection={},filtered=false,list=[],columns=0,volts=false,pointer=null,row=0,position=0,desired=null;
  let width=0,gap=0,height=0,radius=0,angle=0,side=0,short=false;
  let elapsed=0,last=0,request=0,shown=-1,current=0,loading=0;
  const num=(x,d=0)=>Number.isFinite(x)?x.toFixed(d).replace('-','−'):'—';
  const id=r=>'#'+String(r.id).padStart(3,'0');
  const label=r=>['T'+r.t,r.agent,r.protocol,A.trans(r.effort),A.trans(r.condition),r.initial,r.seedSet].join(' · ');
  const runName=r=>l('Episode '+r.id,'第 '+r.id+' 炮')+' · '+label(r);
  const group=(task)=>{
    // Interleave tasks and agent families in the default view. A library
    // selection always keeps the user's sorted order, including tied scores.
    const tasks=task?[task]:[1,2,3,4],groups=[];
    for(const t of tasks){
      const gpt=A.runs.filter(r=>r.t===t&&r.agent==='GPT');
      const ds=A.runs.filter(r=>r.t===t&&r.agent==='DeepSeek');
      const items=[];
      for(let i=0;i<gpt.length;i++){items.push(gpt[i]);if(i<ds.length)items.push(ds[i]);}
      groups.push(items);
    }
    const output=[];
    for(let i=0;i<groups[0].length;i++)for(let j=0;j<groups.length;j++)output.push(groups[j][i]);
    return output;
  };
  function text(ctx,str,x,y,color='#eef7ff',sz=12,align='left',weight=450,max=320){
    ctx.fillStyle=color;ctx.font=weight+' '+sz+'px Geist,monospace';ctx.textAlign=align;
    ctx.fillText(str,x,y,max);
  }
  function line(ctx,x,y,x2,y2,color,width=1){
    ctx.strokeStyle=color;ctx.lineWidth=width;ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x2,y2);ctx.stroke();
  }
  function dot(ctx,x,y,r,color){
    ctx.fillStyle=color;ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fill();
  }
  // Orthographic cutaway of the recorded 32-point poloidal section swept
  // around the symmetry axis. Only the viewing angle is animated.
  const arcs=Array.from({length:35},(_,i)=>{
    const a=Math.PI/2+i*(Math.PI*1.53)/34;
    return [Math.sin(a),Math.cos(a)];
  });
  function shell(c,geo,color,clock){
    if(!geo.every(Number.isFinite)){
      text(c,l('No boundary','边界缺测'),74,99,'#a2b9ca',12,'center');
      return;
    }
    const pitch=.42+.075*Math.sin(clock*.0006),cp=Math.cos(pitch),sp=Math.sin(pitch);
    c.save();c.translate(75,100);
    // A meridian has the true aspect ratio. Use a common scale in all cards.
    const points=new Float32Array(arcs.length*64);
    for(let k=0;k<arcs.length;k++){
      const [s,d]=arcs[k];
      for(let j=0;j<64;j+=2){
        points[k*64+j]=geo[j]*s*46;
        points[k*64+j+1]=(geo[j]*d*sp-geo[j+1]*cp)*46;
      }
    }
    c.globalCompositeOperation='lighter';
    const haze=c.createRadialGradient(0,0,2,0,0,72);
    haze.addColorStop(0,color+'08');haze.addColorStop(.6,color+'1d');haze.addColorStop(1,color+'00');
    c.fillStyle=haze;c.fillRect(-72,-71,144,142);
    c.strokeStyle=color;c.lineWidth=.72;
    function section(k){
      const off=k*64;
      c.moveTo(points[off],points[off+1]);
      for(let j=2;j<64;j+=2)c.lineTo(points[off+j],points[off+j+1]);
      c.closePath();
    }
    // Far and near wireframes, with a bright rim at the cut plane.
    for(const [lo,hi,alpha] of [[0,18,.13],[18,34,.32]]){
      c.globalAlpha=alpha;c.beginPath();
      for(let k=lo;k<hi;k++)section(k);
      c.stroke();
      c.globalAlpha=alpha*.97;c.beginPath();
      for(let j=0;j<64;j+=2){
        for(let k=lo;k<=hi;k++){
          const n=k*64+j;
          if(k===lo)c.moveTo(points[n],points[n+1]);
          else c.lineTo(points[n],points[n+1]);
        }
      }
      c.stroke();
    }
    c.globalAlpha=.66;c.lineWidth=.9;c.beginPath();section(17);section(34);c.stroke();
    c.beginPath();section(0);c.globalAlpha=.84;c.fillStyle=color+'1a';c.fill();c.lineWidth=1.85;c.stroke();
    c.strokeStyle='#ddfbff';c.lineWidth=.59;c.stroke();
    c.restore();
  }
  function prepare(card,frames){
    card.frames=frames;card.el.dataset.ready="true";
    // Use the complete trace for each sparkline, preserving missing samples.
    card.lines=frames[0].truth.map((_,i)=>{
      const domain=frames.flatMap(f=>[f.truth[i],f.target[i]]).filter(Number.isFinite);
      const low=Math.min(...domain),high=Math.max(...domain),span=Math.max(high-low,i===0?10:.0001);
      const x0=i?157:114,w=i?146:190,h=i?10:31,top=i?0:176;
      const x=k=>x0+w*k/Math.max(1,frames.length-1);
      const y=v=>top+h*(.5-(v-(high+low)*.5)/span);
      function path(key){
        const p=new Path2D();let on=false;
        frames.forEach((f,k)=>{
          const v=f[key][i];
          if(!Number.isFinite(v)){on=false;return;}
          if(on)p.lineTo(x(k),y(v));else p.moveTo(x(k),y(v));on=true;
        });
        return p;
      }
      return {actual:path('truth'),target:path('target'),x,y};
    });
    card.vmax=Math.max(1,...frames.flatMap(f=>f.v.map(v=>Math.abs(v))));
    card.last=-1;
  }
  const isGood=(frame,i)=>frame.mask>=0&&!!(frame.mask&(1<<i));
  function chart(c,card,frame,i,yOffset){
    const v=frame.truth[i],p=card.lines[i],color=tint[card.run.t];
    c.save();c.translate(0,yOffset);
    if(card.run.steps){
      c.lineJoin='round';c.lineWidth=i?.95:1.25;
      c.strokeStyle='#abc3d5';c.setLineDash(i?[2,3]:[4,3]);c.stroke(p.target);c.setLineDash([]);
      c.strokeStyle=i?color+'ab':color;c.stroke(p.actual);
      if(!i)line(c,p.x(frame.step),173,p.x(frame.step),210,'#e1f5ff77',1);
    }
    if(Number.isFinite(v)){
      dot(c,p.x(frame.step),p.y(v),i?2.1:4,color+'66');
      dot(c,p.x(frame.step),p.y(v),i?1.25:2.4,'#ffffff');
    }
    c.restore();
  }
  function draw(card,force=false){
    const {ctx:c,run:r,frames}=card,color=tint[r.t];
    const clock=elapsed+(r.id*739)%12000;
    const step=frames?Math.min(r.steps,Math.floor((clock%12600)/12000*(r.steps+1))):0;
    if(!force&&step===card.last)return;
    card.last=step;card.el.dataset.step=step;
    const f=frames?.[step];
    c.clearRect(0,0,W,H);
    c.fillStyle=card.shade;c.fillRect(0,0,W,H);
    c.fillStyle=color+'22';c.beginPath();c.roundRect(13,10,32,21,5);c.fill();
    text(c,'T'+r.t,29,21.5,color,13,'center',650);
    text(c,r.agent+' · '+r.protocol,54,21,'#f3f8ff',13,'left',650);
    text(c,(r.steps?r.initial+' ':'')+'#'+parseInt(r.shot),157,21,'#b9cfdd',11.7,'left',500,r.steps?85:53);
    text(c,f?(r.steps?'+'+step+' ms':l('Initial only','仅有初态')):'···',305,21,color,r.steps?13:11.6,'right',550,r.steps?62:84);
    line(c,15,39,305,39,'#98bfd52a');
    if(!f){
      text(c,card.failed?l('Open to retry','点开重试'):l('Loading trace…','正在加载轨迹…'),160,108,'#b3c8d6',13,'center');
      return;
    }
    shell(c,f.geo,color,clock);
    if(volts){
      card.names.forEach((k,j)=>{
        const v=f.v[j],y=53+16.5*j,mid=228;
        text(c,k,151,y,'#bfd3df',11.6);
        line(c,201,y,255,y,'#62859e59',3);
        line(c,mid,y-4,mid,y+4,'#6c889c',1);
        if(Number.isFinite(v))line(c,mid,y,mid+26*v/card.vmax,y,color,4);
        text(c,Number.isFinite(v)?num(v)+' V':'—',305,y,'#f5f9ff',11.7,'right',500,49);
      });
    }else{
      const t=r.t,keys=taskNames[t],h=116/keys.length;
      keys.forEach((key,j)=>{
        const i=j+1,v=f.truth[i],small=t===3;
        const y=47+(j+.5)*h-(small?0:9);
        const digits=key==='κ'?3:small?0:1;
        const unit=key.endsWith('ψ')?' µWb/rad':key==='κ'?'':' mm';
        const val=Number.isFinite(v)?num(v,digits)+unit:'—';
        dot(c,152,y,2.65,f.mask<0||v===null?'#718391':isGood(f,i)?'#64efd4':'#ffad70');
        text(c,symbols[key]||key,160,y,'#b5cad8',small?11.5:13);
        text(c,val,305,y,v===null?'#839dae':'#f1f8ff',small?11.6:13.5,'right',550,small?97:105);
        if(!small)chart(c,card,f,i,y+10);
      });
    }
    line(c,15,167,305,167,'#98bfd529');
    text(c,'Ip  /  kA',15,181,'#a6becf',11.5);
    text(c,num(f.truth[0],1),14,201,color,20,'left',600);
    if(r.steps)chart(c,card,f,0,0);
    else text(c,l('No executed steps','未执行控制步'),305,192,'#b2c6d6',12,'right');
  }
  function make(run,index){
    const el=document.createElement('button'),canvas=document.createElement('canvas');
    el.type='button';el.className='roll';el.tabIndex=-1;
    el.style.setProperty('--tint',tint[run.t]);
    el.dataset.id=run.id;el.dataset.index=index;
    el.setAttribute('aria-label',runName(run));el.setAttribute('aria-haspopup','dialog');
    canvas.setAttribute('aria-hidden','true');canvas.width=W*2;canvas.height=H*2;
    el.innerHTML='<span class="card-play">'+icon(run.steps?'play':'eye')+'</span>';
    el.prepend(canvas);
    const ctx=canvas.getContext('2d');ctx.scale(2,2);ctx.textBaseline='middle';
    const shade=ctx.createLinearGradient(10,0,290,180);
    shade.addColorStop(0,tint[run.t]+'1d');shade.addColorStop(.6,'#06111b27');shade.addColorStop(1,tint[run.t]+'0c');
    const card={el,ctx,shade,run,index,names:A.channelNames(run),last:-1};
    cards.set(index,card);track.append(el);draw(card,true);
    return card;
  }
  // Start at the center and load only cards still in the viewport. A long
  // drag never queues a download of every episode crossed on the way.
  function fill(){
    if(!visible||pointer?.moved)return;
    const queue=[...cards.values()].filter(c=>!c.frames&&!c.loading&&!c.failed).sort((a,b)=>a.distance-b.distance);
    while(loading<3&&queue.length){
      const c=queue.shift();loading++;c.loading=true;
      A.traceById(c.run.id).then(frames=>{
        if(cards.get(c.index)===c)prepare(c,frames);
      }).catch(()=>{c.failed=true;}).finally(()=>{
        loading--;c.loading=false;
        if(cards.get(c.index)===c)draw(c,true);
        fill();
      });
    }
  }
  const center=()=>mod(Math.round(position),columns);
  const selectedIndex=()=>Math.min(list.length-1,center()*2+row);
  function counter(){
    const next=selectedIndex();
    if(next===shown)return;
    shown=next;
    range.value=center();
    const pos=(center()+1)+' / '+columns;
    $('ring-page').textContent=pos;
    range.setAttribute('aria-valuetext',pos+' · '+runName(list[next]));
    ring.setAttribute('aria-label',l('Drag or use arrow keys to rotate. Enter opens ','拖动或按方向键旋转，按回车打开')+runName(list[next]));
    for(const [i,c] of cards)c.el.classList.toggle('chosen',i===next);
  }
  function arrange(){
    if(!visible||!columns)return;
    const span=ring.clientWidth,depth=clamp(span*1.03,1000,3200);
    const keep=new Set();
    for(let n=Math.round(position)-side;n<=Math.round(position)+side;n++){
      if(short&&(n<0||n>=columns))continue;
      const col=mod(n,columns);
      for(let k=0;k<2;k++){
        const index=col*2+k;
        if(index>=list.length||keep.has(index))continue;
        const shift=list.length===1?0:k&&innerWidth>750&&columns>3?.20:0;
        const a=(n-position+shift)*angle;
        if(Math.abs(a)>1.29)continue;
        const x=radius*Math.sin(a),z=radius*(Math.cos(a)-1);
        if((Math.abs(x)-width*.64)*depth/(depth-z)>span*.5)continue;
        const y=list.length===1?0:(k-.5)*(height+gap);
        keep.add(index);
        const c=cards.get(index)||make(list[index],index);
        c.distance=Math.abs(n-position)+.2*k;
        c.el.style.transform='translate(-50%,-50%) translate3d('+x.toFixed(2)+'px,'+y.toFixed(2)+'px,'+z.toFixed(2)+'px) rotateY('+a.toFixed(4)+'rad)';
        c.el.style.opacity=String(Math.min(1,1.14-.54*Math.abs(a)));
        c.el.classList.toggle('chosen',index===selectedIndex());
      }
    }
    for(const [index,c] of cards)if(!keep.has(index)){cards.delete(index);c.el.remove();}
    counter();fill();
  }
  function dimensions(){
    // Measure one card with no transform to keep the cylinder aligned at zoom.
    const probe=document.createElement('div');probe.className='roll';track.append(probe);
    width=probe.offsetWidth;height=probe.offsetHeight;probe.remove();
    gap=clamp(innerWidth*.01,10,18);
    const span=ring.clientWidth;
    const depth=clamp(span*1.03,1000,3200);
    track.style.perspective=depth+'px';
    radius=Math.max(span*.92,(width+gap)*2.6);
    angle=(width+gap)/radius;
    side=Math.max(1,Math.ceil(span/(width*1.24)));
    short=columns<=2*side+1;
    position=mod(position,columns);
    if(short)position=clamp(position,0,columns-1);
    arrange();
  }
  function moveTo(value,user=true){
    if(columns<2)return;
    if(user){active=true;autoDelay=0;}
    if(short)value=mod(Math.round(value),columns);
    if(paused||Math.abs(value-position)>2.2){
      position=value;desired=null;arrange();
    }else desired=value;
    wake();
  }
  function advance(dir){moveTo(Math.round(desired??position)+dir);}
  function showNotes(){
    const note=$('ring-note');
    const key=volts?l('Seven requested voltages in V, rounded for display. Bars share a scale within each episode.','七路电压指令以 V 为单位，预览值取整，同一炮内各路共用量程。'):
      l('T1 shows the magnetic axis. T2 and T4 show the boundary radii and elongation. T3 adds primary and secondary X-point position and flux errors to the radii.','T1 显示磁轴位置，T2 和 T4 显示内外半径与拉长比，T3 显示内外半径及主、副 X 点的位置与磁通误差。');
    note.innerHTML='<b>'+l('Reading a card.','预览说明')+'</b> '+key+' '+
      l('Each cutaway uses the recorded plasma boundary. The solid trace is true plasma current, the dashed line the target. Time is elapsed since the simulation started.','每张剖视图由该炮记录的等离子体边界绘制。底部实线为真实等离子体电流，虚线为目标值。时间为仿真已运行时长。')+
      (volts?'':' <span class="ring-good">●</span> '+l('within tolerance','达标')+'  <span class="ring-bad">●</span> '+l('outside tolerance','未达标'))+
      '  <b>—</b> '+l('unavailable','缺测');
  }
  function renderFigures(){
    for(const b of $('ring-tasks').children)b.innerHTML=A.taskFigure(b.dataset.task);
    A.watchTaskFigures($('ring-tasks'));
  }
  function labels(){
    const filterKeys=['t','agent','protocol','effort','condition','initial','seedSet','status'];
    const summary=filterKeys.filter(k=>selection[k]).map(k=>{
      if(k==='t')return 'T'+selection[k];
      if(k==='status')return A.trans(A.status[selection[k]]);
      return A.trans(selection[k]);
    });
    if(selection.sort&&selection.sort!=='Episode ID')summary.push(A.trans(selection.sort));
    if(!summary.length)summary.push(l('All tasks','全部任务'));
    $('ring-selection').textContent=summary.join(' · ')+' / '+l(list.length+' episode'+(list.length===1?'':'s'),list.length+' 炮');
    $('ring-all').hidden=!filtered;
    $('ring-all').innerHTML=icon('reset')+l('Show all','显示全部');

    const n=list.length;
    $('ring-count').textContent=(filtered?l('Filtered · ','已筛选 · '):'')+l(n+' episode'+(n===1?'':'s'),n+' 炮实验');
    const b=$('ring-motion');
    b.title=l(paused?'Play gallery':'Pause gallery',paused?'播放画廊':'暂停画廊');
    b.setAttribute('aria-label',b.title);b.innerHTML=icon(paused?'play':'pause');
    $('ring-library').querySelector('span').textContent=l(filtered?'Edit filters':'Filter episodes',filtered?'修改筛选':'筛选实验');
    $('ring-prev').disabled=$('ring-next').disabled=range.disabled=columns<2;
    for(const c of cards.values()){c.el.setAttribute('aria-label',runName(c.run));draw(c,true);}
    shown=-1;counter();showNotes();
  }
  function choose(items,filter=null){
    for(const c of cards.values())c.el.remove();
    cards.clear();
    list=items;columns=Math.ceil(items.length/2);position=row=0;desired=null;elapsed=0;
    selection=filter||{};filtered=!!filter;
    range.max=columns-1;
    dimensions();labels();wake();
  }
  function inViewer(){
    const r=list[current];
    $('rp-title').textContent='T'+r.t+' · '+r.agent+' · '+r.protocol+' · '+id(r);
    $('rp-count').textContent=l('Episode ','实验 ')+(current+1)+' / '+list.length;
    $('rp-prev').disabled=$('rp-next').disabled=list.length===1;
  }
  function open(index){
    if(pointer?.moved)return;
    current=mod(index,list.length);
    inViewer();
    if(!viewer.open){
      const dock=$('player-dock');dock.style.minHeight=dock.offsetHeight+'px';
      $('rp-dock').append($('player-shell'));
      viewer.showModal();
    }
    viewer.scrollTop=0;
    A.openRecordedEpisode(list[current].id,!!list[current].steps);
  }
  $('rp-prev').addEventListener('click',()=>open(current-1));
  $('rp-next').addEventListener('click',()=>open(current+1));
  viewer.addEventListener('close',()=>{
    A.stopReplay();
    const dock=$('player-dock');dock.append($('player-shell'));dock.style.minHeight='';
    row=current%2;position=Math.floor(current/2);desired=null;active=true;autoDelay=0;
    ring.focus({preventScroll:true});arrange();wake();
  });
  // Re-entering the library restores the exact filter values and sort. The
  // quick task buttons start a fresh selection without changing the archive.
  $('ring-library').addEventListener('click',()=>A.openLibrary(selection));
  A.filteredGallery=(items,filter)=>{
    if(!items.length)return;
    choose(items,filter);
    A.setPressed($('ring-tasks'),Number(filter.t||0)-1);
    ring.focus({preventScroll:true});
    $('gallery').scrollIntoView({block:'start'});
  };
  renderFigures();
  A.setPressed($('ring-tasks'),-1);
  A.switcher('ring-tasks',i=>{
    const t=i+1;
    choose(group(t),{t});
    if(innerWidth<=680||ring.getBoundingClientRect().top>innerHeight*.68)$('gallery').scrollIntoView({block:'start'});
  },null);
  $('ring-all').addEventListener('click',()=>{
    choose(group(0));A.setPressed($('ring-tasks'),-1);
    $('ring-library').focus({preventScroll:true});
  });
  A.switcher('ring-mode',i=>{
    volts=!!i;showNotes();
    for(const c of cards.values())draw(c,true);
  },null);
  function motion(next){
    paused=next;labels();wake();
  }
  $('ring-motion').addEventListener('click',()=>motion(!paused));
  $('ring-prev').addEventListener('click',()=>advance(-1));
  $('ring-next').addEventListener('click',()=>advance(1));
  range.addEventListener('input',()=>moveTo(+range.value));
  ring.addEventListener('keydown',e=>{
    if(e.target!==ring||e.altKey||e.metaKey||e.ctrlKey)return;
    switch(e.key){
      case 'ArrowLeft': advance(-1);break;
      case 'ArrowRight': advance(1);break;
      case 'ArrowDown':case 'ArrowUp':row=e.key==='ArrowDown'?1:0;counter();break;
      case 'Home':moveTo(0);break;
      case 'End':moveTo(columns-1);break;
      case 'Enter':case ' ':open(selectedIndex());break;
      default:return;
    }
    e.preventDefault();
  });
  ring.addEventListener('pointerenter',e=>{hover=e.pointerType==='mouse';});
  ring.addEventListener('pointerleave',()=>{hover=false;wake();});
  let blockClick=false;
  ring.addEventListener('pointerdown',e=>{
    if(!e.isPrimary||e.button!==0)return;
    blockClick=false;desired=null;
    pointer={id:e.pointerId,x:e.clientX,start:position,moved:false};
  });
  ring.addEventListener('pointermove',e=>{
    if(!pointer||e.pointerId!==pointer.id||columns<=1)return;
    const dx=e.clientX-pointer.x;
    if(!pointer.moved&&Math.abs(dx)<6)return;
    if(!pointer.moved){
      ring.setPointerCapture(e.pointerId);pointer.moved=true;blockClick=true;ring.classList.add('dragging');
    }
    const pos=pointer.start-dx/(width+gap);
    position=short?clamp(pos,0,columns-1):pos;arrange();
  });
  function release(e){
    if(!pointer||e.pointerId!==pointer.id)return;
    const moved=pointer.moved;pointer=null;ring.classList.remove('dragging');
    if(moved){moveTo(Math.round(position));fill();}
  }
  window.addEventListener('pointerup',release);
  window.addEventListener('pointercancel',release);
  ring.addEventListener('click',e=>{
    const b=e.target.closest('.roll');
    if(b&&(!blockClick||!e.detail))open(+b.dataset.index);
    blockClick=false;
  });
  let autoDelay=0;
  function frame(now){
    request=0;
    if(!visible||document.hidden||document.querySelector('dialog[open]')){last=0;return;}
    const delta=last?clamp(now-last,0,90):0;last=now;
    if(!paused)elapsed+=delta;
    if(active&&(autoDelay+=delta)>5000){active=false;autoDelay=0;}
    if(desired!==null){
      const diff=desired-position;
      if(paused||Math.abs(diff)<.002){position=desired;desired=null;}
      else position+=diff*(1-Math.exp(-delta/85));
      arrange();
    }else if(!paused&&!active&&!short&&!pointer&&!hover&&!ring.contains(document.activeElement)&&range!==document.activeElement){
      if(innerWidth<=750){
        autoDelay+=delta;
        if(autoDelay>5500){autoDelay=0;moveTo(Math.round(position)+1,false);}
      }else{position+=delta/7800;arrange();}
    }
    if(!paused){
      for(const c of cards.values())if(c.frames&&(!c.paint||now-c.paint>85)){c.paint=now;draw(c);}
      if(!request)request=requestAnimationFrame(frame);
    }else last=0;
  }
  function wake(){
    if(visible&&!request&&!document.hidden)request=requestAnimationFrame(frame);
  }
  new IntersectionObserver(entries=>{
    visible=entries[0].isIntersecting;
    if(visible){arrange();wake();}
    else{cancelAnimationFrame(request);request=last=0;}
  }).observe(ring);
  new ResizeObserver(()=>{if(list.length)dimensions();}).observe(ring);
  let reduced=paused;
  new MutationObserver(()=>{
    const now=document.documentElement.classList.contains('still');
    if(now!==reduced){reduced=now;motion(now);}
  }).observe(document.documentElement,{attributes:true,attributeFilter:['class']});
  document.addEventListener('visibilitychange',wake);
  document.querySelectorAll('dialog').forEach(d=>d.addEventListener('close',wake));
  window.addEventListener('fua:lang',()=>{renderFigures();labels();if(viewer.open)inViewer();});
  document.fonts.ready.then(()=>{for(const c of cards.values())draw(c,true);});
  choose(group(0));
})();
