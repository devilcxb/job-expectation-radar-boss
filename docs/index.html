<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>岗位期望雷达 · Job Expectation Radar</title>
<style>
  :root{
    --bg:#f6f7f9; --card:#ffffff; --text:#1b1f24; --muted:#6b7280; --line:#e5e7eb;
    --accent:#0f8a8a; --accent-soft:#e3f3f2; --warn:#b45309; --warn-soft:#fef3c7;
    --bar:#0f8a8a; --bar-track:#eef1f3; --shadow:0 1px 3px rgba(0,0,0,.05),0 8px 24px rgba(0,0,0,.04);
  }
  @media (prefers-color-scheme: dark){
    :root{
      --bg:#111418; --card:#1a1f25; --text:#e6e9ed; --muted:#9aa4af; --line:#2a313a;
      --accent:#4fd1c5; --accent-soft:#16332f; --warn:#fbbf24; --warn-soft:#3a3016;
      --bar:#4fd1c5; --bar-track:#242c34; --shadow:0 1px 3px rgba(0,0,0,.3),0 8px 24px rgba(0,0,0,.25);
    }
  }
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--text);font:15px/1.7 -apple-system,BlinkMacSystemFont,"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif}
  .wrap{max-width:1080px;margin:0 auto;padding:40px 22px 80px}
  header{margin-bottom:28px}
  h1{font-size:30px;line-height:1.3;margin:0 0 10px;letter-spacing:-.4px}
  .sub{color:var(--muted);font-size:15px;margin:0 0 16px;max-width:820px}
  .badges{display:flex;gap:8px;flex-wrap:wrap}
  .badge{background:var(--accent-soft);color:var(--accent);border:1px solid var(--line);border-radius:999px;padding:4px 12px;font-size:12px;font-weight:600}
  .kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:26px 0 34px}
  .kpi{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px 20px;box-shadow:var(--shadow)}
  .kpi b{display:block;font-size:30px;line-height:1.2;letter-spacing:-1px}
  .kpi span{color:var(--muted);font-size:12px}
  section{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:24px 26px;margin-bottom:20px;box-shadow:var(--shadow)}
  h2{font-size:19px;margin:0 0 6px}
  .hint{color:var(--muted);font-size:13px;margin:0 0 20px}
  .row{display:grid;grid-template-columns:190px 1fr 62px;gap:12px;align-items:center;margin:11px 0}
  .row .name{font-size:13px;font-weight:600}
  .track{height:12px;background:var(--bar-track);border-radius:99px;overflow:hidden}
  .fill{height:100%;background:var(--bar);border-radius:99px;width:0;transition:width .8s cubic-bezier(.2,.8,.2,1)}
  .pct{text-align:right;font-size:13px;color:var(--muted);font-variant-numeric:tabular-nums}
  .examples{margin-top:14px;padding:14px 16px;border-left:3px solid var(--accent);background:var(--accent-soft);border-radius:0 10px 10px 0;font-size:13px;display:none}
  .examples.show{display:block}
  .examples .q{margin:6px 0;color:var(--text)}
  .examples .q i{color:var(--muted);font-style:normal}
  .chips{display:flex;flex-wrap:wrap;gap:8px}
  .chip{border:1px solid var(--line);border-radius:8px;padding:7px 11px;font-size:13px;background:var(--bg)}
  .chip b{color:var(--accent);margin-left:6px;font-variant-numeric:tabular-nums}
  table{width:100%;border-collapse:collapse;font-size:13px}
  th,td{text-align:left;padding:10px 8px;border-bottom:1px solid var(--line);vertical-align:top}
  th{color:var(--muted);font-weight:600;font-size:12px}
  td.num{text-align:right;font-variant-numeric:tabular-nums}
  .missing{display:grid;grid-template-columns:repeat(2,1fr);gap:10px}
  .miss{border:1px solid var(--line);border-radius:10px;padding:11px 13px;font-size:13px;background:var(--bg)}
  .miss .dot{display:inline-block;width:7px;height:7px;border-radius:50%;background:var(--warn);margin-right:8px}
  .note{font-size:13px;color:var(--muted)}
  .note strong{color:var(--text)}
  .brands{font-size:13px;color:var(--muted);line-height:2}
  footer{text-align:center;color:var(--muted);font-size:12px;margin-top:30px}
  a{color:var(--accent);text-decoration:none}
  a:hover{text-decoration:underline}
  .callout{background:var(--warn-soft);border:1px solid var(--line);border-radius:12px;padding:14px 16px;font-size:13px;margin-top:14px}
  @media(max-width:720px){.kpis{grid-template-columns:repeat(2,1fr)}.row{grid-template-columns:120px 1fr 50px}.missing{grid-template-columns:1fr}h1{font-size:24px}}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>岗位期望雷达</h1>
    <p class="sub">把招聘平台上「沟通 → 查看职位」的岗位描述批量采集下来，归纳成期望维度、高频关键词与硬性门槛，再对照一份简历，输出「简历还缺哪些信息字段」。只做信息对照，不做能力判断。</p>
    <div class="badges">
      <span class="badge">JD 批量采集</span><span class="badge">维度 / 关键词 / 门槛统计</span>
      <span class="badge">信息字段缺口</span><span class="badge">一键运行 · python3 main.py</span>
    </div>
  </header>

  <div class="kpis" id="kpis"></div>

  <section>
    <h2>一、大家的期望：12 个维度</h2>
    <p class="hint">占比 = 该维度出现在多少份 JD 的任职要求里。点击任一行查看 JD 原句。</p>
    <div id="dims"></div>
    <div class="examples" id="examples"></div>
  </section>

  <section>
    <h2>二、高频关键词</h2>
    <p class="hint">按命中 JD 数排序，反映招聘方的检索语言。</p>
    <div class="chips" id="keywords"></div>
  </section>

  <section>
    <h2>三、硬性门槛</h2>
    <p class="hint">从 JD 原文正则抽取，招聘广告披露口径，含猎头包装成分。</p>
    <table><thead><tr><th>门槛</th><th>命中 JD 数</th><th>例证</th></tr></thead><tbody id="thresholds"></tbody></table>
  </section>

  <section>
    <h2>四、简历需要补充的信息字段</h2>
    <p class="hint">下列字段在简历盘点中未出现；这不是能力缺口，而是「信息字段缺口」。每项写法骨架见报告 02。</p>
    <div class="missing" id="missing"></div>
    <p class="note" style="margin-top:14px">字段的优先级分级与填空式写法骨架见 <a href="../report/02-简历信息缺口清单.md">报告 02</a>。</p>
  </section>

  <section>
    <h2>五、数据来源与口径</h2>
    <p class="note" id="sourcenote"></p>
    <p class="brands" id="brands"></p>
    <div class="callout" id="coverage"></div>
    <p class="note" style="margin-top:14px">
      详细报告：<a href="../report/01-岗位期望图谱.md">01 岗位期望图谱</a> ·
      <a href="../report/02-简历信息缺口清单.md">02 简历信息缺口清单</a> ·
      <a href="../report/03-数据指标.md">03 数据指标</a>
    </p>
  </section>

  <footer>Job Expectation Radar · MIT · 一键运行 python3 main.py · 数据由 scripts/analyze.py 生成</footer>
</div>
<script>
fetch('./data.json').then(r=>r.json()).then(m=>{
  const k=[['语料样本',m.corpus_size],['BOSS 沟通会话',m.boss_conversation_count],['涉及公司',m.boss_brand_count],['期望维度',m.dimensions.length]];
  document.getElementById('kpis').innerHTML=k.map(x=>`<div class="kpi"><b>${x[1]}</b><span>${x[0]}</span></div>`).join('');

  const dims=document.getElementById('dims'), ex=document.getElementById('examples');
  dims.innerHTML=m.dimensions.map((d,i)=>`<div class="row" data-i="${i}" style="cursor:pointer">
    <div class="name">${d.name}</div><div class="track"><div class="fill" data-w="${d.ratio}"></div></div><div class="pct">${d.ratio}%</div></div>`).join('');
  requestAnimationFrame(()=>document.querySelectorAll('.fill').forEach(f=>f.style.width=f.dataset.w+'%'));
  dims.addEventListener('click',e=>{
    const row=e.target.closest('.row'); if(!row) return;
    const d=m.dimensions[+row.dataset.i];
    ex.innerHTML=`<strong>${d.name} · ${d.count}/${m.corpus_size} 份 JD</strong>`+
      (d.examples.length?d.examples.map(q=>`<div class="q"><i>${q.jd}：</i>${q.quote}</div>`).join(''):'<div class="q">该维度暂无摘录原句</div>');
    ex.classList.add('show');
  });

  document.getElementById('keywords').innerHTML=m.keywords.slice(0,24).map(k=>`<span class="chip">${k.word}<b>${k.count}</b></span>`).join('');
  document.getElementById('thresholds').innerHTML=m.thresholds.map(t=>`<tr><td>${t.name}</td><td class="num">${t.count}</td><td class="note">${(t.examples||[]).slice(0,2).join('；')||'—'}</td></tr>`).join('');
  const miss=m.resume_fields.filter(f=>!f.present);
  document.getElementById('missing').innerHTML=miss.map(f=>`<div class="miss"><span class="dot"></span>${f.field}</div>`).join('');
  document.getElementById('sourcenote').innerHTML=`<strong>${m.external_corpus_size}</strong> 份外部 JD 语料（任职要求摘录，来源链接见 <code>data/raw/jd-corpus.json</code>），
    加上 <strong>${m.boss_jd_count}</strong> 份招聘平台实采 JD 正文；另有 <strong>${m.boss_conversation_count}</strong> 条沟通会话、<strong>${m.delivery_count}</strong> 张投递卡片作为样本画像。
    频次为对语料的归纳，不是全市场统计；薪酬口径未统一。`;
  const gap=m.boss_conversation_count-m.boss_jd_count;
  document.getElementById('coverage').style.background=gap>0?'var(--warn-soft)':'var(--accent-soft)';
  document.getElementById('coverage').innerHTML=gap>0
    ? `<strong>数据覆盖：</strong>${m.boss_conversation_count} 条沟通会话中实采到 ${m.boss_jd_count} 份 JD 正文，尚有 ${gap} 份未取得。采集链路见 <code>scripts/collect.py</code>，补齐后由 <code>scripts/analyze.py</code> 重算全部指标。`
    : `<strong>数据覆盖：</strong>${m.boss_conversation_count} 条沟通会话对应的 JD 正文已全部实采（${m.boss_jd_count} 份），指标由 <code>scripts/analyze.py</code> 自动生成。`;
  document.getElementById('brands').innerHTML='<strong>会话涉及公司：</strong>'+m.boss_brands.join(' · ');
}).catch(err=>{
  document.getElementById('kpis').innerHTML='<div class="kpi" style="grid-column:1/-1"><span>数据加载失败：请通过 HTTP 服务打开本页（GitHub Pages 或 <code>python3 -m http.server 8000 --directory docs</code>）。<br>'+err+'</span></div>';
});
</script>
</body>
</html>
