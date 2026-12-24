"use strict";
const $=id=>document.getElementById(id);
let key=sessionStorage.getItem("liencode_auth")||"", selected="", project=null, config={}, busy=false, epoch=0;
const statuses={ready:"Sẵn sàng",queued:"Chờ xử lý",running:"Đang lập trình",paused:"Tạm dừng",retry:"Chờ API",error:"Cần kiểm tra",done:"AI báo xong",limit:"Hết lượt",publishing:"Đang đồng bộ"};
function notice(text,error=false){$("notice").textContent=text;$("notice").classList.toggle("error",error);}
function show(id,on){$(id).classList.toggle("hidden",!on);}
async function api(path,data){
 const resp=await fetch("/api"+path,{method:data===undefined?"GET":"POST",headers:{"Authorization":"Bearer "+key,"Content-Type":"application/json"},body:data===undefined?undefined:JSON.stringify(data)});
 const result=await resp.json();if(!resp.ok)throw Error(result.error||"Lỗi kết nối");return result;
}
async function connect(){
 config=await api("/config");sessionStorage.setItem("liencode_auth",key);
 roster();
 $("repo").disabled=!!config.demo;
 $("demoNote").classList.toggle("hidden",!config.demo);
 $("apiStatus").textContent=config.ai?config.model:"Chưa cấu hình AI";
 $("apiDot").classList.toggle("ok",config.ai);$("ghStatus").textContent=config.github?"GitHub: có khóa":"GitHub: chưa cấu hình";
 show("login",false);show("workspace",true);show("logout",true);await refresh();
}
$("loginForm").addEventListener("submit",async e=>{e.preventDefault();key=$("password").value;try{await connect();$("password").value="";notice("");}catch(e){notice(e.message,true);}});
$("logout").onclick=()=>{epoch++;key="";sessionStorage.removeItem("liencode_auth");selected="";project=null;show("login",true);show("workspace",false);show("logout",false);notice("");};
$("newBtn").onclick=()=>show("create",true);$("cancel").onclick=()=>show("create",false);
$("createForm").addEventListener("submit",async e=>{e.preventDefault();if(busy)return;busy=true;notice("Đang tạo dự án…");try{
 const p=await api("/projects",{team:$("mode").value==="team",name:$("name").value,goal:$("goal").value,repo:$("repo").value,limit:Number($("limit").value)});
 selected=p.id;epoch++;e.target.reset();modeHint();show("create",false);notice("Đã tạo dự án.");
 }catch(e){notice(e.message,true);}finally{busy=false;await refresh();}});
let refreshing=false;
async function refresh(){
 if(!key||busy||refreshing)return;refreshing=true;const turn=epoch;
 try{
 const list=await api("/projects");if(turn!==epoch)return;
 if(!selected&&list.length)selected=list[0].id;
 const container=$("projects");container.replaceChildren();
 if(!list.length){const p=document.createElement("p");p.textContent="Chưa có dự án. Tạo một dự án để bắt đầu.";container.append(p);}
 for(const item of list){const b=document.createElement("button");b.className="project"+(item.id===selected?" active":"");const name=document.createElement("span");name.textContent=item.name;const state=document.createElement("span");state.className="pill";state.textContent=statuses[item.status]||item.status;b.append(name,state);b.onclick=()=>{selected=item.id;epoch++;project=null;refresh();};container.append(b);}
 show("detail",!!selected);
 if(selected){const p=await api("/projects/"+selected);if(turn===epoch&&p.id===selected){project=p;render(p);}}
 }catch(e){notice(e.message,true);}finally{refreshing=false;}
}
function render(p){
 renderTeam(p);
 $("projectTitle").textContent=p.name;$("projectGoal").textContent=p.goal;$("status").textContent=statuses[p.status]||p.status;
 $("stepCount").textContent=p.steps+" / "+p.limit;$("fileCount").textContent=Object.keys(p.files).length;$("tokenCount").textContent=p.tokens.toLocaleString("vi-VN");
 $("progress").style.width=Math.min(100,100*p.steps/p.limit)+"%";
 $("summary").textContent=p.summary||"Chưa chạy AI.";$("next").textContent=p.next||"Chưa có.";
 $("retryText").textContent=p.retry_at>Date.now()/1000?"Có thể thử lại sau "+new Date(p.retry_at*1000).toLocaleString("vi-VN"):"";
 const active=["queued","running","retry","publishing"].includes(p.status)||p.inflight;
 $("start").disabled=!!(p.team&&(p.team.demo!==config.demo||(!config.demo&&!Object.values(config.team.providers).every(Boolean))))||active||p.status==="done"||p.steps>=p.limit||!config.ai||p.retry_at>Date.now()/1000;
 $("pause").disabled=!["queued","running","retry"].includes(p.status);
 $("extend").disabled=active||!["limit","paused","error","ready"].includes(p.status)||p.limit>=100;
 $("publish").disabled=active||!p.repo||!p.changes.length||!config.github;
 $("repoInfo").textContent=p.repo?p.repo+" · "+p.base_branch+" · "+p.changes.length+" tệp thay đổi":"Chưa liên kết kho. Tạo dự án với owner/repo để nhập mã GitHub.";
 $("blocked").textContent=p.blocked.length+" tệp GitHub bị bỏ qua (giới hạn, nhị phân hoặc tệp nhạy cảm).";
 const old=$("files").value;const names=Object.keys(p.files).sort();if(JSON.stringify([...$("files").options].map(o=>o.value))!==JSON.stringify(names)){ $("files").replaceChildren();for(const path of names){const opt=document.createElement("option");opt.value=path;opt.textContent=path;$("files").append(opt);}if(names.includes(old))$("files").value=old;}
 renderFile();
 $("logs").replaceChildren();for(const item of [...p.logs].reverse()){const div=document.createElement("div");div.className="log";const time=document.createElement("span");time.textContent=new Date(item.at*1000).toLocaleString("vi-VN");div.append(time,document.createTextNode(item.text));$("logs").append(div);}
 $("published").replaceChildren();for(const item of p.published){const a=document.createElement("a");a.href=item.url;a.textContent=item.branch;a.target="_blank";a.rel="noopener noreferrer";$("published").append(a);}
}
function renderFile(){const contents=project?.files[$("files").value]??"Chưa có mã nguồn";if($("code").textContent!==contents)$("code").textContent=contents;}
$("files").onchange=renderFile;
async function action(name){if(!selected||busy||project?.id!==selected)return;
 if(name==="start"&&project.team&&!config.demo&&!confirm("Cho phép gửi yêu cầu, mã nguồn và báo cáo đến OpenAI và các nhà cung cấp được phân công (Claude, DeepSeek, Qwen)? API có thể tính phí."))return;
 busy=true;notice("Đang xử lý…");try{project=await api("/projects/"+selected+"/"+name,{});render(project);notice(name==="publish"?"Đã đăng nhánh GitHub.":"Đã lưu trạng thái.");}catch(e){notice(e.message,true);}finally{busy=false;await refresh();}}
for(const name of ["start","pause","extend"])$(name).onclick=()=>action(name);
$("publish").onclick=()=>{if(confirm("Đăng toàn bộ tệp đã thay đổi lên NHÁNH MỚI của kho "+project.repo+"? Hãy rà soát mã trước khi đăng."))action("publish");};
$("export").onclick=()=>{if(!project)return;const text=JSON.stringify(project,null,2);if(window.LienCodeNative){window.LienCodeNative.saveCheckpoint(text);return;}const url=URL.createObjectURL(new Blob([text],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="liencode-checkpoint.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
if(key)connect().catch(e=>{key="";sessionStorage.removeItem("liencode_auth");notice(e.message,true);});
setInterval(refresh,2500);

function row(parent,title,detail){
 const box=document.createElement('div');box.className='log';
 const head=document.createElement('b');head.textContent=title;
 const body=document.createElement('p');body.textContent=detail;box.append(head,body);$(parent).append(box);
}
function modeHint(){
 $('sharing').textContent=config.demo?'Mô phỏng nhóm cần 14 lượt. Chế độ đơn cần 2 lượt.':'Mỗi lượt thành công là một lần phân công, thực hiện hoặc duyệt. Mã và yêu cầu có thể được gửi đến bốn nhà cung cấp. API có thể tính phí.';
}
$('mode').onchange=()=>{$('limit').value=$('mode').value==='team'?14:6;modeHint();};
function roster(){
 const {providers,roles}=config.team;
 const state=n=>config.demo?'Mô phỏng':providers[n]?'Đã nhập cấu hình':'Thiếu cấu hình';
 $('leader').textContent='OpenAI · Trưởng nhóm · '+state('OpenAI');
 $('roster').replaceChildren();
 for(const n of ['DeepSeek','Claude','Qwen'])row('roster',n+' · '+state(n),Object.values(roles).filter(r=>r[0]===n).map(r=>r[1]).join(' • '));
 $('teamHint').textContent='Trưởng nhóm chọn chuyên gia theo yêu cầu. Từng người nhận bản mã đã lưu gần nhất.';
 modeHint();
}
function renderTeam(p){
 const t=p.team;show('teamPanel',!!t);if(!t)return;
 $('teamTitle').textContent=t.demo?'MÔ PHỎNG · NHÓM 13':'NHÓM 13 · API';
 const first=t.queue[0];
 $('assignment').textContent=first?config.team.roles[first.role].join(' · '):'OpenAI · '+({plan:'Phân công',review:'Duyệt kết quả',done:'Đã duyệt'})[t.phase];
 $('taskText').textContent=t.demo!==config.demo?'Máy chủ đã đổi chế độ. Tạo dự án mới.':first?.task||p.next||'Chờ bắt đầu';
 $('pending').replaceChildren();$('reports').replaceChildren();
 if(t.queue.length>1)row('pending','Tiếp theo ('+(t.queue.length-1)+')',t.queue.slice(1).map(x=>config.team.roles[x.role][1]).join(' → '));
 $('historyTitle').textContent='Báo cáo bàn giao ('+t.history.length+')';
 for(const item of [...t.history].reverse())row('reports',item.provider+' · '+item.label+' · '+item.tokens+' token',item.summary);
}
