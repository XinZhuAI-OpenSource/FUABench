/* Animated vector key for the two task panels in the paper. These are
 * explanatory diagrams. Measurements are confined to the case and replay
 * charts below the selectors. No raster artwork is used for the diagrams. */
(() => {
  'use strict';
  const A=window.FUA,{l}=A;
  const meta={
    T1:[['Axis and current','磁轴与电流'],['R, Z, Iₚ = 400 kA','R、Z、Iₚ = 400 kA']],
    T2:[['Fixed shape','固定形状'],['κ = 1.80, Iₚ = 400 kA','κ = 1.80，Iₚ = 400 kA']],
    T3:[['X-point transition','X 点位形转换'],['Primary ×   Secondary ●','主 X 点 ×   副 X 点 ●']],
    T4:[['Ramp and flat-top','爬升与平顶'],['150 → 500 ms','150 → 500 ms']],
    E01:[['Disruption risk','破裂预警'],['Time to disruption','距破裂时间']],
    E02:[['Reconstruction','磁平衡重建'],['Boundary and axis','边界与磁轴']],
    E03:[['Equilibrium','磁平衡预测'],['25 ms forecast','预测未来 25 ms']],
    E04:[['Profile forecast','剖面预测'],['50 ms forecast','预测未来 50 ms']],
    E05:[['Data imputation','诊断补全'],['Masked interval','遮蔽时段']],
    E06:[['Confinement','约束模式'],['L-mode or H-mode','L 模或 H 模']],
    E07:[['ELM detection','ELM 检测'],['Event window','事件窗口']],
    S01:[['Ideal stability','理想稳定性'],['Stable or unstable','稳定或不稳定']],
    S02:[['3D response','三维响应'],['Field and displacement','磁场与位移']],
    S03:[['Tearing mode','撕裂模'],['Energy growth','能量增长']]
  };
  const tokens=Object.keys(meta);
  const path=(d,cls='')=>'<path class="'+cls+'" d="'+d+'"/>';
  const dot=(x,y,r=2.7,cls='fill')=>'<circle class="'+cls+'" cx="'+x+'" cy="'+y+'" r="'+r+'"/>';
  const text=(x,y,s,cls='',anchor='start')=>'<text x="'+x+'" y="'+y+'" text-anchor="'+anchor+'" class="'+cls+'">'+s+'</text>';
  const g=(c,part)=>'<g class="'+c+'">'+part+'</g>';
  function arrow(x1,y1,x2,y2,cls='',both=false){
    const head=(x,y,dx,dy)=>{
      const a=Math.atan2(dy,dx);
      return ' M'+(x-5*Math.cos(a-.51))+' '+(y-5*Math.sin(a-.51))+' L'+x+' '+y+' '+(x-5*Math.cos(a+.51))+' '+(y-5*Math.sin(a+.51));
    };
    return path('M'+x1+' '+y1+' L'+x2+' '+y2+head(x2,y2,x2-x1,y2-y1)+(both?head(x1,y1,x1-x2,y1-y2):''),cls);
  }
  const axis=(y,x='')=>arrow(20,78,20,7,'f-axis')+arrow(20,78,205,78,'f-axis')+
    text(14,14,y,'','end')+text(206,92,x,'','end');
  const curve=(fn,n=64)=>Array.from({length:n+1},(_,i)=>{
    const [x,y]=fn(i/n);
    return (i?'L':'M')+x.toFixed(2)+' '+y.toFixed(2);
  }).join('');
  const markX=(x,y)=>path('M'+(x-3)+' '+(y-3)+'l6 6m0 -6l-6 6','f-x');
  // Analytic D-shaped poloidal sections, used only for the task pictograms.
  function section(cx,cy,rx,ry,cls='',shift=.3){
    return path(curve(u=>{const a=u*2*Math.PI;return [cx+rx*Math.cos(a+shift*Math.sin(a)),cy-ry*Math.sin(a)];})+'Z',cls);
  }
  const ring=(x,y,r)=>dot(x,y,r,'pulse');
  function t1(){
    return axis('Z','R')+path('M20 43H110V78','guide')+
      [1,.75,.51,.27].map((u,j)=>section(110,43,35*u,34*u,j?'f-faint':'outline')).join('')+
      path('M63 55L87 31L110 43','drift')+ring(110,43,9)+dot(110,43,3)+
      path('M114 41L157 19H190','accent')+text(162,15,l('Axis','磁轴'),'bright');
  }
  function t2(){
    return section(105,47,31,39,'outline')+section(105,47,19,25,'f-faint')+
      path('M74 47H143M105 8H172M105 86H172','guide')+
      arrow(172,9,172,85,'f-axis',true)+text(179,51,'κ','bright')+
      dot(74,47,3)+dot(136,47,3)+text(65,51,'Rₘᵢₙ','bright','end')+text(141,51,'Rₘₐₓ','bright')+
      g('measure',path('M74 34V60M136 34V60','accent')+path('M79 47H131','accent'));
  }
  function t3(){
    const xpt=x=>path('M'+x+' 14c-19 15-20 48 0 66 32-10 37-50 0-66Z','outline')+
      path('M'+(x-17)+' 7l17 7 -2 -8 M'+(x-17)+' 87l17 -7 -2 8','guide')+
      markX(x,14)+markX(x,80);
    return xpt(47)+arrow(86,47,125,47,'flow')+xpt(159)+
      g('appear',path('M159 14L165 5 150 4M159 80L165 89 150 90','accent')+
        dot(165,5,3.1)+dot(165,89,3.1)+ring(165,5,6)+ring(165,89,6));
  }
  function t4(){
    let out=section(27,53,19,31,'f-faint')+section(27,49,21,38,'outline');
    const x=ms=>85+(ms-150)*.346;
    const nodes=[[[150,0],[270,.861],[300,1],[500,1]],[[150,0],[200,0],[300,1],[500,1]],
      [[150,0],[320,1],[500,1]],[[150,0],[200,0],[240,1],[500,1]]];
    out+=path('M85 4V78H207M137 5V79','guide');
    nodes.forEach((pts,i)=>{
      const y=18+i*18;
      const d=pts.map(([ms,val],j)=>(j?'L':'M')+x(ms)+' '+(y-val*12)).join('');
      out+=text(79,y-1,['Iₚ','Rₘᵢₙ','Rₘₐₓ','κ'][i],'','end')+path(d,'f-faint')+path(d,'trace')+dot(x(pts.at(-2)[0]),y-12,2.25);
    });
    return out+g('scan-ramp',path('M85 3V78','accent'))+[150,300,500].map(ms=>text(x(ms),91,ms,'mini','middle')).join('');
  }
  function e1(){
    return axis('Iₚ','t')+path('M78 14V78M161 11V78','guide')+
      path('M21 25C58 14 70 33 102 26S148 21 154 28S159 67 177 70L198 72','outline')+
      arrow(79,52,156,52,'warn')+text(115,46,'Δt','hot','middle')+
      g('scan-risk',path('M78 14V77','accent'))+dot(161,48,3,'hotspot');
  }
  function e2(){
    let out=axis('Z','R')+section(113,42,36,34,'outline')+section(113,42,22,21,'f-faint')+section(113,42,12,11,'f-faint');
    for(let i=0;i<12;i++){
      const a=i*Math.PI/6;
      out+='<circle class="sample" cx="'+(113+36*Math.cos(a+.3*Math.sin(a)))+'" cy="'+(42-34*Math.sin(a))+'" r="2.8" style="--order:'+i+'"/>';
    }
    return out+dot(113,42,3)+ring(113,42,7);
  }
  function e3(){
    let out=arrow(59,47,81,47,'flow')+arrow(133,47,154,47,'flow');
    [34,108,181].forEach((x,i)=>{
      out+=g('f-step f-step-'+i,section(x,47,18+3*i,28+5*i,'outline')+section(x,47,9,13+3*i,'f-faint')+dot(x,47,2.5));
    });
    return out;
  }
  function e4(){
    return axis('T','ρ')+path('M21 43Q114 43 193 75M21 32Q112 34 193 75','f-faint')+
      path('M21 17Q98 18 193 75','outline')+path('M21 32Q112 34 193 75','trace')+
      [0,.2,.4,.6,.8,1].map(t=>dot(21+154*t+18*t*t,17+2*t+56*t*t,2.6)).join('')+text(157,20,'Tₑ','bright');
  }
  function e5(){
    return axis('X','t')+'<rect x="85" y="10" width="55" height="68" class="mask-fill"/>'+
      path('M21 30Q26 20 31 32T43 34C52 25 54 28 61 23S72 28 79 45L85 47M140 36Q146 14 152 26T164 30T177 26T193 30','outline')+
      path('M85 47Q96 55 101 45T112 51T128 53T140 36','trace')+
      path('M85 11V78M140 11V78','guide')+dot(85,47,2.2)+dot(140,36,2.2);
  }
  function wave(elm){
    const fn=t=>{
      const high=elm||t<.46;
      const env=high?1:.27;
      const noise=Math.sin(t*151)+.62*Math.cos(t*123)+.41*Math.sin(t*296);
      return [21+173*t,elm?66-55*Math.exp(-((t-.64)**2)/.0005)+2.1*noise:(high?33:63)+4.3*env*noise];
    };
    return axis('Dα','t')+(elm?'<rect x="124" y="7" width="16" height="70" class="event-fill"/>':'')+
      path(curve(fn,230),'signal')+(elm?
      arrow(171,14,137,24,'warn')+text(172,13,'ELM','hot')+ring(132,12,7):
      path('M101 10V77','guide')+text(54,62,'L','bright')+text(148,28,'H','bright'))+
      g('scan-wave',path('M21 8V76','accent'));
  }
  function s1(){
    return path('M10 42H210M110 6V87','guide')+text(93,13,'δW')+
      path('M14 13Q51 62 90 13','accent')+path('M130 10Q162 128 200 10','warn')+
      dot(51,37,3.1)+dot(164,69,3.1,'hotspot')+text(46,65,'+','bright')+text(160,29,'−','hot')+
      ring(51,37,8)+ring(164,69,8);
  }
  function s2(){
    const boundary=curve(t=>{
      const a=2*Math.PI*t,r=1+.1*Math.cos(5*a);
      return [106+54*r*Math.cos(a)-8*Math.sin(2*a),48-32*r*Math.sin(a)-7*Math.sin(3*a)];
    });
    return path('M43 48A62 30 -16 1 1 167 48A62 30 -16 1 1 43 48Z','guide')+
      path(boundary+'Z','outline')+g('field-shift',path(boundary+'Z','accent'))+
      arrow(57,36,20,20,'flow')+arrow(154,57,197,76,'flow')+text(6,14,'ξ','bright')+text(172,55,'δB','bright');
  }
  function s3(){
    return axis('E','t')+path('M78 10V78','guide')+path('M21 74C50 74 63 71 78 69','outline')+
      path('M78 69Q153 61 199 8','guide')+path('M78 69Q153 61 199 8','trace')+
      dot(49,73,2.5)+dot(78,69,2.5)+text(97,18,l('Forecast','预测'),'bright')+
      g('energy',dot(0,0,3));
  }
  const shapes=[t1,t2,t3,t4,e1,e2,e3,e4,e5,()=>wave(false),()=>wave(true),s1,s2,s3];
  A.taskFigure=id=>{
    const i=tokens.indexOf(id),[name,caption]=meta[id];
    return '<span class="fig-label"><b>'+id+'</b>'+l(...name)+'</span>'+
      '<svg class="task-svg" viewBox="0 0 218 96" aria-hidden="true" focusable="false">'+shapes[i]()+'</svg>'+
      '<span class="fig-caption">'+l(...caption)+'</span>';
  };
  const visibility=new IntersectionObserver(entries=>{
    for(const {target,isIntersecting} of entries)target.classList.toggle('in-view',isIntersecting);
  });
  A.watchTaskFigures=el=>visibility.observe(el);
})();
