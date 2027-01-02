/* Each track has its own section navigator. No scroll interception. */
(() => {
  'use strict';
  const A=window.FUA,{$,$$,l,icon,clamp}=A;
  const tracks=$$('.bench-track').map(section=>{
    const nav=section.querySelector('.track-rail'),links=[...nav.querySelectorAll('nav a')];
    const targets=links.map(a=>$(a.hash.slice(1)));
    return {section,nav,links,targets,line:nav.querySelector('.rail-line i'),index:-1};
  });
  let queued=false;
  function locate(){
    queued=false;
    const head=$('mast').offsetHeight;
    for(const row of tracks){
      const {section,nav,links,targets,line}=row;
      const rect=section.getBoundingClientRect();
      if(rect.bottom<=0||rect.top>=innerHeight)continue;
      let index=0;
      targets.forEach((s,i)=>{
        if(s.getBoundingClientRect().top<=head+nav.offsetHeight+Math.min(140,innerHeight*.22))index=i;
      });
      if(index!==row.index){
        row.index=index;
        links.forEach((a,i)=>i===index?a.setAttribute('aria-current','location'):a.removeAttribute('aria-current'));
      }
      line.style.transform='scaleX('+clamp((head-rect.top)/(rect.height-innerHeight+head),0,1)+')';
    }
  }
  function check(){if(!queued){queued=true;requestAnimationFrame(locate);}}
  window.addEventListener('scroll',check,{passive:true});
  window.addEventListener('resize',check);
  const size=new ResizeObserver(check);
  tracks.forEach(r=>size.observe(r.section));
  const reveal=new IntersectionObserver(items=>items.forEach(entry=>{
    if(entry.isIntersecting){
      entry.target.classList.add('just-arrived');
      reveal.unobserve(entry.target);
    }
  }),{rootMargin:'0px 0px -5% 0px'});
  $$('.track-heading,.bench-track .section-head,.bench-track .split-heading,.bench-track .method-diagram,.bench-track .starts').forEach(el=>reveal.observe(el));
  // Draw each starting boundary in the same R-Z coordinate system, from the
  // unadvanced frame of a real episode. The times describe the source discharge.
  const starts=$('starts');
  const snapshots=['I1','I2','I3','I4'].map(key=>A.runs.find(r=>r.initial===key));
  starts.innerHTML=snapshots.map(r=>'<button data-equilibrium="'+r.initial+'" aria-haspopup="dialog"><svg class="outline-geo" viewBox="0 0 58 74" aria-hidden="true"><path d="M1 37h56M29 2v70" stroke="#67859a66" stroke-dasharray="2 3"/><path class="shape-path"/></svg><span><strong>'+r.initial+' <span>#'+parseInt(r.shot)+'</span></strong><small>'+r.equilibriumTimeMs+' ms · '+(r.t===4?'T4':'T1–T3')+'</small></span>'+icon('chevron')+'</button>').join('');
  const language=()=>{
    [...starts.children].forEach((button,i)=>{
      const r=snapshots[i],label=r.initial+' · #'+parseInt(r.shot)+' @ '+r.equilibriumTimeMs+' ms';
      button.title=l('Browse episodes from ','查看该初态的实验 ')+label;
      button.setAttribute('aria-label',button.title);
    });
    check();
  };
  language();window.addEventListener('fua:lang',language);
  starts.addEventListener('click',e=>{
    const b=e.target.closest('button');
    if(b)A.openLibrary({initial:b.dataset.equilibrium});
  });
  const onView=new IntersectionObserver(items=>{
    if(!items.some(e=>e.isIntersecting))return;
    onView.disconnect();
    snapshots.forEach(async(r,index)=>{
      const svg=starts.children[index].querySelector('svg');
      try{
        const {geo}= (await A.traceById(r.id))[0];
        if(!geo.every(Number.isFinite))throw Error();
        let path='';
        for(let i=0;i<geo.length;i+=2)path+=(i?'L':'M')+(29+(geo[i]-.8)*27).toFixed(2)+' '+(37-geo[i+1]*27).toFixed(2);
        svg.querySelector('.shape-path').setAttribute('d',path+'Z');
      }catch{svg.hidden=true;}
    });
  },{rootMargin:'80px'});
  onView.observe(starts);
})();
