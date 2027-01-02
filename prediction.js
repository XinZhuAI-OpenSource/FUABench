/* P0. The 70 published aggregates stay separate from the illustrative examples. */
(() => {
  'use strict';
  const A=window.FUA, {$,l,board:B,chart,download,clamp}=A;
  const {esc,fmt,line,plot,ink}=chart;
  const tasks=B.tasks, models=B.models;
  // A short task label and a standalone statement of what the model was asked to do.
  const descriptions={
    E01:['Disruption risk','破裂预警','Use 100 ms of measurements to estimate disruption risk at 10, 20, 50 and 100 ms, and the conditional time to disruption.','根据 100 ms 的测量数据，估计未来 10、20、50、100 ms 内的破裂概率，以及发生破裂时的剩余时间。'],
    E02:['Equilibrium reconstruction','磁平衡重建','Reconstruct the plasma boundary, magnetic axis and shape from 5 ms of magnetic measurements and coil geometry.','根据 5 ms 的磁诊断数据和线圈几何，重建同一时间窗的等离子体边界、磁轴及形状。'],
    E03:['Equilibrium forecast','磁平衡预测','Given 5 ms of history and the prescribed actuator inputs, forecast the equilibrium and current over the next 25 ms.','根据 5 ms 历史观测和给定的执行器输入，预测未来 25 ms 内的磁平衡及电流。'],
    E04:['Profile evolution','剖面演化预测','Forecast the electron or ion profiles at three times over the next 50 ms using the supplied heating and gas inputs.','利用历史剖面与给定的加热和充气输入，预测未来 50 ms 内三个时刻的电子或离子剖面。'],
    E05:['Diagnostic recovery','诊断补全','Recover the masked diagnostic values in a 50 ms window. Each point follows the index order in the query.','补全 50 ms 窗口中被遮蔽的诊断数据。图中采样点的顺序与题目指定的下标一致。'],
    E06:['Confinement regime','约束模式识别','Use the discharge history and a 10 ms Dα waveform to classify the central window as L-mode or H-mode.','利用放电历史和 10 ms 的 Dα 波形，判断中心窗口处于 L 模还是 H 模。'],
    E07:['ELM detection','ELM 识别','Does the central 10 ms window contain an edge-localized mode (ELM)? The model sees the discharge history and three Dα signals.','中心 10 ms 窗口内是否发生边界局域模（ELM）？模型可见放电历史与三路 Dα 信号。'],
    S01:['DCON stability','DCON 稳定性','Predict free-boundary stability, the change in potential energy and a complex eigenvector for the supplied equilibrium.','根据给定的平衡态与壁面参数，判断自由边界稳定性，预测势能变化和复特征向量。'],
    S02:['GPEC response','GPEC 等离子体响应','Predict the perturbed magnetic field, displacement and resonant response to signed coil currents.','根据含方向的线圈电流，预测磁场扰动、位移和谐振响应。'],
    S03:['JOREK tearing mode','JOREK 撕裂模演化','Forecast tearing-mode fields, magnetic and kinetic energies, and the growth rate on a fixed mesh.','在固定网格上预测撕裂模的场分布、磁能、动能和增长率。']
  };
  const name=t=>l(...descriptions[t].slice(0,2));
  A.taskLabel=name;
  const prompt=t=>l(...descriptions[t].slice(2));
  const T={task:'E02',model:0,number:1,metric:0,view:0,reveal:true,field:0,channel:0,zoom:false};
  const scoreAt=(t,m)=>B.scores[m.key].tasks[t];
  const values=(t,m)=>t?(T.metric?100*scoreAt(t,m).coverage:scoreAt(t,m).score):
    T.metric?100*B.scores[m.key].mean_coverage:B.scores[m.key].mean_10;
  const modelName=m=>m.label.replace(' xhigh',' Extra High').replace(/ (max|ultra|high|low|medium)$/,v=>v[0]+v[1].toUpperCase()+v.slice(2));
  const modelHead=m=>modelName(m).split(' ')[0]+'<small>'+modelName(m).split(' ').slice(1).join(' ')+'</small>';
  const entry=() => T.task+'-'+String(T.number).padStart(2,'0');
  const option=(label,value)=>'<option value="'+esc(value)+'">'+esc(label)+'</option>';
  let compactTask='';
  function renderCompact(){
    const box=$('pred-compact');
    const entries=models.map((m,i)=>({i,m,val:values(compactTask,m)})).sort((a,b)=>b.val-a.val);
    const mean=l('All tasks · mean','全部任务 · 均值');
    box.innerHTML='<select aria-label="'+l('Choose a task','选择任务')+'">'+option(mean,'')+tasks.map(t=>option(t+' · '+name(t),t)).join('')+
      '</select><div>'+entries.map(({i,m,val})=>'<button data-mobile-setting="'+i+'"><span>'+modelName(m)+'</span><i><b style="width:'+val+'%;background:'+ink[i<4?1:0]+'"></b></i><strong>'+
        val.toFixed(2)+(T.metric?'%':'')+'</strong></button>').join('')+'</div>';
    const select=box.querySelector('select');
    select.value=compactTask;
    select.onchange=()=>{compactTask=select.value;renderCompact();box.querySelector('select').focus({preventScroll:true});};
    box.querySelectorAll('button').forEach(btn=>btn.onclick=()=>{
      setTask(compactTask||T.task,+btn.dataset.mobileSetting);
      $('prediction-examples').scrollIntoView({block:'start'});
      $('pred-task').focus({preventScroll:true});
    });
  }
  function renderBoard(){
    const count=t=>scoreAt(t,models[0]).n;
    const header='<tr><th scope="col">'+l('Task','任务')+'<span>'+l('Questions','题量')+'</span></th>'+
      models.map(m=>'<th scope="col">'+modelHead(m)+'</th>').join('')+'</tr>';
    const row=t=>{
      const scores=models.map(m=>values(t,m)), max=Math.max(...scores);
      const title=t?'<button data-pt="'+t+'"><b>'+t+'</b><span>'+name(t)+'</span><small>'+count(t)+'</small></button>':
        '<strong>'+l('Task mean','任务均值')+'</strong><span>1,595</span>';
      return '<tr class="'+(t?(t==='S01'?'set-break':''):'mean-row')+'"><th scope="row">'+title+'</th>'+
        scores.map((v,i)=>{
          const win=v===max,active=t&&t===T.task&&i===T.model;
          const z=v.toFixed(2)+(T.metric?'%':'');
          const flag=win?l(' · Task leader',' · 该行最高'):'';
          if(!t)return '<td class="p-mean '+(win?'p-best':'')+'"><b>'+z+'</b><span><i style="width:'+v+'%"></i></span></td>';
          const hint=t+' · '+name(t)+' · '+modelName(models[i])+' · '+z+flag;
          const level=Math.pow(v/100,.78);
          return '<td><button class="p-cell'+(win?' p-best':'')+'" data-pt="'+t+'" data-pm="'+i+'" aria-label="'+esc(hint)+'" title="'+esc(hint)+
            '" aria-pressed="'+Boolean(active)+'" style="--fill:'+(level*.41+.02).toFixed(3)+'">'+z+'</button></td>';
        }).join('')+'</tr>';
    };
    renderCompact();
    const panel=$('pred-matrix');
    panel.innerHTML='<table class="p-scores" aria-label="'+l('P0 results for all 1,595 questions','P0 全部 1,595 题成绩')+'"><thead>'+header+'</thead><tbody>'+row(null)+tasks.map(row).join('')+'</tbody></table>';
    panel.querySelectorAll('button').forEach(b=>b.onclick=()=>{
      setTask(b.dataset.pt,b.dataset.pm==null?T.model:+b.dataset.pm);
      $('prediction-examples').scrollIntoView({block:'start'});
      $('pred-task').focus({preventScroll:true});
    });
    $('pred-how').textContent=T.metric?
      l('Coverage is the share of valid responses. Each task has equal weight in the mean. Select a result to inspect examples.','覆盖率表示有效回答占比。均值对十项任务等权平均。选择一项结果即可查看示例。'):
      l('Scores range from 0 to 100. Each task has equal weight in the mean. Select a result to compare predictions.','分数范围为 0 至 100，十项任务等权平均。选择一项结果即可查看逐题对比。');
    A.setPressed($('pred-measures'),T.metric);
  }
  const pending=new Map();
  function load(key){
    if(A.examples[key])return Promise.resolve(A.examples[key]);
    if(A.embeddedExamples){A.examples[key]=JSON.parse(A.embeddedExamples[key]);return Promise.resolve(A.examples[key]);}
    if(pending.has(key))return pending.get(key);
    const request=new Promise((resolve,reject)=>{
      const el=document.createElement('script');
      el.src='assets/prediction/'+key+'.js';
      el.onload=()=>{el.remove();A.examples[key]?resolve(A.examples[key]):reject(Error('Missing sample'));};
      el.onerror=()=>{el.remove();reject(Error('Missing example script'));};
      document.head.append(el);
    }).finally(()=>pending.delete(key));
    pending.set(key,request);return request;
  }
  function renderMenu(){
    $('pred-task').innerHTML=tasks.map(t=>option(t+' · '+name(t),t)).join('');
    $('pred-model').innerHTML=models.map((m,i)=>option(modelName(m),i)).join('');
    $('pred-task').value=T.task;$('pred-model').value=String(T.model);
    const tier=[l('Strong','较好'),l('Typical','典型'),l('Weak','较弱')];
    $('pred-cases').innerHTML=tier.map((title,i)=>{
      const nums=[[1,2,3],[4,5,6,7],[8,9,10]][i];
      return '<div><span>'+title+'</span><div>'+nums.map(n=>'<button aria-pressed="'+(T.number===n)+'" data-ex="'+n+'" aria-label="'+title+' · '+n+'">'+n+'</button>').join('')+'</div></div>';
    }).join('');
    $('pred-cases').querySelectorAll('button').forEach(b=>b.onclick=()=>{
      T.number=+b.dataset.ex;resetFields();update();
      $('pred-cases').querySelector('[aria-pressed=true]').focus({preventScroll:true});
    });
    $('pred-brief').innerHTML='<h4>'+T.task+' · '+name(T.task)+'</h4><p>'+prompt(T.task)+'</p>';
    $('pred-answer').textContent=T.reveal?l('Hide answer','隐藏答案'):l('Show answer','显示答案');
    $('pred-answer').setAttribute('aria-pressed',String(T.reveal));
    A.setPressed($('pred-views'),T.view);
    [...$('pred-views').children].forEach((b,i)=>b.disabled=!T.reveal&&(i===0||i===2));
    $('pred-matrix').querySelectorAll('.p-cell').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.pt===T.task&&+b.dataset.pm===T.model)));
  }
  const selected=ex=>ex.answers[models[T.model].key];
  const zipped=(a,b)=>a.map((v,i)=>[v,b[i]]);
  const ref=()=>l('Reference','参考值');
  const pred=()=>modelName(models[T.model]);
  const invalid=()=>l('Invalid response','回答无效');
  const unit=u=>({'1 / m ** 3':'m⁻³','1 / m ** 2':'m⁻²','Wb / rad':'Wb/rad','m / s':'m/s'}[u]||u||'');
  const outcome=(t,y)=>{
    if(!y)return '—';
    if(t==='E06')return l(y.mode+'-mode',y.mode+' 模');
    if(t==='E07')return y.has_elm?l('ELM present','出现 ELM'):l('No ELM','无 ELM');
    if(t==='S01')return y.unstable?l('Unstable','失稳'):l('Stable','稳定');
    return '';
  };
  function metric(t,r){
    if(!r.valid)return invalid();
    const m=r.metric;
    if(t==='E01')return 'Brier '+fmt(m.brier,3)+(m.ttd_err!=null?' · Δt '+fmt(m.ttd_err)+' ms':'');
    if(t==='E02'||t==='E03')return 'LCFS '+fmt(m.lcfs_cm)+' cm · '+l('Axis ','磁轴 ')+fmt(m.axis_cm)+' cm';
    if(t==='E06'||t==='E07')return outcome(t,r.parsed)+' '+(m.ok_flag?'✓':'×');
    if(t==='S01')return outcome(t,r.parsed)+' '+(m.ok_flag?'✓':'×')+' · '+l('Overlap ','重叠度 ')+fmt(m.overlap);
    if(t==='S03')return 'Δγ '+fmt(m.gamma_pct)+'% · ψ '+fmt(m.psi_pct)+'%';
    return (t==='S02'?'δB ':'')+l('Rel. L₂ ','相对 L₂ ')+fmt(m.rel_l2*100)+'%';
  }
  function side(ex){
    const data=scoreAt(T.task,models[T.model]);
    if(T.view===0){
      const note=T.task==='E02'||T.task==='E03'?
        l('LCFS and axis errors are RMS distances across all times in this example. The point chart shows one selected time.','边界与磁轴误差为该题所有时刻的均方根距离。逐点误差图只展示选定时刻。'):
        l('Select a row to overlay that response. Metrics here describe this example only.','选择一行查看该回答的对比图。此处的指标仅针对当前示例。');
      return '<div class="p-side-head"><h4>'+l('Same question','同题对比')+'</h4><span>'+l('7 settings','7 种设置')+'</span></div><div class="p-comparison">'+models.map((m,i)=>{
        const r=ex.answers[m.key];
        return '<button data-model="'+i+'" aria-pressed="'+(T.model===i)+'"><span>'+modelName(m)+'</span><span class="'+(!r.valid?'p-warning':'')+'">'+metric(T.task,r)+'</span></button>';
      }).join('')+'</div><p class="note">'+note+'</p>';
    }
    const p=ex.q.payload;
    const lists=Object.entries(p.query).map(([key,v])=>'<li><span>'+esc(key)+'</span><b>'+(v?.indices?'× '+v.indices.length:'× 1')+'</b></li>');
    const isCtx=T.view===2;
    return '<div class="p-side-head"><h4>'+l('Requested outputs','待预测字段')+'</h4><span>'+T.task+'</span></div><ul class="p-outputs">'+lists.join('')+'</ul><p class="note">'+
      (isCtx?l('This wider context is for inspection. Only the observations in Model input were available to the model.','背景信息仅供复核。模型实际可见的信息以“模型输入”中的数据为准。'):
      l('The model receives a system instruction and a single JSON payload. A null value marks a missing measurement.','模型只收到系统指令和一份 JSON 输入。null 表示缺测。'))+'</p>'+
      '<div class="p-side-totals"><span>'+l('Core panel','核心题集')+'</span><b>'+data.n+' '+l('questions','题')+'</b></div>';
  }
  function comparison(ex){
    const r=selected(ex), q=ex.q.payload,y=ex.y,h=r.valid?r.parsed:null,t=T.task;
    const opt={},fields=[],metrics=[];
    const pairs=(title,xs,ys,ps,extra={})=>{
      const sets=[line(ref(),zipped(xs,ys),0,extra)];
      if(ps)sets.push(line(pred(),zipped(xs,ps),1,{...extra,dash:true}));
      return {sets,title};
    };
    const add=(label,x,y,unit='')=>metrics.push([label,x,y,unit]);
    const index=l('Sample index','采样序号'),time=l('Time (ms)','时间 (ms)');
    let draw;
    if(t==='E01'){
      fields.push(l('Cumulative disruption risk','累计破裂概率'));
      draw=()=>({...pairs(fields[0],[0,1,2,3],y.risk,h?.risk),bars:true,yr:[0,1.06],xr:[-.5,3.5],ticks:q.horizon_ms,x:l('Horizon (ms)','预测时距 (ms)'),y:l('Probability','概率')});
      add(l('Time to disruption','剩余破裂时间'),y.ttd_ms??l('No event','未破裂'),h?.ttd_ms,'ms');
      q.horizon_ms.forEach((v,i)=>add(v+' ms',y.risk[i],h?.risk[i]));
    }else if(t==='E02'||t==='E03'){
      const times=q.query.magnetic_axis_r.ms;
      const frames=y.lcfs_r.length/12;
      for(let i=0;i<frames;i++)fields.push(l('Boundary and axis','边界与磁轴')+(frames>1?' · '+fmt(times[i])+' ms':''));
      if(y.ip)fields.push(l('Plasma current','等离子体电流'));
      draw=i=>{
        if(i===frames)return {...pairs(fields[i],q.query.ip.ms,y.ip,h?.ip),x:time,y:'Ip (A)'};
        const sets=[];
        [y,h].forEach((o,j)=>{
          if(!o)return;
          const pts=zipped(o.lcfs_r,o.lcfs_z).slice(i*12,i*12+12);
          sets.push(line(j?pred():ref(),pts,j,{close:true,dash:!!j,width:2.4,radius:3}));
          sets.push(line('',[[o.magnetic_axis_r[i],o.magnetic_axis_z[i]]],j,{cross:true,scatter:true}));
        });
        const labels={magnetic_axis_r:l('Axis R','磁轴 R'),magnetic_axis_z:l('Axis Z','磁轴 Z'),minor_radius:l('Minor radius','小半径'),elongation:'κ',triangularity_lower:'δₗ',triangularity_upper:'δᵤ'};
        for(const k in labels)add(labels[k],y[k][i],h?.[k][i],q.query[k].unit);
        return {sets,title:fields[i],spatial:true,compareBoundary:!!h,x:'R (m)',y:'Z (m)',note:l('Twelve boundary points per contour. Crosses mark the magnetic axes.','每条轮廓包含 12 个边界点。十字标记为磁轴。')};
      };
    }else if(t==='E04'||t==='E05'){
      const entries=[];
      for(const k of Object.keys(y)){
        const m=q.query[k],profile=t==='E04',n=profile?6:y[k].length;
        for(let i=0;i<y[k].length;i+=n){
          fields.push(k+(profile?' · '+fmt(m.ms[i])+' ms':''));
          entries.push({k,i,n,m,profile});
        }
      }
      draw=j=>{
        const {k,i,n,m,profile}=entries[j],x=m.indices.slice(i,i+n).map((ind,a)=>profile?ind[1]:a+1);
        return {...pairs(fields[j],x,y[k].slice(i,i+n),h?.[k].slice(i,i+n)),x:profile?l('Radial channel','径向通道'):l('Query position','查询位置'),y:k+' ('+unit(m.unit)+')'};
      };
    }else if(t==='E06'||t==='E07'){
      const channels=Object.keys(q.detail);
      fields.push(...channels.map(k=>'Dα · '+k.toUpperCase()));
      draw=i=>({sets:[line('Dα · '+channels[i].toUpperCase(),zipped(q.ms,q.detail[channels[i]]))],title:fields[i],x:time,y:'Dα (V)',note:l('The curve is the observed signal. The prediction is a class label.','图中为观测信号，模型输出为分类标签。')});
      add(l('Classification','分类结果'),outcome(t,y),outcome(t,h));
    }else if(t==='S01'||t==='S02'){
      const parts=[l('Magnitude','幅值'),l('Real','实部'),l('Imaginary','虚部')];
      const specs=t==='S01'?[['mode',0,1,'|ξ|','']]:
        ['deltaB_T','xi_m'].flatMap(k=>['R','φ','Z'].map((c,i)=>[k,i,3,(k==='deltaB_T'?'δB':'ξ')+' · '+c,k==='deltaB_T'?'T':'m'])).concat([['Phi_res_T',0,1,'Φ','T']]);
      for(const [, , ,text] of specs)fields.push(...parts.map(v=>text+' · '+v));
      draw=j=>{
        const [k,start,stride,tag,u]=specs[Math.floor(j/3)],part=j%3;
        const component=o=>o?.[k].filter((_,i)=>i%stride===start).map(z=>part?z[part-1]:Math.hypot(...z));
        const v=component(y);
        const axis=t==='S01'?q.observations.m.values:v.map((_,i)=>i);
        return {...pairs(fields[j],axis,v,component(h)),x:t==='S01'?l('Poloidal mode number m','极向模数 m'):index,y:tag+(u?' ('+u+')':'')};
      };
      if(t==='S01'){
        add(l('Stability','稳定性'),outcome(t,y),outcome(t,h));
        add('δW',y.deltaW,h?.deltaW);
      }else for(const k of ['core_T','edge_T','edge_core'])add(k,y[k],h?.[k]);
    }else{
      fields.push(l('Magnetic energy','磁能'),l('Kinetic energy','动能'));
      for(const k of ['ψ','u'])for(const part of ['cos','sin'])for(const n of [0,5,11])fields.push(k+' · '+part+' · '+fmt(q.forecast_s[n]*1000)+' ms');
      draw=i=>{
        if(i<2){
          const energy=o=>o?.energy.filter((_,n)=>n%2===i).map(v=>v>0?Math.log10(v):null);
          return {...pairs(fields[i],q.forecast_s.map(x=>x*1000),energy(y),energy(h)),x:time,y:'log₁₀ E'};
        }
        const k=i>=8?'u':'psi',start=(i-2)%3*16+Math.floor((i-2)%6/3)*8;
        const xs=q.query[k].indices.slice(start,start+8).map(a=>a[2]);
        return {...pairs(fields[i],xs,y[k].slice(start,start+8),h?.[k].slice(start,start+8)),x:l('Mesh node','网格节点'),y:k};
      };
      add(l('Growth rate γ','增长率 γ'),y.gamma_s_inv,h?.gamma_s_inv,'s⁻¹');
    }
    const j=T.field=clamp(T.field,0,fields.length-1);
    return {fields,metrics,...opt,...draw(j)};
  }
  function modelInput(ex){
    const p=ex.q.payload;
    const sources=[];
    const field=(name,o,k)=>sources.push({name,...o,k});
    if(p.detail){
      for(const [k,v] of Object.entries(p.detail))field('Dα · '+k.toUpperCase(),{ms:p.ms,values:v,unit:'V'},k);
      for(const [k,v] of Object.entries(p.context)){
        if(!['ms','bin_ms'].includes(k))field(l('History','历史')+' · '+k,
          {ms:p.context.ms,values:v,unit:({ip:'kA',ne:'10¹⁹ m⁻²',w:'kJ',nbi:'MW',prad:'MW'})[k]||'V',stat:['min','max']},k);
      }
    }
    for(const [k,o] of Object.entries(p.observations||{})){
      const info={...o};
      if(T.task==='E01'&&['da','sxr','saddle'].includes(k)){
        info.stat=[l('Median','中位数'),k==='saddle'?l('Max |x|','最大绝对值'):l('Max','最大值')];
      }
      if(T.task==='S03'&&['energy','u','psi'].includes(k)){
        info.ms=p.history_s.map(t=>t*1000);
        if(k==='energy')info.stat=[l('Magnetic','磁能'),l('Kinetic','动能')];
      }
      field(k,info,k);
    }
    for(const [k,o] of Object.entries(p.replay||{}))field(l('Actuator','执行器')+' · '+k,o,k);
    if(p.coil_geometry)field(l('Coil geometry','线圈几何'),{},'coils');
    if(p.static_mesh)p.static_mesh.rows.forEach((k,i)=>field(l('Mesh','网格')+' · '+k,{values:p.static_mesh.eq[i]},k));
    const d=sources[T.field=clamp(T.field,0,sources.length-1)];
    const fields=sources.map(d=>d.name),title=d.name;
    const arr=d.values, axis=d.axes||[],units=unit(d.unit);
    const xy={x:'R (m)',y:'Z (m)',spatial:true};
    if(d.k==='coils'){
      const g=p.coil_geometry,sol=g.elements[g.cs_current],sets=[];
      function coil(r,z,w,h,color,name){
        const xy=[[r-w/2,z-h/2],[r+w/2,z-h/2],[r+w/2,z+h/2],[r-w/2,z+h/2]];
        sets.push(line(name,xy,color,{close:true,noDots:true,width:1.25}));
      }
      for(const key of g.pf_current_order)for(const [r,w,h,zs] of g.elements[key])for(const z of zs)coil(r,z,w,h,0,sets.length?'':'PF');
      let shown=false;
      for(const [r,w,h] of sol.R_width_height)for(const z of sol.shared_Z){coil(r,z,w,h,1,shown?'':'SOL');shown=true;}
      const anchor=p.efit_anchor?.values;
      if(anchor)sets.push(line(l('Prior boundary','历史边界'),zipped(anchor.lcfs_r,anchor.lcfs_z),2,{close:true}));
      return {fields,sets,title,...xy};
    }
    if(['rz_m','lcfs_RZ_m'].includes(d.k))return {fields,title,...xy,sets:[line(d.k,arr,0,{close:d.k!=='rz_m',scatter:d.k==='rz_m'})]};
    const fieldsInfo=d.shape?l('Source shape ','原始形状 ')+(d.shape.join(' × ')||l('scalar','标量'))+'   ·   '+
      l('Visible samples ','可见采样 ')+(axis.map(row=>row.length).join(' × ')||'1'):'';
    const byTime=Array.isArray(d.ms)&&Array.isArray(arr)&&d.ms.length===arr.length;
    const fieldsNesting=Array.isArray(arr)&&Array.isArray(arr[0]);
    const volume=fieldsNesting&&Array.isArray(arr[0][0]);
    const channels=[];
    let values=arr,xs,xLabel;
    const ch=l('Channel ','通道 ');
    if(fieldsNesting){
      const count=arr[0].length;
      if(volume){
        const sub=arr[0][0].length;
        for(let c=0;c<count;c++)for(let m=0;m<sub;m++)
          channels.push((axis[1]?.[c]??c)+' · '+(d.stat?.[m]??axis[2]?.[m]??m));
        T.channel=clamp(T.channel,0,channels.length-1);
        values=arr.map(row=>row?.[Math.floor(T.channel/sub)]?.[T.channel%sub]??null);
      }else{
        for(let c=0;c<count;c++)channels.push(d.stat?.[c]??ch+(axis[1]?.[c]??c));
        T.channel=clamp(T.channel,0,count-1);
        values=arr.map(row=>row?.[T.channel]??null);
      }
    }
    if(!Array.isArray(values))values=[values];
    if(byTime){xs=d.ms;xLabel=l('Relative time (ms)','相对时间 (ms)');}
    else if(['q','F_Tm','p_Pa'].includes(d.k)&&p.observations?.psi_n){
      xs=p.observations.psi_n.values;xLabel='ψₙ';
    }else{
      xs=axis[0]||values.map((_,i)=>i);xLabel=l('Sample index','采样序号');
    }
    const sets=[line(d.name,zipped(xs,values))];
    return {fields,channels,sets,title:title,x:xLabel,y:units||d.k,note:fieldsInfo};
  }
  function contextPlot(ex){
    const d=ex.context;
    if(d.series){
      const k=Object.keys(d.series);
      const desc={
        ip:[l('Plasma current','等离子体电流'),'kA'],line:[l('Line density','线积分密度'),'10¹⁹ m⁻²'],
        nbi:[l('Neutral beam','中性束加热'),'MW'],prad:[l('Radiated power','辐射功率'),'MW'],da:['Dα','V'],
        wmhd:[l('Stored energy','储能'),'kJ'],te:[l('Electron temperature','电子温度'),'eV'],q95:['q₉₅','']
      };
      const key=k[T.field=clamp(T.field,0,k.length-1)],fields=k.map(s=>desc[s]?.[0]||s);
      const cut=ex.meta.cut_ms,start=cut-d.span[0],end=cut+d.span[1];
      const windows=[[start,d.edge?end:cut,ink[0]]];
      if(d.edge)windows.push([cut-5,cut+5,ink[1]]);
      else if(end>cut)windows.push([cut,end,ink[1]]);
      const lo=(d.edge?cut-40:start)-12,hi=end+12;
      const data=d.series[key].filter(([x])=>!T.zoom||(x>=lo&&x<=hi));
      const note=d.edge?l('Teal shows the causal input. Purple marks the 10 ms window.','青色为因果输入，紫色为中心 10 ms 判断窗口。'):
        (end>cut?l('Teal marks the input and purple the prediction window.','青色为模型输入，紫色为预测区间。'):l('Teal marks the observation window.','青色为观测窗口。'));
      return {fields,title:fields[T.field],sets:[line(fields[T.field],data)],x:l('Discharge time (ms)','放电时间 (ms)'),y:desc[key]?.[1],windows,
        mark:d.event,zoomable:true,note:note+(d.event!=null?l(' Disruption at ',' 破裂时刻 ')+fmt(d.event,6)+' ms.':'')};
    }
    const opt={spatial:true,x:'R (m)',y:'Z (m)'};
    if(d.quad){
      return {...opt,title:l('JOREK mesh','JOREK 网格'),mesh:d,sets:[line(l('Mesh nodes','网格节点'),d.rz,0,{scatter:true,radius:.65})],
        note:l('490 nodes, 476 quadrilaterals','490 个节点，476 个四边形')+' · η '+fmt(d.eta)+' · ν '+fmt(d.visco)};
    }
    const fields=[l('Poloidal section','极向截面')],sets=[];
    if(d.coils)fields.push(l('Coils from above','线圈俯视图'));
    const top=T.field===1&&d.coils;
    if(!top)sets.push(line('LCFS',d.lc,0,{close:true}));
    else Object.assign(opt,{x:'X (m)',y:'Y (m)'});
    if(d.coils)d.coils.forEach((coil,i)=>sets.push(line(i===0?'MU':i===6?'ML':'',
      coil.map(([x,y,z])=>top?[x,y]:[Math.hypot(x,y),z]),i<6?2:1,{close:true,width:1.4,dash:top&&i<6,opacity:.78})));
    return {...opt,fields,sets,title:fields[T.field],note:'Soloviev · n = '+ex.meta.n+' · vac_a = '+d.vac};
  }
  const view=$('pred-content');
  function raw(ex){
    const data=[
      [l('Model input','模型输入'),{system:ex.q.system,payload:ex.q.payload}],
      [l('Reference','参考答案'),ex.y],[l('Response','原始回答'),selected(ex).raw],
      [l('Field index','字段索引'),{input:Object.fromEntries(Object.entries(ex.q.payload.observations||{}).map(([k,{values,...info}])=>[k,info])),query:ex.q.payload.query}]
    ];
    if(!T.reveal)data.splice(1,2);
    if(T.field>=data.length)T.field=0;
    view.innerHTML='<div class="p-raw"><div><select id="p-source" aria-label="'+l('JSON source','JSON 内容')+'">'+data.map(([k],i)=>option(k,i)).join('')+'</select><span class="mono">'+esc(ex.q.id)+'</span><button id="p-copy" class="text-link">'+l('Copy','复制')+'</button></div><pre tabindex="0" translate="no"></pre></div>';
    const pre=view.querySelector('pre'),item=data[T.field][1];
    pre.textContent=typeof item==='string'?item:JSON.stringify(item,null,2);
    const s=$('p-source');s.value=T.field;s.onchange=()=>{T.field=+s.value;raw(ex);$('p-source').focus({preventScroll:true});};
    $('p-copy').onclick=async ev=>{
      const btn=ev.currentTarget;
      try{await navigator.clipboard.writeText(pre.textContent);btn.textContent=l('Copied','复制成功');}
      catch{const sel=getSelection(),range=document.createRange();range.selectNodeContents(pre);sel.removeAllRanges();sel.addRange(range);btn.textContent=l('Select and copy','选中并复制');}
    };
  }
  const show=v=>typeof v==='string'?esc(v):fmt(v,5);
  function paint(ex){
    const r=selected(ex);
    if(T.view===3){plot(null);raw(ex);return;}
    const data=[comparison,modelInput,contextPlot][T.view](ex);
    const picker=(fields,key,idx,label)=>fields?.length>1?
      '<select id="'+key+'" aria-label="'+label+'">'+fields.map(option).join('')+'</select>':'';
    const fields=picker(data.fields,'p-field',T.field,l('Quantity','物理量'))||'<strong>'+esc(data.title)+'</strong>';
    const channels=picker(data.channels,'p-channel',T.channel,l('Channel','通道'));
    const zoom=data.zoomable?'<button class="text-link" id="p-zoom">'+(T.zoom?l('Full discharge','整炮视图'):l('Zoom to window','放大任务窗口'))+'</button>':'';
    const stats=data.metrics?.length?'<div class="p-pairs">'+data.metrics.map(([tag,a,b,u])=>
      '<div><span>'+esc(tag)+(u?' / '+esc(unit(u)):'')+'</span><strong>'+show(a)+'</strong><b>'+show(b)+'</b></div>').join('')+'</div>':'';
    const ctx=ex.meta.shot?'MAST #'+ex.meta.shot+' · '+ex.meta.cut_ms+' ms':T.task==='S03'?'JOREK · n = '+ex.meta.n:ex.meta.family+' · n = '+ex.meta.n;
    const invalidInfo=!T.view&&!r.valid?'<div class="p-invalid">'+esc(pred())+' · '+invalid()+' · '+esc(l(r.err,r.err.replace(/^invalid /,'无效字段 ')))+'</div>':'';
    view.innerHTML='<div class="p-detail"><div class="p-signal"><div class="p-signal-head">'+fields+channels+zoom+'<small>'+esc(ctx)+'</small></div>'+
      invalidInfo+'<div id="p-plot"></div>'+stats+'</div><aside>'+side(ex)+'</aside></div>';
    plot($('p-plot'),data.sets,data);
    for(const [id,k] of [['p-field','field'],['p-channel','channel']]){
      const el=$(id);if(!el)continue;
      el.value=T[k];
      el.onchange=()=>{T[k]=+el.value;if(k==='field')T.channel=0;paint(ex);$(id)?.focus({preventScroll:true});};
    }
    if($('p-zoom'))$('p-zoom').onclick=()=>{T.zoom=!T.zoom;paint(ex);$('p-zoom').focus({preventScroll:true});};
    view.querySelectorAll('button[data-model]').forEach(btn=>btn.onclick=()=>{
      T.model=+btn.dataset.model;renderMenu();paint(ex);
      view.querySelector('[aria-pressed=true]')?.focus({preventScroll:true});
    });
  }
  const resetFields=()=>{T.field=T.channel=0;T.zoom=false;};
  let seq=0;
  async function update(){
    const revision=++seq;
    renderMenu();
    $('pred-export').disabled=true;
    view.setAttribute('aria-busy','true');
    view.innerHTML='<div class="p-placeholder">'+l('Loading example…','正在加载示例…')+'</div>';
    const key=entry();
    let ex;
    try{ex=await load(key);}
    catch(err){
      if(revision!==seq)return;
      view.setAttribute('aria-busy','false');
      view.innerHTML='<div class="p-placeholder">'+l('Example unavailable.','暂时无法加载示例。')+' <button class="text-link">'+l('Try again','重试')+'</button></div>';
      view.querySelector('button').onclick=update;return;
    }
    if(revision!==seq)return;
    paint(ex);
    view.setAttribute('aria-busy','false');
    $('pred-live').textContent=key+' · '+pred()+' · '+name(T.task);
    $('pred-export').disabled=false;
    $('pred-export').onclick=()=>{
      const sample=T.reveal?ex:{q:ex.q};
      download('FUABench-'+key+(T.reveal?'':'-input')+'.json',JSON.stringify(sample,null,2),'application/json');
    };
  }
  function setTask(task,model){
    if(compactTask&&task!==compactTask){compactTask=task;renderCompact();}
    T.task=task;T.model=model;T.number=1;T.view=T.reveal?0:1;
    resetFields();update();
  }
  $('pred-task').onchange=ev=>setTask(ev.target.value,T.model);
  $('pred-model').onchange=ev=>{T.model=+ev.target.value;update();};
  $('pred-answer').onclick=()=>{
    T.reveal=!T.reveal;T.view=T.reveal?0:1;resetFields();update();
  };
  A.switcher('pred-views',i=>{
    if(!T.reveal&&(i===0||i===2)){A.setPressed($('pred-views'),T.view);return;}
    T.view=i;resetFields();update();
  },null);
  A.switcher('pred-measures',i=>{T.metric=i;renderBoard();},null);
  let started=false;
  function init(){
    if(started)return;started=true;
    update();
  }
  renderBoard();renderMenu();
  if('IntersectionObserver' in window){
    const visible=new IntersectionObserver(entries=>{
      if(entries.some(e=>e.isIntersecting)){visible.disconnect();init();}
    },{rootMargin:'450px'});
    visible.observe($('prediction-examples'));
  }else init();
  window.addEventListener('fua:lang',()=>{renderBoard();if(started)update();else renderMenu();});
})();
