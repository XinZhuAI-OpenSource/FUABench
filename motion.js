/* A conceptual view only. The two numerical canvases are in replay.js. */
(() => {
  'use strict';
  const {$,$$,icon,switcher,clamp}=FUA;
  const root=document.documentElement;
  const preference=matchMedia('(prefers-reduced-motion: reduce)');
  const scene=$('scene'), machine=$('machine'), sky=$('space'), sparks=$('particles');
  const space=sky.getContext('2d'), dots=sparks.getContext('2d');
  const images=$$('.model'), pins=$('pins'), note=$('annotation');
  const content=[
    [ [47,26,'Central solenoid','The CS channel drives this coil. A change in the magnetic flux induces a current in the plasma.'],
      [72,50,'Confined plasma','A tokamak uses magnetic fields to confine a ring of hot, electrically charged gas. Agents must keep several properties within tolerance at the same time.'],
      [31,80,'Poloidal field coils','Five pairs of coils help adjust the position and shape of the plasma. Each pair receives one shared voltage request.'] ],
    [ [29,50,'Plasma current','In the first three tasks, the target current is 400 kA. In T4, the agent has to follow a ramp from 320 to 500 kA.'],
      [74,33,'Magnetic confinement','The illustration traces stylized paths around a torus. The episode player below shows the actual simulated plasma boundary in cross-section.'] ],
    [ [43,25,'Coil assembly','Toroidal field coils surround the plasma chamber. The agent commands the central solenoid, five pairs of poloidal field coils and the vertical stabilization circuit.'],
      [65,78,'Vertical stabilization','T1 disables the built-in vertical stabilizer. In T2–T4, an internal controller assists the agent with vertical stabilization.'] ]
  ];
  let view=0,paused=preference.matches,visible=true,raf=0,previous=0,time=0;
  let w=0,h=0,sw=0,sh=0,hovered=null;
  const TAU=Math.PI*2;
  let randSeed=7781;
  const random=()=>((randSeed=randSeed*16807%2147483647)-1)/2147483646;
  const field=Array.from({length:465},()=>[random(),random(),random(),random(),random()]);
  const flow=Array.from({length:210},()=>[random()*TAU,random()*TAU,.12+random()*.47,.43+random()*1.07,random()]);
  function resize(canvas,ctx){
    const ratio=clamp(devicePixelRatio,1,1.8);
    const {width,height}=canvas.getBoundingClientRect();
    canvas.width=Math.round(width*ratio);canvas.height=Math.round(height*ratio);
    ctx.setTransform(ratio,0,0,ratio,0,0);return [width,height];
  }
  function fit(){
    [sw,sh]=resize(sky,space);
    [w,h]=resize(sparks,dots);
    draw();
    if(hovered)position(hovered);
  }
  function background(){
    const c=space;
    c.clearRect(0,0,sw,sh);
    const rect=machine.getBoundingClientRect(),base=sky.getBoundingClientRect();
    const ox=rect.left-base.left+w*.5,oy=rect.top-base.top+h*.5;
    c.save();
    // Sparse, slow-moving dust and faint orbital reference arcs.
    for(const [a,b,r,p,k] of field){
      const x=(a*sw+time*(k+.12)*1.7)%sw,y=b*sh+Math.sin(p*8+time*.15)*5;
      const f=clamp(1-Math.hypot((x-ox)/(w*1.12),(y-oy)/(h*.86)),.018,1);
      const size=.28+r*r*.97;
      c.globalAlpha=(.31+.31*r+.19*Math.sin(9*p+time*k))*f;
      c.fillStyle=k>.8?'#ffba7a':'#a3eef6';
      c.beginPath();c.arc(x,y,size,0,TAU);c.fill();
      if(r>.96){
        c.globalAlpha*=.24;
        c.beginPath();c.arc(x,y,size*2,0,TAU);c.fill();
      }
    }
    c.translate(ox,oy);
    c.rotate(-.27);
    for(const i of [0,1,2]){
      c.globalAlpha=[.2,.08,.12][i];
      c.strokeStyle=i===0?'#60f6e0':'#83c9ef';
      c.lineWidth=.7;
      c.setLineDash(i===1?[2,6]:[]);
      c.beginPath();c.ellipse(0,0,(.565+i*.046)*w,(.205+i*.046)*h,0,-Math.PI*.83,Math.PI*1.01);c.stroke();
      const u=time*(.127+i*.048)+i*2.49+.07;
      const x=Math.cos(u)*(.565+i*.046)*w,y=Math.sin(u)*(.205+i*.046)*h;
      c.globalAlpha=.55;
      c.fillStyle=i===1?'#ffb477':'#7deedc';
      c.beginPath();c.arc(x,y,1.8,0,TAU);c.fill();
    }
    c.restore();
  }
  function draw(){
    background();
    const c=dots;
    c.clearRect(0,0,w,h);
    if(view===2 || !w) return;
    const angular=view===0?[28,15,6.59]:[32,19,5.72];
    const [e,t,s]=angular;
    const se=Math.sin(e*TAU/360),ce=Math.cos(e*TAU/360),st=Math.sin(t*TAU/360),ct=Math.cos(t*TAU/360);
    const focal=13.4;
    function project(a,zeta,d){
      const r=1.486+.785*d*Math.cos(zeta+.30*Math.sin(zeta)), z=1.09*d*Math.sin(zeta);
      const x=r*Math.cos(a),y=r*Math.sin(a);
      const f=w*focal/(s*(focal+y*ce-z*se)),yp=y*se+z*ce;
      return [w*.5+(x*ct-yp*st)*f,h*.5-(x*st+yp*ct)*f];
    }
    c.lineCap='round';
    c.globalCompositeOperation='lighter';
    for(const [a0,p0,d,velocity,glow] of flow){
      const theta=a0+time*velocity;
      const alpha=view===1?1:clamp((-Math.sin(theta)+.025)*5);
      if(alpha===0) continue;
      c.strokeStyle=glow<.13?'#7bfad0':glow>.87?'#fcf7c1':'#b4fffa';
      const radius=view===1?d:.86*d;
      c.lineWidth=.5+glow*.8;
      const tw=p0+theta*(1.45-d*.61);
      c.beginPath();
      for(let j=0;j<=8;j++){
        let u=(j-8)*.013*velocity;
        const [x,y]=project(theta+u,tw+u*1.2,radius);
        if(j===0)c.moveTo(x,y);else c.lineTo(x,y);
      }
      c.globalAlpha=alpha*glow*.23;c.stroke();
      const [x,y]=project(theta,tw,radius);
      c.fillStyle=c.strokeStyle;c.globalAlpha=alpha*(.12+glow*.54);
      c.beginPath();c.arc(x,y,.32+glow*.64,0,TAU);c.fill();
      if(glow>.88) {
        c.globalAlpha=alpha*.16;c.beginPath();c.arc(x,y,2.3,0,TAU);c.fill();
      }
    }
    c.globalAlpha=1;c.globalCompositeOperation='source-over';
  }
  function tick(now){
    if(!paused&&visible&&!document.hidden) {
      if(!previous || now-previous>=32){
        time+=previous?Math.min(now-previous,72)*.001:0; previous=now;
        draw();
      }
      raf=requestAnimationFrame(tick);
    }
  }
  function run(){
    cancelAnimationFrame(raf);previous=0;
    if(!paused && visible && !document.hidden)raf=requestAnimationFrame(tick);
  }
  function motion(value){
    paused=value;
    const label=(paused?'Resume':'Pause')+' background motion';
    root.classList.toggle('still',paused);
    const btn=$('motion');
    btn.setAttribute('aria-label',label);btn.title=label;
    btn.innerHTML=icon(paused?'play':'pause');
    run();
  }
  function close(focus=false){
    note.hidden=true;
    if(hovered){hovered.setAttribute('aria-expanded','false');if(focus) hovered.focus({preventScroll:true});}
    hovered=null;
  }
  function position(el){
    const {left,top,width,height}=scene.getBoundingClientRect(),point=el.getBoundingClientRect();
    const x=point.left-left+20,y=point.top-top+20;
    note.style.left=clamp(x>width*.52?x-note.offsetWidth-26:x+26,13,width-note.offsetWidth-13)+'px';
    const offset=w<510?(y>height*.5?-note.offsetHeight-18:25):-note.offsetHeight*.44;
    note.style.top=clamp(y+offset,18,height-note.offsetHeight-63)+'px';
  }
  switcher('views',index=>{
    close();view=index;
    images.forEach((el,i)=>{
      el.classList.toggle('current',index===i);
      el.setAttribute('aria-hidden',String(index!==i));
    });
    pins.replaceChildren();
    for(const [x,y,title,text] of content[index]){
      const el=document.createElement('button');
      el.type='button';el.className='pin';
      el.style.left=x+'%';el.style.top=y+'%';
      el.title=title;el.setAttribute('aria-label','Learn about '+title.toLowerCase());
      el.setAttribute('aria-controls','annotation');el.setAttribute('aria-expanded','false');
      el.innerHTML=icon('plus');
      el.addEventListener('click',()=>{
        if(hovered===el){close();return;}
        close();hovered=el;el.setAttribute('aria-expanded','true');
        note.querySelector('h3').textContent=title;note.querySelector('p').textContent=text;
        note.hidden=false;position(el);
      });
      pins.append(el);
    }
    if(w)draw();
  });
  note.querySelector('button').addEventListener('click',()=>close(true));
  document.addEventListener('click',ev=>{if(hovered&&!pins.contains(ev.target)&&!note.contains(ev.target))close();});
  document.addEventListener('keydown',ev=>{if(ev.key==='Escape'&&hovered)close(true);});
  $('motion').addEventListener('click',()=>motion(!paused));
  preference.addEventListener?.('change',e=>motion(e.matches));
  document.addEventListener('visibilitychange',run);
  const observer=new IntersectionObserver(([item])=>{visible=item.isIntersecting;run();});
  observer.observe($('overview'));
  const boxObserver=new ResizeObserver(fit);
  boxObserver.observe(sky);boxObserver.observe(machine);
  fit();motion(paused);
})();
