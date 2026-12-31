/* Appendix E, shot 21747_lin. The new request at observation k is logged
 * alongside the following state (k + 1). No internal deliberation is shown. */
(() => {
  'use strict';
  const {$,switcher,traceById,showEpisode}=window.FUA;
  const id=24,at=286,tabs=$('case-tabs'),box=$('case-content');
  let ready=false,active=0,frames,loading=false;
  const unit='µWb/rad';
  function gauge(label,value,limit,units,max=limit*2){
    const text=value.toFixed(units==='mm'?1:0)+' '+units;
    return '<div class="case-gauge'+(value>limit?' missed':'')+'"><span>'+label+'</span><b>'+text+'</b>'+
      '<div class="case-meter"><i style="width:'+Math.min(100,value/max*100)+'%"></i><em style="left:'+limit/max*100+'%"></em></div></div>';
  }
  const voltage=v=>v>0?'+'+v:v.toString().replace('-','−');
  function update(){
    if(!ready)return;
    const a=frames[at],b=frames[at+1];
    const pairNames=['Primary position','Primary flux','Secondary position','Secondary flux'];
    const pairs=pairNames.map((name,i)=>gauge(name,a.observed[3+i],[30,200,50,200][i],i%2?unit:'mm')).join('');
    if(active===0){
      box.innerHTML='<div class="case-head"><span>X-point errors</span><span>Measured at 286 ms</span></div>'+
        pairs+'<p class="note">The white marks show each tolerance. The measured secondary flux error exceeds the 200 µWb/rad limit.</p>';
    }else if(active===1){
      const channels=['CS','PS1–2','PS3–4','PS5–6','PS7–8','PS9–10','VS'];
      const cells=channels.map((label,i)=>'<div class="'+(a.v[i]===b.v[i]?'':'changed')+'"><span>'+label+'</span><b>'+voltage(a.v[i])+'</b><b>'+voltage(b.v[i])+'</b></div>').join('');
      box.innerHTML='<div class="case-head"><span>Request (V)</span><span>Previous</span><span>Next</span></div><div class="case-commands">'+cells+'</div>'+
        '<p class="note">GPT changes four paired requests. The central solenoid and vertical stabilization requests stay fixed.</p>';
    }else{
      box.innerHTML='<div class="case-head"><span>Secondary flux error</span><span>286 → 287 ms</span></div>'+
        [a,b].map(f=>gauge('Measured · '+f.step+' ms',f.observed[6],200,unit)+gauge('True · '+f.step+' ms',f.truth[6],200,unit)).join('')+
        '<p class="note">The measured error falls while the true error rises. With a 6 ms sensor delay, this new reading cannot yet reflect the latest request.</p>';
    }
  }
  async function populate(){
    if(loading||ready)return;
    loading=true;
    try{
      frames=await traceById(id);
      if(frames[at+1].v.filter((v,k)=>v!==frames[at].v[k]).length!==4||Math.round(frames[at].observed[6])!==346)throw Error('Inconsistent decision example');
      ready=true;update();
    }catch{
      box.innerHTML='<p class="note">This local example is unavailable. See Appendix E in the paper.</p>';
    }finally{loading=false;}
  }
  switcher('case-tabs',index=>{active=index;if(ready)update();else populate();},null);
  if('IntersectionObserver' in window){
    const seen=new IntersectionObserver(entries=>{
      if(entries[0].isIntersecting){seen.disconnect();populate();}
    },{rootMargin:'260px'});
    seen.observe(tabs);
  }else populate();
  $('inspect-case').addEventListener('click',()=>showEpisode(id,false,at,'flux'));
})();
