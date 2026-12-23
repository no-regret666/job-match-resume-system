'use strict';
const $ = id => document.getElementById(id);
const esc = value => String(value ?? '').replace(/[&<>"']/g, ch => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[ch]));
const paths = {
  file:'M14 2H5v20h14V7z M14 2v6h5 M9 12h6 M9 16h5',
  bag:'M3 7h18v14H3z M8 7V3h8v4 M3 11q9 6 18 0 M12 12v3',
  upload:'M12 16V3 M6 9l6-6 6 6 M3 15v6h18v-6',
  download:'M12 3v13 M6 10l6 6 6-6 M3 16v5h18v-5',
  shield:'M12 2l9 4v5q0 7-9 11-9-4-9-11V6z M8 12l3 3 5-6',
  arrow:'M4 12h16 M14 6l6 6-6 6',clear:'M4 6h16 M6 6l1 15h10l1-15 M9 6V3h6v3 M10 10v7 M14 10v7',
  book:'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14',
  spark:'M10 4q0 9-8 9 8 0 8 9 0-9 8-9-8 0-8-9 M19 2v6 M16 5h6',
  copy:'M9 9h12v12H9z M15 6V3H3v12h3'
};
function icon(name) {
  return `<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`;
}
document.querySelectorAll('[data-icon]').forEach(el => el.innerHTML = icon(el.dataset.icon));
let jobs = [], runtime, current, revision = 0, analyzing = false;
const defaultHint = $('parse').textContent;
const pair = () => ({resume:$('resume').value.trim(),jd:$('jd').value.trim()});
const tag = (s, type='quiet') => `<span class="tag ${type}">${esc(s)}</span>`;
function message(s=''){
  $('message').textContent = s;
  $('message').hidden = !s;
  if (s) $('message').scrollIntoView({block:'nearest'});
}
async function api(url, body) {
  const options = body instanceof FormData ? {method:'POST',body}
    : body ? {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)} : {};
  const res = await fetch('/api/'+url,options);
  const data = await res.json().catch(()=>({detail:'服务响应异常，请检查本地服务。'}));
  if (!res.ok) throw Error(data.detail || '请求失败，请稍后重试。');
  return data;
}
function modal(title, html) {
  $('heading').textContent = title;
  $('content').innerHTML = html;
  if (!$('modal').open) $('modal').showModal();
}
$('close').onclick = () => $('modal').close();
function invalidate(){
  revision++;
  $('report').hidden = true;
  current = null;
  $('cvCount').textContent = $('resume').value.length+' 字';
  $('jdCount').textContent = $('jd').value.length+' 字';
  message();
}
function selectJob(i) {
  $('job').value = i;
  $('jd').value = jobs[i].jd;
  invalidate();
}
$('job').onchange = () => { if ($('job').value!=='') selectJob(+$('job').value); };
$('resume').oninput = () => { $('parse').textContent=defaultHint; invalidate(); };
$('jd').oninput = () => { $('job').value='';invalidate(); };
$('clear').onclick = () => {
  $('resume').value = $('jd').value = $('job').value = $('file').value = '';
  $('parse').textContent = defaultHint;
  invalidate();
  $('resume').focus();
};
$('upload').onclick = () => $('file').click();
$('file').onchange = async event => {
  const file=event.target.files[0];
  if (!file) return;
  event.target.value='';
  if (file.size>10485760) return message('文件超过 10 MB，请压缩后上传。');
  const rev=revision;
  const form=new FormData();
  form.append('file',file);
  $('upload').disabled=true;
  $('parse').textContent='正在解析，请稍候…';
  try {
    const d=await api('resume/parse',form);
    if (revision!==rev) { $('parse').textContent='文本有改动，已保留原输入。'; return; }
    $('resume').value=d.text;
    invalidate();
    $('parse').textContent=d.source+(d.source.includes('ocr')?' · 置信度 '+Math.round(d.confidence*100)+'%':'')+(d.truncated?' · 已截断':'')+' · 请校对文本';
  } catch(e){ $('parse').textContent=defaultHint;message(e.message); }
  finally { $('upload').disabled=false; }
};
function options(){
  return jobs.map((j,i)=>`<option value="${i}">${esc(j.title)}</option>`).join('');
}
function sample(i,n){
  $('resume').value=jobs[i].cases[n][1];
  $('parse').textContent='虚构样例 · '+jobs[i].title+' · 可直接编辑';
  selectJob(i);
  $('modal').close();
  location.hash='match';
  window.scrollTo(0,0);
  run(false,false);
}
$('examples').onclick=()=>{
  modal('选择中文样例',`<p>每个岗位有四份虚构简历，标签按岗位职责和明确的硬性要求预设。选择后替换当前输入并运行本地分析。</p><select id="caseJob" aria-label="样例岗位">${options()}</select><div id="caseList"></div>`);
  const sel=$('caseJob');
  sel.value=$('job').value || 0;
  sel.onchange=()=>{
    $('caseList').innerHTML=jobs[sel.value].cases.map(([label,resume,reason],n)=>`<button class="case" data-case="${n}">${tag(label?'阳性':'阴性',label?'ok':'gap')}<span>${esc(resume.slice(0,42))}…<br><small>${esc(reason)}</small></span></button>`).join('');
    document.querySelectorAll('[data-case]').forEach(el=>el.onclick=()=>sample(+sel.value,+el.dataset.case));
  };
  sel.onchange();
};
async function refreshCloud(){
  runtime=(await api('model-info')).runtime;
  $('redact').hidden=runtime.backend==='hai';
  const hai=runtime.backend==='hai';
  $('cloudState').textContent=(hai?'腾讯云 HAI':'腾讯云')+' · '+(runtime.configured?'已配置':'待配置');
  $('cloudState').classList.toggle('ready',runtime.configured);
  $('privacyNote').textContent=hai?'此页面由 HAI 实例提供，使用虚构简历演示':'默认仅在服务端分析，发送至腾讯云前可预览';
}
function showSetup(){
  const hai=runtime.backend==='hai';
  const help=hai?'<ol><li>只在本组的腾讯云 HAI 实例上运行。</li><li>Windows 请双击项目中的 HAI-demo.cmd，Linux 使用 bash scripts/hai.sh demo。服务已启动时无需重复运行。</li><li>首次分析可能需要加载模型。成功后报告将列出模型、GPU 和耗时。</li></ol><p>此模式在实例内推理。无需 TokenHub 密钥，算力按所选配置计费。</p>'
    :runtime.backend==='tokenhub'?`<p>课程 HAI 实例请使用 <b>job-match-hai.zip</b> 中的启动脚本。当前服务使用 TokenHub，可按下列步骤配置。</p>
    <ol><li>用本人获授权的账号打开<a target="_blank" rel="noopener" href="https://console.cloud.tencent.com/tokenhub/models">腾讯云模型广场</a>，查看可用额度。</li>
    <li>在<a target="_blank" rel="noopener" href="https://console.cloud.tencent.com/tokenhub/apikey">API Key 管理</a>创建境内模型密钥，限制可访问模型和用量。</li>
    <li>在服务器的环境变量或项目根目录 .env 中填写 TENCENT_API_KEY，保存后重新检查。</li></ol><p>页面不会展示密钥。云端分析可能消耗额度，离线分析不调用云接口。</p>`:'';
  const status=runtime.configured?(hai?'已找到模型文件。':'已读取密钥。')+'请以实际推理结果为准。':runtime.hint;
  modal(runtime.platform,`<p>当前模型 <b>${esc(runtime.model||'未指定')}</b>，${esc(status)}</p>${help}<div class="buttons"><button id="recheck" class="primary">重新检查</button></div>`);
  $('recheck').onclick=async()=>{await refreshCloud();showSetup();};
}
$('cloudState').onclick=async()=>{try{await refreshCloud();showSetup();}catch(e){message(e.message);}};
function valid(){
  if (pair().resume.length<10 || pair().jd.length<10){message('请分别输入至少 10 个字的简历和岗位描述。');return false;}
  return true;
}
$('redact').onclick=async()=>{
  const rev=revision, original=pair();
  if(original.resume.length<10) return message('请先上传或填写简历。');
  try {
    const data=await api('cloud-preview',{resume:original.resume,jd:original.jd.length>=10?original.jd:'本次只检查简历中的个人信息'});
    if(rev!==revision) return;
    modal('检查简历中的个人信息',`<p>下面是准备给混元的简历文字，最多取 4,000 字。已尝试遮盖电话、邮箱等信息。请手动删除仍可识别你的姓名、学校、住址和单位。此次检查仅在本机完成。</p>
      <textarea id="checkedResume" aria-label="可编辑的简历预览" maxlength="4000"></textarea>
      <p class="small" id="checkHint">可以复制到远程桌面的「我的简历」，或替换工作台中的文字。原文件保持不变。</p>
      <div class="buttons"><button id="copyText">复制文本</button><button class="primary" id="applyText">替换简历文本</button></div>`);
    const field=$('checkedResume');
    field.value=data.简历;
    $('copyText').onclick=async()=>{
      try{await navigator.clipboard.writeText(field.value);$('checkHint').textContent='已复制。粘贴到需要的位置后，请清空剪贴板中的私人信息。';}
      catch{field.select();$('checkHint').textContent='已选中，请按 ⌘C 或 Ctrl+C 复制。';}
    };
    $('applyText').onclick=()=>{
      if(field.value.trim().length<10){$('checkHint').textContent='请至少保留 10 个字。';return;}
      if(rev===revision){
        $('resume').value=field.value.trim();
        $('parse').textContent='已使用检查后的简历文字';
        invalidate();
      }
      $('modal').close();
    };
  }catch(e){message(e.message);}
};
$('modal').addEventListener('close',()=>{if(!$('modal').open) $('content').replaceChildren();});
$('cloud').onclick=async()=>{
  if (!valid()) return;
  try {
    await refreshCloud();
    if (!runtime.configured) return showSetup();
    const rev=revision;
    const data=await api('cloud-preview',pair());
    if (rev!==revision) return;
    const hai=runtime.backend==='hai';
    modal(hai?'确认在 HAI 实例内推理':'确认发送至腾讯云',`<p>仅发送下方文本给 ${esc(runtime.model)}，最多取简历 4,000 字和岗位 2,000 字。自动遮盖可能遗漏个人信息，请先核对。${hai?'推理在当前实例内完成，运行中的算力会计费。':'每次分析调用一次，可能计费。'}</p><h3>简历</h3><pre>${esc(data.简历)}</pre><h3>岗位</h3><pre>${esc(data.岗位)}</pre><h3>技能核对</h3><p>已命中技能　${esc(data.已命中技能.join("、")||"无")}<br>未找到实操证据　${esc(data.未找到实操证据.join("、")||"无")}</p><div class="buttons"><button id="cancel">返回修改</button><button class="primary" id="confirm">确认分析</button></div>`);
    $('cancel').onclick=()=>$('modal').close();
    $('confirm').onclick=()=>{ $('modal').close(); if (revision===rev) run(true,true); };
  }catch(e){ message(e.message); }
};
function condition(label, rule, unit=''){
  const fmt=v=>v==null?'未说明':v+unit;
  const desc=rule.required?`${fmt(rule.actual)} / 要求 ${fmt(rule.required)}`:fmt(rule.actual);
  return `<div class="row"><span>${label}</span><small>${esc(desc)}</small>${!rule.required?tag('不限'):rule.met===null?tag('待核实'):rule.met?tag('满足','ok'):tag('不满足','gap')}</div>`;
}
function renderReport(d){
  const b=d.score_breakdown,c=d.cloud,r=d.hard_requirements,live=c.status==='success';
  $('source').textContent=(live?c.platform+' · '+c.model:'本地规则')+' · '+d.duration_ms+' ms';
  $('source').classList.toggle('live',live);
  const formula=b.total?`技能加权命中 ${b.earned} / ${b.total}，覆盖率 ${b.lexical}%。普通技能计 2 点，加分技能计 1 点。`:'未提取到技能词。';
  const weights=live?`职责相关性 ${b.semantic} 分，占 ${Math.round(b.semantic_weight*100)}%，其余为技能覆盖率。`:'本地分析仅按技能覆盖率计算基础分。';
  const list=items=>items.map(v=>`<li>${esc(v)}</li>`).join('');
  $('analysis').innerHTML=`
  ${c.status==='fallback'?`<div class="warn">${esc(c.message)}</div>`:''}
  <div class="card">
    <div class="summary">
      <section class="flex"><div class="ring" style="--score:${d.score??0}"><strong>${d.score??'—'}</strong><small>匹配分</small></div>
        <div><b>${esc(d.verdict)}</b><p class="small">命中 ${d.matched_skills.length} / ${d.evidence.length} 项技能</p></div>
      </section>
      <section><small>匹配技能</small><div class="tags">${d.matched_skills.map(s=>tag(s,'ok')).join('')||'暂无命中'}</div>
        <small>简历未体现</small><div class="tags">${d.gaps.map(s=>tag(s,'gap')).join('')||(d.evidence.length?'已覆盖识别出的技能':'待补充岗位描述')}</div>
      </section>
      <section>${condition('学历',r.education)}${condition('经验',r.years_experience,' 年')}<div class="row"><small>硬性条件扣分</small><b>${b.hard_penalty} 分</b></div></section>
    </div>
    <details class="detail"><summary>评分怎么算？</summary>${formula}${weights}每项明确不满足的硬性条件扣 20 分，并单独提示。缺失信息需核实。云端职责相关性低于 40 分时提示复核。满足门槛且分数达到 ${d.threshold} 分时建议优先考虑。${d.english_experiment?`<p>单独的英文逻辑回归实验分数 ${d.english_experiment.score}，阈值 ${d.english_experiment.threshold*100} 分，不计入总分。</p>`:''}</details>
  </div>
  ${live?`<div class="card"><h2><i>${icon('spark')}</i> 腾讯云语义分析 · 职责相关性 ${esc(b.semantic)} 分</h2><p class="reason">${esc(c.reason)}</p><div class="note">改写参考　${esc(c.rewrite)}</div><p class="small">${esc(c.model)} · ${c.latency_ms} ms · ${esc(c.tokens??'未返回')} tokens · ${c.backend==='hai'?'实例显卡 '+esc(c.device):'请求编号 '+esc(c.request_id||'未返回')}</p></div>`:''}
  <div class="grid">
    <div class="card"><h2>技能证据</h2><div class="list">${d.evidence.map(e=>`<div class="evidence">${tag(e.skill,e.resume?'ok':'gap')}<div>${esc(e.resume||(e.mention?'仅提及，未计分 · '+e.mention:'简历中未找到对应证据'))}<small>${e.optional?'加分项':'岗位'}　${esc(e.job)}</small></div></div>`).join('')||'岗位要求中暂未识别出技能词。'}</div></div>
    <div class="card"><h2>简历优化建议</h2><ol>${list(d.suggestions)}</ol><p class="note small">${esc(d.disclaimer)}</p></div>
  </div>`;
  $('report').hidden=false;
}
async function run(use_cloud, scroll){
  if (!valid() || analyzing) return;
  const rev=revision;
  analyzing=true;
  message();
  const button=$(use_cloud?'cloud':'local'),old=button.innerHTML;
  button.textContent=use_cloud?'混元分析中…':'分析中…';
  $('local').disabled=$('cloud').disabled=true;
  try{
    const d=await api('analyze',{...pair(),use_cloud});
    if (rev!==revision) return;
    current=d;
    renderReport(d);
    if (scroll) $('report').scrollIntoView({behavior:'smooth',block:'start'});
  }catch(e){message(e.message);}
  finally{analyzing=false;button.innerHTML=old;$('local').disabled=$('cloud').disabled=false;}
}
$('local').onclick=()=>run(false,true);
$('copy').onclick=async()=>{
  if (!current) return;
  const text='职向 · '+$('source').textContent+'\n'+$('analysis').innerText;
  try{await navigator.clipboard.writeText(text);$('copy').textContent='已复制';setTimeout(()=>$('copy').innerHTML='<i>'+icon('copy')+'</i>复制报告',1400);}
  catch{modal('请选中以下文字复制',`<pre>${esc(text)}</pre>`);}
};
$('print').onclick=()=>{
  const detail=$('analysis').querySelector('details');
  const original=detail.open;
  detail.open=true;
  window.print();
  detail.open=original;
};
$('compare').onclick=()=>location.hash='rank';

async function rank(){
  $('ranking').textContent='正在比较岗位…';
  if (pair().resume.length<10) { $('ranking').textContent='请先在岗位匹配页输入至少 10 个字的简历。';return; }
  const rows=await api('recommend',{resume:pair().resume});
  $('ranking').innerHTML=`<section class="card">${rows.map((r,i)=>`<div class="rankline">
    <small>${String(i+1).padStart(2,'0')}</small>
    <div><b>${esc(r.title)}</b><br><small>${r.gaps.length?'待补 '+esc(r.gaps.join('、')):'已覆盖技能要求'}</small></div>
    <div class="track"><span style="width:${r.score}%"></span></div><strong>${r.score} 分</strong>
    ${tag(r.verdict,r.label?'ok':'gap')}<button class="link" data-pick="${r.index}">查看报告</button></div>`).join('')}</section>`;
  document.querySelectorAll('[data-pick]').forEach(btn=>btn.onclick=()=>{
    selectJob(+btn.dataset.pick);location.hash='match';run(false,true);
  });
}
function table(headers,rows){
  return `<div class="scroll"><table><thead><tr>${headers.map(s=>`<th>${esc(s)}</th>`).join('')}</tr></thead><tbody>${rows.map(row=>`<tr>${row.map(s=>`<td>${esc(s)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
}
const pct=x=>(x*100).toFixed(2)+'%';
const number=x=>x.toLocaleString('zh-CN');
async function dataPage(){
  const data=await api('dataset-summary');
  const {source:s,report:r,chinese:c}=data,m=c.metrics;
  const splitRow=(label,v)=>[label,v.jobs,number(v.pairs),number(v.positive),number(v.negative)];
  const metricRow=(label,v)=>[label,v.threshold,pct(v.accuracy),pct(v.precision),pct(v.recall),v.f1.toFixed(4)];
  const perf=data.performance, hai=data.hai_evaluation, fusion=hai?.metrics;
  const haiCard=hai?`<section class="card"><h2>腾讯云 HAI 实测记录</h2>
    <p>${esc(hai.model)} · ${esc(hai.device.join('、')||'未取得设备信息')} · ${esc(new Date(hai.utc).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai'}))}（北京时间）</p>
    <p>计划 ${hai.planned} 对，已请求 ${hai.requested} 对。混元返回有效结果 <b>${hai.completed} 对</b>，回退 ${hai.fallback} 对。${hai.completed?`成功调用的中位耗时 <b>${(hai.median_ms/1000).toFixed(2)} 秒</b>，P95 为 <b>${(hai.p95_ms/1000).toFixed(2)} 秒</b>。`:''}</p>
    ${fusion?table(['中文开发样例','判对','误报','漏报','精确率','召回率','F1'],[['仅规则',m],['规则与混元融合',fusion]].map(([name,v])=>[name,v.tp+v.tn,v.fp,v.fn,pct(v.precision),pct(v.recall),v.f1.toFixed(4)])):'<p>本次未获得全部样例的有效预测，未统计融合分类指标。</p>'}
    <small>上次批测记录，非本次交互计时。仅用自编样例，未评估改写质量或真实投递效果。</small></section>`:'';

  const wrong=c.results.map((v,i)=>({...v,i})).filter(v=>v.actual!==v.expected);
  $('evaluation').innerHTML=`
    <section class="card"><h2>中文功能验证</h2>
    <p>${jobs.length} 个岗位，${c.pairs} 对自编虚构样例，阳性 ${c.positive} 对、阴性 ${c.negative} 对。按岗位任务与硬性要求预设标签，未参与英文模型训练。</p>
    <div class="grid"><div><h3>本地规则判对 <b>${m.tp+m.tn} / ${c.pairs}</b> 对</h3>
    ${table(['预设标签','预测阳性','预测阴性'],[['阳性',m.tp,m.fn],['阴性',m.fp,m.tn]])}
    <p>加入实操语境检查前判对 ${c.before.tp+c.before.tn} 对，修正了 ${c.before.fp-m.fp} 个误报。样例用于回归检查，不能代表真实招聘效果或腾讯云准确率。</p></div>
    <div><h3>复现误判</h3>${wrong.map(v=>`<div><button class="link" data-wrong="${v.i}">${v.actual?'误报':'漏报'}　${esc(v.title)}　${v.score} 分</button><small>${esc(v.reason)}</small></div>`).join('')}</div></div></section>
    ${haiCard}
    <section class="card"><h2>本机接口性能</h2><p>预热 ${perf.warmup} 次后串行测试 ${perf.requests} 次，成功 ${perf.success} 次。中位耗时 <b>${perf.p50_ms} ms</b>，95% 的请求在 <b>${perf.p95_ms} ms</b> 内完成。</p>
    <small>${esc(perf.os==='Darwin'?'macOS':perf.os)} ${esc(perf.arch)} · Python ${esc(perf.python)} · FastAPI TestClient 进程内测量，不含网络、文件解析和腾讯云推理。</small></section>
    <section class="card"><h2>英文公开数据集</h2>
    <p>来源为 <a href="${esc(s.source)}" target="_blank" rel="noopener">cnamuangtoun / resume-job-description-fit</a>。沿用原始标签，Good Fit 为阳性，No Fit 为阴性。</p>
    <div class="grid"><div><h3><b>${number(data.pairs)}</b> 对有效样本</h3>
    <div class="track split"><span style="width:${pct(data.positive/data.pairs)}"></span><span style="flex:1"></span></div>
    <div class="row"><span>阳性 ${number(data.positive)}</span><span>阴性 ${number(data.negative)}</span></div>
    <p>原始 ${number(Object.values(s.raw_labels).reduce((a,b)=>a+b))} 条。剔除标签冲突 ${s.excluded.conflict} 条、重复 ${s.excluded.duplicates} 条、其余 Potential Fit ${number(s.excluded.ambiguous)} 条。保留 ${data.resumes} 份简历与 ${data.jobs} 个岗位。</p>
    <p>要求双方文本各至少 40 字符，配对唯一、标签明确、特征有效。只保留匿名编号、标签与数值特征。</p></div>
    <div>${table(['划分','岗位','配对','阳性','阴性'],[splitRow('训练',data.split.train),splitRow('验证',data.split.validation),splitRow('测试',data.split.test),splitRow('合计',data)])}
    <p>保留原始测试岗位。其余岗位按描述分组，种子 ${s.seed}，约 8∶2 划分训练与验证集。相同岗位不会跨集合。</p></div></div></section>
    ${r?`<section class="card"><h2>英文离线分类实验</h2><p>仅在验证集选择 F1 最高的阈值。模型比较使用同一批 ${number(data.split.test.pairs)} 对测试样本，训练与测试共享 ${r.shared_resumes_train_test} 份简历。</p>
    ${table(['方法','阈值','准确率','精确率','召回率','F1'],[metricRow('词频余弦基线',r.baseline),metricRow('逻辑回归',r.logistic),metricRow('逻辑回归 + 相似岗位先验',r.contextual)])}
    <p>六个特征衡量词频、相邻词和技能重叠。扩展模型还参考训练集中相似岗位的阳性比例。实际中文分析单独计算，不套用英文阈值。</p>
    <details class="detail"><summary>查看数据版本和混淆矩阵</summary>${table(['方法','真阳性','假阳性','真阴性','假阴性'],[r.baseline,r.logistic,r.contextual].map((m,i)=>[['词频余弦','逻辑回归','加入岗位先验'][i],m.tp,m.fp,m.tn,m.fn]))}<pre>数据 SHA-256　${r.dataset_sha256}\n模型 SHA-256　${r.model_sha256}</pre></details></section>`:'<p>数据或模型版本已变更，请重新运行训练评估。</p>'}`;
  document.querySelectorAll('[data-wrong]').forEach(el=>el.onclick=()=>{
    let n=+el.dataset.wrong;
    for(let i=0;i<jobs.length;i++){
      if(n<jobs[i].cases.length) return sample(i,n);
      n-=jobs[i].cases.length;
    }
  });
}
async function route(){
  const name=['data','rank'].includes(location.hash.slice(1))?location.hash.slice(1):'match';
  for(const key of ['match','data','rank']) $(key).hidden=name!==key;
  document.querySelectorAll('nav a').forEach(a=>a.classList.toggle('active',a.hash==='#'+name));
  message();window.scrollTo(0,0);
  try{if(name==='data') await dataPage(); if(name==='rank') await rank();}catch(e){message(e.message);}
}
async function start(){
  jobs=await api('jobs');
  $('job').innerHTML=options()+'<option disabled value="">自定义岗位</option>';
  selectJob(0);
  $('resume').value=jobs[0].cases[0][1];
  invalidate();
  await run(false,false);
  window.addEventListener('hashchange',route);
  await route();
  await refreshCloud();
}
start().catch(e=>message(e.message));
