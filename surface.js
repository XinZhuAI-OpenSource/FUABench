/* Interactive axisymmetric reconstruction of the recorded 32-point boundary.
 * CPU canvas path works without WebGL, hardware acceleration or a network.
 * Perspective-projected 3D mesh, backface rejection and depth-sorted facets. */
(() => {
  'use strict';
  const {$,clamp,switcher}=window.FUA;
  const pane=$('surface'),stage=$('orbit'),ctx=stage.getContext('2d');
  const pi=Math.PI, sin=Math.sin,cos=Math.cos;
  const resetYaw=-.29,resetPitch=.46, eye=8;
  let yaw=resetYaw,pitch=resetPitch,closed=false,frame=null,run=null;
  let w=0,h=0,drag=null,paintId=0;
  const meshInk=Array.from({length:161},(_,i)=>{
    const a=i/160;
    const r=Math.floor(7+31*a+125*a**5),g=Math.floor(50+205*a),b=Math.floor(77+154*a+19*a**3);
    return 'rgb('+r+','+g+','+b+')';
  });
  function stroke(path,color,size=1,dash=[]){
    if(!path.length)return;
    ctx.beginPath();ctx.moveTo(path[0].x,path[0].y);
    for(let k=1;k<path.length;k++)ctx.lineTo(path[k].x,path[k].y);
    ctx.strokeStyle=color;ctx.lineWidth=size;ctx.setLineDash(dash);ctx.stroke();ctx.setLineDash([]);
  }
  function draw(){
    paintId=0;
    if(!pane.open||!frame||!w||!h)return;
    ctx.clearRect(0,0,w,h);
    const sinP=sin(pitch),cosP=cos(pitch);
    const size=Math.min(w*.304,(h-66)*.34),mx=w*.50,my=h*.516;
    const project=(r,z,a)=>{
      const x=r*sin(a),d=r*cos(a);
      const depth=d*cosP+z*sinP, k=size*eye/(eye-depth);
      return {x:mx+x*k,y:my-(z*cosP-d*sinP)*k,d:depth};
    };
    // Faint meridians serve as spatial guides. No magnetic field is inferred.
    const detail=Array.from({length:121},(_,i)=>i*pi/60);
    for(const r of [1.48,1.60]){
      stroke(detail.map(a=>project(r,0,a)),r>1.5?'#3a778477':'#79d0d25c',.85,r>1.5?[1.2,4]:[]);
    }
    for(let j=0;j<72;j++){
      const a=j*pi/36+yaw;
      stroke([project(1.57,0,a),project(j%6?1.61:1.65,0,a)],j%6?'#54969a65':'#99ced5b3',.9);
    }
    stroke([project(0,-1.32,0),project(0,1.32,0)],'#87c7cf74',1,[2,5]);
    if(frame.geo.some(x=>x===null)){
      ctx.font='14px Geist,monospace';ctx.textAlign='center';ctx.fillStyle='#deeaf0';
      ctx.fillText(window.FUA.trans('Boundary unavailable'),w/2,h/2);
      return;
    }
    const shape=Array.from({length:32},(_,i)=>({r:frame.geo[2*i],z:frame.geo[2*i+1]}));
    const start=closed?0:pi*.255,end=pi*2-start,segments=closed?80:60;
    const angles=Array.from({length:segments+1},(_,i)=>start+(end-start)*i/segments+yaw);
    const nodes=angles.map(a=>shape.map(p=>project(p.r,p.z,a)));
    const faces=[];
    for(let i=0;i<32;i++){
      const k=(i+1)%32,u=shape[i],v=shape[k];
      const dr=v.r-u.r,dz=v.z-u.z,len=Math.hypot(dr,dz);
      if(len<.00001)continue;
      const nr=-dz/len,nz=dr/len,midR=(u.r+v.r)*.5,midZ=(u.z+v.z)*.5;
      for(let j=0;j<segments;j++){
        const a=(angles[j]+angles[j+1])*.5,sa=sin(a),ca=cos(a);
        const facing=cosP*ca*nr+sinP*nz-(midR*nr+midZ*nz)/eye;
        if(facing<-.001)continue;
        const p=nodes[j][i],q=nodes[j][k],s=nodes[j+1][k],t=nodes[j+1][i];
        const z=(p.d+q.d+s.d+t.d)*.25;
        const lambert=Math.max(0,nr*(ca*.45-sa*.55)+nz*.705);
        const rim=Math.pow(1-clamp(facing),3.2);
        const glint=Math.pow(Math.max(0,nr*(ca*.68-sa*.33)+nz*.65),15);
        const b=.127+.274*lambert+.28*rim+.168*glint+.063*z+.06*midR+.055*(i%4===0);
        const level=Math.round(160*clamp(b));
        faces.push({p,q,s,t,z,ink:meshInk[level],j,i,edge:facing<.10});
      }
    }
    // Flat cut faces make the observed cross-section visible. The interior
    // fill and highlights are illustrative and never supply numerical values.
    if(!closed){
      for(const endIndex of [0,segments]){
        const a=angles[endIndex];
        if((endIndex?-1:1)*sin(a)*cosP<0)continue;
        const center=project(shape.reduce((s,u)=>s+u.r,0)/32,shape.reduce((s,u)=>s+u.z,0)/32,a);
        const gradient=ctx.createRadialGradient(center.x,center.y,0,center.x,center.y,size*.98);
        gradient.addColorStop(0,'#0d5160');gradient.addColorStop(.65,'#0d7176');gradient.addColorStop(1,'#2ecabd');
        for(let i=0;i<32;i++){
          const p=nodes[endIndex][i],q=nodes[endIndex][(i+1)%32];
          faces.push({p,q,s:center,t:null,z:(p.d+q.d+center.d)/3+.003,ink:gradient,i});
        }
      }
    }
    faces.sort((a,b)=>a.z-b.z);
    ctx.lineJoin='round';ctx.lineCap='round';
    for(const {p,q,s,t,ink,j,i,edge} of faces){
      ctx.beginPath();ctx.moveTo(p.x,p.y);ctx.lineTo(q.x,q.y);ctx.lineTo(s.x,s.y);
      if(t)ctx.lineTo(t.x,t.y);
      ctx.closePath();ctx.fillStyle=ink;ctx.fill();
      ctx.strokeStyle=ink;ctx.lineWidth=1;ctx.stroke();
      if(t){
        stroke([p,q],j%4===0?'#a0fff095':'#59f8e442',j%4===0?.96:.52);
        stroke([p,t],edge?'#97fff3b8':i%4===0?'#7cfae98c':'#6dffec40',i%4===0?1:.62);
      }else{
        stroke([p,s],'#5ce4e425',.65);
        stroke([p,q],'#72ffe84a',6);stroke([p,q],'#c0fff4',2);
        ctx.fillStyle='#f0fffb';ctx.beginPath();ctx.arc(p.x,p.y,1.85,0,pi*2);ctx.fill();
      }
    }
    // A shorter front-side reference arc gives a depth cue during rotation.
    const arc=Array.from({length:61},(_,i)=>pi*(i/60-.5));
    stroke(arc.map(a=>project(1.60,0,a)),'#9ae0de70',1,[1.2,4]);
    const anchor=project(1.60,0,yaw);
    if(anchor.d>=0){
      ctx.fillStyle='#ffbb7d';ctx.beginPath();ctx.arc(anchor.x,anchor.y,3,0,pi*2);ctx.fill();
    }
  }
  function schedule(){
    if(!paintId&&pane.open)paintId=requestAnimationFrame(draw);
  }
  function fit(){
    if(!pane.open)return;
    w=stage.clientWidth;h=stage.clientHeight;
    const dpr=clamp(devicePixelRatio,1,2);
    stage.width=Math.round(w*dpr);stage.height=Math.round(h*dpr);
    ctx.setTransform(dpr,0,0,dpr,0,0);
    schedule();
  }
  const statNames=[['Plasma current','kA'],['Inner radius','mm'],['Outer radius','mm'],['On target','ms']];
  const stats=statNames.map(([name])=>{
    const div=document.createElement('div');div.textContent=name;
    const val=document.createElement('b');div.append(val);
    $('surface-stats').append(div);return val;
  });
  function sync(r,f){
    run=r;frame=f;
    if(!pane.open)return;
    const time=f.step+(r.t===4?150:0);
    $('surface-time').textContent=time+' ms';
    const state=$('surface-state');
    state.dataset.state=f.step===0?'initial':f.hit?'hit':'miss';
    state.textContent=f.step===0?'Initial state':f.mask===-2?'Physical failure':f.hit?'All targets met':'Outside tolerance';
    const radii=f.geo.filter((v,i)=>!(i%2));
    const rValues=r.t===1?(radii.some(v=>v===null)?[null,null]:[Math.min(...radii)*1000,Math.max(...radii)*1000]):f.truth.slice(1,3);
    [f.truth[0],...rValues,f.joint].forEach((x,i)=>{
      stats[i].textContent=x===null?'—':x.toFixed([2,1,1,0][i])+' '+statNames[i][1];
    });
    schedule();
  }
  function reset(){
    yaw=resetYaw;pitch=resetPitch;schedule();
  }
  const select=switcher('surface-mode',i=>{closed=i===1;schedule();});
  $('surface-open').addEventListener('click',()=>{
    if(!frame||!run)return;
    reset();select(0);
    $('surface-run').textContent=['T'+run.t,run.agent,run.protocol,run.effort,run.condition,run.initial+' · #'+parseInt(run.shot)+' @ '+run.equilibriumTimeMs+' ms',run.seedSet].join(' · ');
    pane.append($('playback'));pane.showModal();pane.scrollTop=0;
    sync(run,frame);fit();
  });
  pane.addEventListener('close',()=>{
    $('instrument').append($('playback'));drag=null;
    $('surface-open').focus({preventScroll:true});
  });
  $('surface-reset').addEventListener('click',reset);
  stage.addEventListener('pointerdown',ev=>{
    if(!ev.isPrimary||ev.button!==0)return;
    stage.setPointerCapture(ev.pointerId);
    drag={x:ev.clientX,y:ev.clientY,yaw,pitch};
  });
  stage.addEventListener('pointermove',ev=>{
    if(!drag||!stage.hasPointerCapture(ev.pointerId))return;
    yaw=drag.yaw+(ev.clientX-drag.x)*5/w;
    pitch=clamp(drag.pitch+(ev.clientY-drag.y)*3.2/h,-1.53,1.53);
    schedule();
  });
  stage.addEventListener('lostpointercapture',()=>{drag=null;});
  stage.addEventListener('keydown',ev=>{
    if(ev.key==='Home'){ev.preventDefault();reset();return;}
    if(!['ArrowRight','ArrowLeft','ArrowDown','ArrowUp'].includes(ev.key))return;
    ev.preventDefault();
    yaw+=(ev.key==='ArrowRight'?1:ev.key==='ArrowLeft'?-1:0)*.16;
    pitch=clamp(pitch+(ev.key==='ArrowDown'?1:ev.key==='ArrowUp'?-1:0)*.12,-1.53,1.53);
    schedule();
  });
  new ResizeObserver(fit).observe(stage);
  window.FUA.surface=sync;
})();
