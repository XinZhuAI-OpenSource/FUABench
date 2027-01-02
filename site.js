/* Local, framework-free navigation, diagrams and citation controls. */
(() => {
  'use strict';
  const app = window.FUA;
  const $ = id => document.getElementById(id);
  const $$ = selector => [...document.querySelectorAll(selector)];
  const icon = name => '<svg class="ic" aria-hidden="true"><use href="#i-'+name+'"/></svg>';
  const setPressed = (container, active) => {
    [...container.querySelectorAll('button')].forEach((el,index) => el.setAttribute('aria-pressed', String(index === active)));
  };
  const switcher = (id, update, initial=0) => {
    const el=$(id), buttons=[...el.querySelectorAll('button')];
    const select=index => { setPressed(el,index); update(index,buttons[index]); };
    buttons.forEach((btn,i) => btn.addEventListener('click',()=>select(i)));
    el.addEventListener('keydown', event => {
      if(!['ArrowLeft','ArrowRight','Home','End'].includes(event.key)) return;
      const i=buttons.indexOf(event.target), n=buttons.length;
      if(i<0) return;
      event.preventDefault();
      const j=event.key==='Home'?0:event.key==='End'?n-1:(i+(event.key==='ArrowLeft'?-1:1)+n)%n;
      buttons[j].focus(); select(j);
    });
    if(initial!==null) select(initial);
    return select;
  };
  const download = (fileName, content, mime='text/csv;charset=utf-8') => {
    const url=URL.createObjectURL(new Blob([content],{type:mime}));
    const link=document.createElement('a');
    link.download=fileName;
    link.href=url; document.body.append(link); link.click(); link.remove();
    setTimeout(()=>URL.revokeObjectURL(url),5000);
  };
  const csv = rows => rows.map(row=>row.map(v=>{
    const text=String(v??'');return /[,"\n\r]/.test(text)?'"'+text.replaceAll('"','""')+'"':text;
  }).join(',')).join('\r\n')+'\r\n';
  const clamp=(v,a=0,b=1)=>Math.max(a,Math.min(b,v));
  const taskNames=['','Axis & current','Fixed shape','Four X-points','Ramp & flat-top'];
  const status={completed:'Completed',error:'Error',invalid_action:'Invalid action',physical_failure:'Physical failure'};
  Object.assign(app,{$,$$,icon,setPressed,switcher,download,csv,clamp,taskNames,status});
  const nav=$('nav'), menu=$('menu');
  function toggleMenu(open){
    menu.setAttribute('aria-expanded',String(open));
    menu.setAttribute('aria-label',open?'Close navigation':'Open navigation');
    menu.innerHTML=icon(open?'close':'menu');
    nav.classList.toggle('open',open);
  }
  menu.addEventListener('click',()=>toggleMenu(!nav.classList.contains('open')));
  document.addEventListener('click',e=>{ if(!e.composedPath().includes(menu)&&nav.classList.contains('open')) toggleMenu(false); });
  document.addEventListener('keydown',e=>{ if(e.key==='Escape'&&nav.classList.contains('open')) {toggleMenu(false);menu.focus();} });
  menu.addEventListener('click', () => {if(nav.classList.contains('open')) nav.firstElementChild.focus();});
  document.addEventListener('focusin',e=>{if(nav.classList.contains('open')&&!$('mast').contains(e.target)) toggleMenu(false);});
  const links=$$('#nav a'), sections=links.map(a=>$(a.hash.slice(1)));
  const progress=document.querySelector('.page-progress');
  let pending=false, shown=-1;
  const mark=()=>{
    pending=false;
    const max=Math.max(1,document.documentElement.scrollHeight-innerHeight);
    const frac=clamp(scrollY/max,0,1);
    progress.style.transform='scaleX('+frac+')';
    let index=0;
    sections.forEach((s,i)=>{if(s.getBoundingClientRect().top<=Math.min(240,innerHeight*.35)) index=i;});
    if(frac>.999) index=links.length-1;
    if(index!==shown) {
      links.forEach((a,i)=>i===index?a.setAttribute('aria-current','location'):a.removeAttribute('aria-current'));
      shown=index;
    }
  };
  const refresh=()=>{if(!pending){ pending=true;requestAnimationFrame(mark); }};
  addEventListener('scroll',refresh,{passive:true});
  addEventListener('resize',()=>{ if(innerWidth>1020) toggleMenu(false); refresh(); });
  mark();

  // Small line drawings used with the four experiment counts.
  const repeat=(n,fn)=>Array.from({length:n},(_,i)=>fn(i)).join('');
  $('stat-episodes').innerHTML=repeat(7,i=>'<path opacity="'+(.33+i*.108)+'" d="M4 '+(21+i*4)+' 22 '+(10+i*4)+' 60 '+(14+i*4)+' 42 '+(25+i*4)+'Z"/>');
  $('stat-tasks').innerHTML=repeat(5,i=>'<ellipse cx="32" cy="29" ry="22" rx="11.5" opacity="'+(.5+i*.1)+'" transform="rotate('+i*36+' 32 29)"/>')+'<circle cx="32" cy="29" r="3" fill="currentColor"/>';
  $('stat-channels').innerHTML=repeat(7,i=>{
    const h=[6,13,10,23,17,8,12][i],x=8+8*i;
    return '<path stroke-width="2" opacity="'+(.52+.45*h/23)+'" d="M'+x+' '+(29-h)+'v'+(2*h)+'"/><circle cx="'+x+'" cy="'+(29-h)+'" r="1.5"/>';
  });
  $('stat-step').innerHTML='<circle cx="32" cy="29" r="22" stroke-dasharray="1 4" opacity=".65"/><path d="M32 7a22 22 0 0 1 0 44M32 15v14l10 5"/><circle cx="32" cy="29" r="2" fill="currentColor"/>'+repeat(5,i=>'<path opacity=".8" d="M'+[10,4,1,4,10][i]+' '+(17+i*6)+'h13"/>');

  const protocols=[
    ['Stepwise feedback','Read a new observation and request one voltage vector for the next millisecond. Repeat at every step.'],
    ['Four-step sequence','Read once every four steps and plan four voltage vectors. Each step can use a different vector before the next observation.'],
    ['Four-step hold','Read once every four steps. Submit one voltage vector and keep it constant until the next observation.']
  ];
  switcher('protocol-demo',i=>{
    const [title,copy]=protocols[i], t=$('timeline');
    $('protocol-title').textContent=title;$('protocol-copy').textContent=copy;
    const every=i===0?1:4;
    t.setAttribute('aria-label',title+'. Over eight milliseconds the agent reads '+(8/every)+' times and chooses '+(i===2?2:8)+' voltage vectors.');
    t.innerHTML='<span class="title">Step (ms)</span>'+repeat(8,k=>'<span class="step-num">'+(k+1)+'</span>')+
      '<span class="title">Observe</span>'+repeat(8,k=>'<span class="read-tick '+(k%every?'':'on')+'"><i></i></span>')+
      '<span class="title">Request</span>'+repeat(8,k=>'<span class="volts">V'+(i===2?1+Math.floor(k/4):k+1)+'</span>')+
      '<span class="title">Decision</span>'+repeat(8/every,k=>'<span class="group" style="grid-column:span '+every+'">'+(k+1)+'</span>')+
      '<span class="legend-text">Each V represents seven voltage requests.</span>';
  });

  $$('dialog').forEach(d=>{
    d.querySelector('.close').addEventListener('click',()=>d.close());
    d.addEventListener('click',e=>{
      if(e.target!==d) return;
      const b=d.getBoundingClientRect();
      if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)d.close();
    });
    d.addEventListener('close',refresh);
  });
  $('cite').addEventListener('click',()=>$('citation').showModal());
  const bib=$('bib').textContent.trim()+'\n';
  $('download-bib').addEventListener('click',()=>download('FUABench.bib',bib,'application/x-bibtex'));
  let timer;
  $('copy-bib').addEventListener('click',async e=>{
    const btn=e.currentTarget;let success=false,expiry;
    clearTimeout(timer);
    $('copy-status').textContent='';
    btn.textContent='Copying…';
    try {
      await Promise.race([navigator.clipboard.writeText(bib),new Promise((_,reject)=>{
        expiry=setTimeout(()=>reject(Error('Clipboard unavailable')),1200);
      })]);
      success=true;
    }
    catch {
      if(!$('citation').open){btn.innerHTML=icon('copy')+'Copy BibTeX';return;}
      const selection=getSelection(),range=document.createRange();
      range.selectNodeContents($('bib'));selection.removeAllRanges();selection.addRange(range);
      try{ success=document.execCommand('copy'); }catch{}
      if(success) selection.removeAllRanges();
    }finally{clearTimeout(expiry);}
    btn.innerHTML=success?icon('check')+'Copied':'Select & copy';
    $('copy-status').textContent=success?'Citation copied to clipboard.':'Select the citation and use your browser’s Copy command.';
    clearTimeout(timer);timer=setTimeout(()=>{btn.innerHTML=icon('copy')+'Copy BibTeX';},2300);
  });
})();
