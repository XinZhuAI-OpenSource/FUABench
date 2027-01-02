/* Responsive SVG plots. All plotted samples come from the selected P0 case. */
(() => {
  'use strict';
  const A=window.FUA, {l,clamp}=A;
  const ink=['#66efe0','#c0afff','#ffc78c','#77b6ff','#ff92b0','#a4de81'];
  const fmt=(n,d=4)=>!Number.isFinite(n)?'—':n===0?'0':Math.abs(n)>=1e4||Math.abs(n)<.001 ?
    n.toExponential(d-1).replace('e+','e'):String(+n.toPrecision(d));
  const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const line=(name,xy,ci=0,extra={})=>({name,xy,color:ink[ci%ink.length],...extra});
  const good=p=>p&&Number.isFinite(p[0])&&Number.isFinite(p[1]);
  const round=n=>Number(n.toFixed(2));
  function range(vals,pad){
    let min=Infinity,max=-Infinity;
    for(const n of vals){if(n<min)min=n;if(n>max)max=n;}
    const dist=max===min ? Math.max(Math.abs(min)*.12,1e-6) : (max-min)*pad;
    return [min-dist,max+dist];
  }
  function ticks(min,max,target){
    const ideal=(max-min)/target, scale=10**Math.floor(Math.log10(ideal));
    const step=scale*[1,2,2.5,5,10].find(d=>d>=ideal/scale-1e-8);
    const vals=[],start=Math.ceil(min/step-1e-7);
    for(let i=0;i<=target+1;i++){
      const x=(i+start)*step;
      if(x>max+step*1e-7)break;
      vals.push(x);
    }
    return vals;
  }
  let current, rez;
  function plot(host,series,opt={}){
    current?.disconnect();
    if(!host)return;
    const points=series.flatMap(s=>s.xy).filter(good);
    if(!points.length){
      host.innerHTML='<p class="p-empty">'+l('This channel contains only masked or missing samples.','该通道的采样点均被遮蔽或缺失。')+'</p>';return;
    }
    const tag=(x,y,t,anchor='middle',color='#92a7bf')=>'<text x="'+x+'" y="'+y+'" fill="'+color+'" text-anchor="'+anchor+'">'+esc(t)+'</text>';
    const boundaries=opt.compareBoundary?series.filter(s=>s.close):[];
    // E02 and E03 specify corresponding points counterclockwise from maximum R.
    // Show their Euclidean distances for this frame, without changing P0 scores.
    const errors=boundaries.length===2?boundaries[0].xy.map(([r,z],i)=>{
      const [rp,zp]=boundaries[1].xy[i];
      return 100*Math.hypot(r-rp,z-zp);
    }):null;
    let detail='';
    if(errors){
      const peak=Math.max(...errors),rms=Math.hypot(...errors)/Math.sqrt(errors.length);
      const label=l('LCFS error by point','边界逐点误差');
      detail='<div class="p-offsets"><div>'+label+' <span>cm</span></div>'+
        '<div class="p-bars">'+errors.map((v,i)=>'<div data-point="'+i+'" title="'+label+' · '+i+' · '+fmt(v)+' cm">'+
        '<i style="height:'+100*v/(peak||1)+'%"></i><span>'+i+'</span></div>').join('')+'</div>'+
        '<div class="p-offset-stats"><span>'+l('RMS','均方根')+' <b>'+fmt(rms,3)+'</b></span><span>'+l('Peak','最大')+' <b>'+fmt(peak,3)+'</b></span></div></div>';
    }
    host.innerHTML='<div class="p-plot-legend">'+series.filter(s=>s.name).map(s=>
      '<span><i style="--p-clr:'+s.color+'" class="'+(s.dash?'dashed':'')+'"></i>'+esc(s.name)+'</span>').join('')+'</div>'+
      '<div'+(errors?' class="p-spatial-pair"':'')+'><div class="p-graph"></div>'+detail+'</div><div class="p-plot-value" aria-live="off"></div>';
    const graph=host.querySelector('.p-graph'),readout=host.querySelector('.p-plot-value');
    let last=0;
    function draw(){
      if(!graph.isConnected)return;
      const W=Math.max(227,Math.floor(graph.clientWidth));
      if(last===W)return;
      last=W;
      const compact=W<425,H=opt.spatial?Math.min(336,Math.max(267,W)):compact?254:298;
      const y0=27,y1=H-42,h=y1-y0;
      let x0=compact?51:72,x1=W-(compact?17:23),w=x1-x0;
      let [xl,xr]=opt.xr||range(points.map(p=>p[0]),opt.spatial ? .16 : .025);
      let [yl,yr]=opt.yr||range(points.map(p=>p[1]),.1);
      if(opt.spatial){
        const upx=Math.max((yr-yl)/h,(xr-xl)/w);
        // Maintain a 1:1 scale in metres. Keep the R axis nonnegative when
        // all points are physical, but never clip a negative model prediction.
        const gridWidth=Math.min(w,Math.max((xr-xl)/upx,h*.86));
        x0+=(w-gridWidth)/2;w=gridWidth;x1=x0+w;
        const radial=opt.x==='R (m)'&&points.every(p=>p[0]>=0);
        const mx=Math.max(radial?w*upx/2:-Infinity,(xl+xr)/2),my=(yl+yr)/2;
        xl=mx-w*upx/2;xr=mx+w*upx/2;yl=my-h*upx/2;yr=my+h*upx/2;
      }
      const X=v=>round(x0+w*(v-xl)/(xr-xl)),Y=v=>round(y1-h*(v-yl)/(yr-yl));
      let svg='<svg role="img" tabindex="0" viewBox="0 0 '+W+' '+H+'" aria-label="'+esc(opt.title+' · '+l('Move the pointer or use the arrow keys to inspect points.','移动指针或使用方向键查看采样值。'))+'">';
      svg+='<defs><clipPath id="plot-bound"><rect x="'+x0+'" y="'+y0+'" width="'+w+'" height="'+h+'"/></clipPath>'+
       '<linearGradient id="p-under" x1="0" y1="0" x2="0" y2="1"><stop stop-color="'+series[0].color+'" stop-opacity=".24"/><stop offset="1" stop-color="'+series[0].color+'" stop-opacity=".01"/></linearGradient>'+
       '<radialGradient id="p-spatial"><stop stop-color="'+ink[0]+'" stop-opacity=".22"/><stop offset="1" stop-color="'+ink[0]+'" stop-opacity=".03"/></radialGradient></defs>';
      const barXs=opt.bars?series[0].xy.map(p=>p[0]):null;
      for(const v of barXs||ticks(xl,xr,Math.max(3,Math.min(8,Math.floor(w/52))))){
        svg+='<path d="M'+X(v)+' '+y0+'v'+h+'" stroke="#a6b6df1d"/>'+tag(X(v),y1+16,opt.ticks?.[v]??fmt(v,3));
      }
      for(const v of ticks(yl,yr,6)){
        svg+='<path d="M'+x0+' '+Y(v)+'h'+w+'" stroke="'+(v===0?'#b9d9ea52':'#9cb8ce24')+'"/>'+tag(x0-7,Y(v)+4,fmt(v,3),'end');
      }
      svg+=tag(x0,14,opt.y||'','start','#c3d3df')+tag((x1+x0)/2,H-3,opt.x||'','middle','#c3d3df');
      svg+='<g clip-path="url(#plot-bound)">';
      if(opt.windows)for(const [a,b,color] of opt.windows){
        svg+='<rect x="'+X(a)+'" y="'+y0+'" width="'+Math.max(0,X(b)-X(a))+'" height="'+h+'" fill="'+color+'" opacity=".13"/>';
        svg+='<path d="M'+X(b)+' '+y0+'v'+h+'" stroke="'+color+'" opacity=".65" stroke-dasharray="4 3"/>';
      }
      if(opt.mark!=null)svg+='<path d="M'+X(opt.mark)+' '+y0+'v'+h+'" stroke="#ff8b83" stroke-width="1.4"/>';
      if(opt.mesh){
        const {rz,quad}=opt.mesh;
        const outline=quad.map(face=>face.map((i,j)=>(j?'L':'M')+X(rz[i][0])+' '+Y(rz[i][1])).join('')+'Z').join('');
        svg+='<path d="'+outline+'" stroke="#71e9e2a0" fill="#26536a25" stroke-width=".65"/>';
      }
      const hover=[];
      function pathOf(s){
        let live=false,d='';
        for(const pt of s.xy){
          if(!good(pt)){live=false;continue;}
          d+=(live?'L':'M')+X(pt[0])+' '+Y(pt[1]);
          live=true;
        }
        return d;
      }
      series.forEach((s,i)=>{
        const show=s.xy.filter(good);
        if(!show.length)return;
        if(opt.bars){
          const bw=Math.min(36,w/4/3);
          show.forEach(([v,z])=>{
            const cx=X(v)+(i-(series.length-1)/2)*(bw+4);
            svg+='<rect x="'+(cx-bw/2)+'" y="'+Y(z)+'" width="'+bw+'" height="'+Math.max(.8,Y(0)-Y(z))+'" rx="2" fill="'+s.color+'" opacity=".88"/>';
          });
        }else{
          const d=pathOf(s)+(s.close?'Z':'');
          if(i===0&&!opt.mesh&&!s.close&&!s.scatter&&show.length===s.xy.length&&show.length>2)
            svg+='<path fill="url(#p-under)" d="'+d+'L'+X(show.at(-1)[0])+' '+y1+'L'+X(show[0][0])+' '+y1+'Z"/>';
          if(!s.scatter)svg+='<path d="'+d+'" fill="'+(s.close&&i===0?'url(#p-spatial)':'none')+'" stroke="'+s.color+'" opacity="'+(s.opacity??1)+'" stroke-width="'+(s.width??1.95)+'" stroke-linejoin="round" stroke-linecap="round" '+(s.dash?'stroke-dasharray="6 4"':'')+'/>';
          if(!s.noDots&&(s.scatter||show.length<=35||s.xy.length!==show.length&&show.length<90)){
            for(const [v,z] of show){
              const x=X(v),y=Y(z);
              svg+=s.cross?'<path d="M'+(x-6)+' '+y+'h12M'+x+' '+(y-6)+'v12" stroke="'+s.color+'" stroke-width="2.4"/>':
                '<circle cx="'+x+'" cy="'+y+'" r="'+(s.radius||2.6)+'" fill="#0c1529" stroke-width="1.6" stroke="'+s.color+'"/>';
            }
          }
        }
        if(!s.quiet)show.forEach(([v,z],j)=>hover.push({x:X(v),y:Y(z),v,z,s,j}));
      });
      svg+='</g><g class="p-cursor" opacity="0"></g></svg>';
      graph.innerHTML=svg;
      const cursor=graph.querySelector('.p-cursor'),svgNode=graph.querySelector('svg');
      const bars=host.querySelectorAll('[data-point]');
      let selected=0;
      const reset=()=>{
        cursor.setAttribute('opacity','0');
        bars.forEach(el=>el.classList.remove('active'));
        readout.textContent=opt.note||l('Move over the plot to inspect samples.','移动指针查看采样值。');
      };
      reset();
      function display(index){
        const a=hover[index];if(!a)return;
        selected=index;
        bars.forEach((el,i)=>el.classList.toggle('active',a.s.close&&i===a.j));
        if(errors&&a.s.close){
          const pts=hover.filter(b=>b.s.close&&b.j===a.j);
          cursor.setAttribute('opacity','1');
          cursor.innerHTML=pts.map(b=>'<circle cx="'+b.x+'" cy="'+b.y+'" r="5" fill="#080e1d" stroke="'+b.s.color+'" stroke-width="2"/>').join('');
          readout.textContent=l('Point ','边界点 ')+a.j+' · Δ '+fmt(errors[a.j],4)+' cm · '+
            pts.map(b=>b.s.name+' ('+fmt(b.v,4)+', '+fmt(b.z,4)+') m').join('   /   ');
          return;
        }
        let items=opt.spatial?[a]:hover.filter(b=>b.v===a.v);
        if(items.length>5)items=[a];
        cursor.setAttribute('opacity','1');
        cursor.innerHTML='<path d="M'+a.x+' '+y0+'V'+y1+'" stroke="#e5edff80" stroke-dasharray="3 3"/>'+
          items.map(b=>'<circle cx="'+b.x+'" cy="'+b.y+'" r="4" fill="'+b.s.color+'" stroke="#08101d" stroke-width="1.5"/>').join('');
        const xlab=opt.ticks?.[a.v]??fmt(a.v,6);
        readout.textContent=opt.spatial ? (a.s.name||opt.title)+' · '+opt.x[0]+' '+fmt(a.v,6)+' m   '+opt.y[0]+' '+fmt(a.z,6)+' m' :
          xlab+'   ·   '+items.map(b=>b.s.name+'  '+fmt(b.z,6)).join('   /   ');
      }
      bars.forEach((bar,i)=>{
        bar.onpointerenter=()=>display(i);
        bar.onpointerleave=reset;
      });
      svgNode.onpointermove=ev=>{
        const r=svgNode.getBoundingClientRect();
        const x=(ev.clientX-r.left)*W/r.width,y=(ev.clientY-r.top)*H/r.height;
        let best=Infinity,at=0;
        hover.forEach((p,i)=>{
          const d=(x-p.x)**2+(opt.spatial?(y-p.y)**2:0);
          if(d<best){best=d;at=i;}
        });
        display(at);
      };
      svgNode.onpointerleave=reset;svgNode.onblur=reset;
      svgNode.onfocus=()=>display(selected);
      svgNode.onkeydown=ev=>{
        if(!['ArrowLeft','ArrowRight','Home','End'].includes(ev.key))return;
        ev.preventDefault();
        display(ev.key==='Home'?0:ev.key==='End'?hover.length-1:clamp(selected+(ev.key==='ArrowLeft'?-1:1),0,hover.length-1));
      };
    }
    draw();
    if('ResizeObserver' in window){
      current=new ResizeObserver(()=>{cancelAnimationFrame(rez);rez=requestAnimationFrame(draw);});
      current.observe(graph);
    }
  }
  A.chart={esc,fmt,line,ink,plot};
})();
