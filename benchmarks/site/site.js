"use strict";
const $ = id => document.getElementById(id);
const {leaderboard: board, cases, runs, source_tree: tree} = JSON.parse($("benchmark-data").textContent);
const ids = board.pools.all;
const models = Object.keys(board.models);
const names = {aes128:"AES-128", "rtl-3d-tpu-4x4":"TPU 4×4", "rtl-3d-jpeg":"JPEG",
  "3d-flow-ariane":"Ariane", "3d-flow-swerv":"SweRV", "btassign-swerv":"SweRV", "btassign-bp":"bp"};
const statusText = {valid:"有效",timeout:"超时",invalid:"无效",no_submission:"缺交",tool_error:"工具故障"};
const modeText = {bare:"未加载 Skill",skill:"加载 Skill",practice:"练习"};
const short = id => names[id] || cases[id].title;
const label = id => id === "aes128" ? "全流程" : cases[id].title.split(" · ")[0];
const pretty = name => name.replace(/^gpt-(\d\.\d)-(.)/, (_,v,c) => "GPT-"+v+" "+c.toUpperCase());
const fmt = value => value == null ? "—" : value.toFixed(2);
const raw = value => value == null ? "—" : Array.isArray(value) ? value.join(" / ") : String(value);
const ranked = runs.filter(r=>r.ranked);
const tabNames = {stages:"分项", flow:"全流程", all:"全部"};
let pool = board.pools.stages.length > 1 ? "stages" : "all";
let stat = "mean";
function el(tag,text,cls) {
  const n = document.createElement(tag);
  if (text != null) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}
function link(title,url) {
  const a = el("a",title);
  a.href = url;
  return a;
}
function row(table,values,header=false) {
  const tr = table.insertRow();
  values.forEach((v,i)=>{
    const cell = el(header || !i ? "th" : "td");
    if(header || !i) cell.scope = header ? "col" : "row";
    cell.append(v instanceof Node ? v : document.createTextNode(v));
    tr.append(cell);
  });
  return tr;
}
function pair(main,sub) {
  const n = el("div",main);
  n.append(el("small",sub));
  return n;
}
$("source").href=tree.split("/tree/")[0];
$("repo").href=tree+"/benchmarks";
for (const [title,val] of [["评测任务",ids.length],["模型配置",models.length],["榜内作答",ranked.length],["有效作答",ranked.filter(r=>r.status==="valid").length]]) {
  $("metrics").append(pair(val,title));
}
for (const [key,group] of Object.entries(board.pools)) {
  if (!group.length) continue;
  const b=el("button",tabNames[key]+" · "+group.length+" 题");
  b.dataset.pool=key;
  b.onclick=()=>{pool=key; render()};
  $("pools").append(b);
}
for(const b of $("stats").children) b.onclick=()=>{stat=b.dataset.stat;render()};
function render() {
  for(const b of $("pools").children) b.setAttribute("aria-pressed",b.dataset.pool===pool);
  for(const b of $("stats").children) b.setAttribute("aria-pressed",b.dataset.stat===stat);
  const group=board.pools[pool];
  const avg=m=>board.models[m].averages[pool];
  const order=[...models].sort((a,b)=>(avg(b)??-1)-(avg(a)??-1));
  const included=order.filter(m=>avg(m)!=null);
  $("ranking-note").textContent="Codex · 未加载 Skill　/　"+group.map(k=>cases[k].display.code).join("、")+"　/　每题 3 次，等权平均，满分 100";
  $("bars").replaceChildren();
  included.forEach((m,i)=>{
    const bar=el("div",null,"bar");
    const track=el("div",null,"track");
    const fill=el("div");
    fill.style.width=avg(m)+"%";
    track.append(fill);
    const pos=included.findIndex(x=>fmt(avg(x))===fmt(avg(m)))+1;
    bar.append(el("span",String(pos).padStart(2,"0"),"rank"), el("strong",pretty(m)),track,el("b",fmt(avg(m))));
    if(pos===1) bar.classList.add("first");
    $("bars").append(bar);
  });
  const missing=order.filter(m=>avg(m)==null);
  $("excluded").textContent=missing.length ? "未覆盖完整题组，未排名　"+missing.map(pretty).join("、") : "所有模型均已覆盖该题组。";
  $("scope").textContent="共 "+runs.length+" 条记录，"+(runs.length-ranked.length)+" 条未纳入榜单。";
  const table=$("grid");
  table.replaceChildren();
  row(table,["模型 / 任务",...ids.map(id=>pair(short(id),label(id))),"覆盖"],true);
  for (const m of order) {
    const scores=board.models[m].scores;
    const cells=ids.map(id=>{
      const items=ranked.filter(r=>r.case===id && r.model===m);
      if (!items.length) return "—";
      const val=stat==="mean" ? scores[id] : stat==="best" ? Math.max(...items.map(r=>r.score_100))
        : 100*items.filter(r=>r.status==="valid").length/items.length;
      const b=el("button",stat==="valid"?Math.round(val)+"%":fmt(val),"heat");
      b.style.setProperty("--tone",String(Math.round(val??0))+"%");
      b.setAttribute("aria-label",pretty(m)+" "+cases[id].title+" "+b.textContent);
      b.onclick=()=>openLog(m,id);
      return b;
    });
    row(table,[pretty(m),...cells,Object.keys(scores).length+" / "+ids.length]);
  }
}
row($("catalog"),["编号","评测任务","考察内容","每次限时","推理档","版本"],true);
row($("anchors"),["任务","合法基线","满分参考","指标顺序"],true);
const topics=["从 RTL 到双层布局、时序与热分析","五种时序及面积约束下的逻辑分层","四种时序工况下的逻辑分层","11 个窗口联合修复，兼顾四种接点条件","11 个窗口的重叠修复与位移优化","384 条信号的键合端子与逃逸资源分配","在另一电路上分配 384 条跨层信号"];
for (const [id,s] of Object.entries(cases)) {
  const d=s.display;
  const active=ids.includes(id);
  const target = id==="3d-flow-swerv" ? "3d-flow" : id.startsWith("btassign") ? "btassign" : s.directory;
  const budget=Math.floor(s.budget_seconds/60)+" 分"+(s.budget_seconds%60?" "+s.budget_seconds%60+" 秒":"");
  row($("catalog"),[d.code||"—",active?link(s.title+" ↗",tree+"/benchmarks/"+target):s.title,
    topics[Number(d.code?.slice(1))-1] || s.stage,budget,d.effort||"未记录",active?s.version:"待发布"]);
  if (active) row($("anchors"),[s.title,raw(d.baseline),raw(d.reference),d.fields]);
}
function options(id,values,all) {
  $(id).append(new Option(all,""));
  for(const [value,title] of values) $(id).append(new Option(title,value));
  $(id).onchange=showLog;
}
options("mode",Object.entries(modeText),"全部模式");
options("model",[...new Set(runs.map(r=>r.model).filter(Boolean))].map(m=>[m,pretty(m)]),"全部模型");
options("task",Object.entries(cases).map(([id,c])=>[id,c.title]),"全部任务");
function openLog(m="",id="") {
  $("mode").value=id?"bare":"";
  $("model").value=m;
  $("task").value=id;
  showLog();
  $("drawer").showModal();
  $("drawer").scrollTop=0;
}
function showLog() {
  const m=$("model").value, id=$("task").value, mode=$("mode").value;
  const rows=runs.filter(r=>(!m||r.model===m)&&(!id||r.case===id)&&(!mode||r.mode===mode));
  const d=cases[id]?.display;
  $("dtitle").textContent=(m?pretty(m)+" · ":"")+(id?cases[id].title:"全部记录");
  $("context").textContent=rows.length+" 条记录"+(d?"　"+d.fields+"　"+(d.baseline==null?"":"基线 "+raw(d.baseline)+"　")+"参考 "+raw(d.reference):"");
  $("records").replaceChildren();
  for(const r of rows) {
    const a=el("article");
    const title=el("div",null,"recordTitle");
    title.append(el("strong",fmt(r.score_100)),el("b",r.full_credit?"满分":statusText[r.status]),
      el("span",r.ranked?"榜内 · 第 "+r.attempt+" 次":"仅展示 · 未纳入榜单"));
    a.append(title,el("p",[pretty(r.model||"本地"),cases[r.case].title,r.agent,r.effort,modeText[r.mode],r.protocol,"版本 "+r.case_version].filter(Boolean).join(" · ")),
      el("div","原始值　"+raw(r.score)+"　　用时 "+(r.elapsed_seconds?.toFixed(1)??"—")+" / "+(r.budget_seconds??"—")+" 秒"));
    if(r.reason) a.append(el("p",r.reason));
    if (r.reference_gap!=null) a.append(el("p","相对参考多出的代价　"+r.reference_gap));
    const det=el("details");
    det.append(el("summary","查看工况、工具调用和完整记录"),el("pre",JSON.stringify(r,null,2)));
    a.append(det);
    $("records").append(a);
  }
  if(!rows.length) $("records").append(el("p","此筛选条件下没有记录。"));
}
$("close").onclick=()=>$("drawer").close();
$("log").onclick=()=>openLog();
render();
