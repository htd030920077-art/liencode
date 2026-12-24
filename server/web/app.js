"use strict";
const $=id=>document.getElementById(id);
let key=sessionStorage.getItem("liencode_auth")||"", selected="", project=null, config={}, busy=false, epoch=0;
const statuses={ready:"Sẵn sàng",queued:"Chờ xử lý",running:"Đang lập trình",paused:"Tạm dừng",retry:"Chờ API",error:"Cần kiểm tra",done:"Đã rà soát",limit:"Hết lượt",publishing:"Đang đồng bộ"};
function notice(text,error=false){$("notice").textContent=text;$("notice").classList.toggle("error",error);}
function show(id,on){$(id).classList.toggle("hidden",!on);}
async function api(path,data){
 const resp=await fetch("/api"+path,{method:data===undefined?"GET":"POST",headers:{"Authorization":"Bearer "+key,"Content-Type":"application/json"},body:data===undefined?undefined:JSON.stringify(data)});
 const result=await resp.json();if(!resp.ok)throw Error(result.error||"Lỗi kết nối");return result;
}
async function connect(){
 config=await api("/config");sessionStorage.setItem("liencode_auth",key);
 roster();renderProviders();initAssignments();modeHint();
 $("apiStatus").textContent=config.ai?config.model:"Chưa cấu hình AI";
 $("apiDot").classList.toggle("ok",config.ai);$("ghStatus").textContent=config.github?"GitHub: có khóa":"GitHub: chưa cấu hình";
 show("login",false);show("workspace",true);show("logout",true);await refresh();
}
$("loginForm").addEventListener("submit",async e=>{e.preventDefault();key=$("password").value;try{await connect();$("password").value="";notice("");}catch(e){notice(e.message,true);}});
$("logout").onclick=()=>{$("providerForm").reset();show("connections",false);epoch++;key="";sessionStorage.removeItem("liencode_auth");selected="";project=null;show("login",true);show("workspace",false);show("logout",false);notice("");};
$("newBtn").onclick=()=>show("create",true);$("cancel").onclick=()=>show("create",false);
$("createForm").addEventListener("submit",async e=>{e.preventDefault();if(busy)return;busy=true;notice("Đang tạo dự án…");try{
 const p=await api("/projects",{team:$("mode").value==="team",demo:$("runMode").value==="demo",assignments:getAssignments(),provider:$("soloProvider").value,name:$("name").value,goal:$("goal").value,repo:$("repo").value,limit:Number($("limit").value)});
 selected=p.id;epoch++;e.target.reset();initAssignments();modeHint();show("create",false);notice("Đã tạo dự án.");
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
 $("projectTitle").textContent=p.name;$("projectGoal").textContent=p.goal;$("status").textContent=p.status==="done"?(isDemo(p)?"Mô phỏng hoàn tất":p.team?.version===2?(p.team.audit?.verdict==="partial_reviewed"?"Rà soát một phần":"Rà soát tĩnh xong"):"AI báo xong"):(statuses[p.status]||p.status);
 $("stepCount").textContent=p.steps+" / "+p.limit;$("fileCount").textContent=Object.keys(p.files).length;$("tokenCount").textContent=p.tokens.toLocaleString("vi-VN");
 $("progress").style.width=Math.min(100,100*p.steps/p.limit)+"%";
 $("summary").textContent=p.summary||"Chưa chạy AI.";$("next").textContent=p.next||"Chưa có.";
 $("retryText").textContent=!isDemo(p)&&paidBlocked(p)?"Dự án dùng nhà cung cấp trả phí đã bị khóa. Tạo dự án API miễn phí mới.":!isDemo(p)&&missing(p).length?"Thiếu API/model: "+missing(p).join(", "):p.retry_at>Date.now()/1000?"Có thể thử lại sau "+new Date(p.retry_at*1000).toLocaleString("vi-VN"):"";
 const active=["queued","running","retry","publishing"].includes(p.status)||p.inflight;
 $("start").disabled=(!isDemo(p)&&(missing(p).length>0||paidBlocked(p)))||active||p.status==="done"||p.steps>=p.limit||p.retry_at>Date.now()/1000;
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
 if(name==="start"&&!isDemo(project)&&!confirm("Cho phép gửi yêu cầu, mã nguồn và báo cáo tới "+needed(project).join(", ")+"? "+(needed(project).every(isFree)?'Chỉ API miễn phí; nếu dùng Groq, xác nhận tài khoản vẫn ở gói Free. Không tự chuyển trả phí.':'API có thể tính phí.')+" Xác nhận bắt đầu."))return;
 busy=true;notice("Đang xử lý…");try{project=await api("/projects/"+selected+"/"+name,name==="start"&&!isDemo(project)?{authorize_api:true}:{});render(project);notice(name==="publish"?"Đã đăng nhánh GitHub.":"Đã lưu trạng thái.");}catch(e){notice(e.message,true);}finally{busy=false;await refresh();}}
for(const name of ["start","pause","extend"])$(name).onclick=()=>action(name);
$("publish").onclick=()=>{if(confirm("Đăng toàn bộ tệp đã thay đổi lên NHÁNH MỚI của kho "+project.repo+"? Hãy rà soát mã trước khi đăng."))action("publish");};
$("export").onclick=()=>{if(!project)return;const text=JSON.stringify(project,null,2);if(window.LienCodeNative){window.LienCodeNative.saveCheckpoint(text);return;}const url=URL.createObjectURL(new Blob([text],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="liencode-checkpoint.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};

setInterval(refresh,2500);

function row(parent,title,detail){
 const box=document.createElement('div');box.className='log';
 const head=document.createElement('b');head.textContent=title;
 const body=document.createElement('p');body.textContent=detail;box.append(head,body);$(parent).append(box);
}

const legacyProviders=['OpenAI','DeepSeek','Claude','Qwen'];
const providers=['Groq','OpenRouter',...legacyProviders];
const providerLinks={Groq:'https://console.groq.com/keys',OpenAI:'https://platform.openai.com/api-keys',DeepSeek:'https://platform.deepseek.com/api_keys',Claude:'https://console.anthropic.com/settings/keys',Qwen:'https://modelstudio.console.alibabacloud.com/ap-southeast-1/settings/api-key',OpenRouter:'https://openrouter.ai/settings/keys'};
function isDemo(p){return p.demo??p.team?.demo??config.demo;}
function needed(p){return p.team?.version===2?[...new Set(Object.values(p.team.assignments))]:p.team?legacyProviders:[p.provider||'OpenAI'];}
function isFree(n){return (config.team?.free_providers||['Groq','OpenRouter']).includes(n);}
function paidBlocked(p){return !config.team?.paid_allowed&&needed(p).some(n=>!isFree(n));}
function missing(p){return needed(p).filter(n=>!config.connections[n]?.configured);}
function renderProviders(){
 $('connectionSummary').textContent=providers.filter(n=>config.connections[n]?.configured).length+' / '+providers.length+' nhà cung cấp đã nhập cấu hình';
 const n=$('provider').value,c=config.connections[n]||{};
 $('providerState').textContent=c.configured?'Đã lưu cấu hình · chưa kiểm tra hạn mức':'Chưa đủ khóa và model';
 const free=isFree(n),groq=n==='Groq';
 show('groqConfirmation',groq);$('groqFreeConfirmed').checked=false;
 $('providerModel').readOnly=groq;
 show('freePolicy',free||!config.team?.paid_allowed);
 $('freePolicy').textContent=groq?'Qwen 3.8 27B · 100 lượt/ngày, 10 lượt/phút, 8.000 token/phút và 200.000 token/ngày (ước lượng trước, cập nhật theo token thực). Không có model dự phòng trả phí. Chỉ miễn phí khi tài khoản Groq vẫn ở gói Free.':free?'Ưu tiên Qwen. Chỉ ID :free, giá tối đa 0 USD, không tự chuyển sang model trả phí. Tối đa 50 yêu cầu/ngày UTC cho LienCode.':'Khóa vẫn lưu được, nhưng máy chủ đang chặn gọi nhà cung cấp trả phí.';
 $('providerKey').placeholder=c.has_key?'Để trống để giữ khóa hiện có':'Nhập API Key';
 $('providerModel').value=groq?config.team.groq_model:c.model||(free?config.team.free_model:'');
 $('providerLink').href=providerLinks[n];$('removeProvider').disabled=!c.has_key;
}
$('toggleConnections').onclick=()=>{const open=$('connections').classList.contains('hidden');show('connections',open);$('toggleConnections').setAttribute('aria-expanded',String(open));if(open)renderProviders();};
$('provider').onchange=()=>{$('providerKey').value='';renderProviders();};
async function updateProvider(remove){
 if(busy)return;
 if(remove&&!confirm('Gỡ khóa và model đã lưu của '+$('provider').value+'?'))return;
 busy=true;
 try{
   const payload={provider:$('provider').value,remove,model:$('providerModel').value.trim(),free_confirmed:$('groqFreeConfirmed').checked,key:$('providerKey').value.trim()};
   config.connections=await api('/providers',payload);
   for(const n of providers)config.team.providers[n]=config.connections[n].configured;
   $('providerKey').value='';renderProviders();roster();notice(remove?'Đã gỡ kết nối.':'Đã lưu mã hóa. Chưa gọi API.');
 }catch(e){notice(e.message,true);}
 finally{busy=false;await refresh();}
}
$('providerForm').onsubmit=e=>{e.preventDefault();updateProvider(false);};
$('removeProvider').onclick=()=>updateProvider(true);
function initAssignments(){
 const target=$('assignments');target.replaceChildren();
 for(const [position,info] of Object.entries(config.team.positions)){
   const label=document.createElement('label');label.textContent=info[1];
   const choice=document.createElement('select');choice.dataset.position=position;
   for(const p of providers){const o=document.createElement('option');o.value=p;o.textContent=p;choice.append(o);}
   choice.value=$('runMode').value==='live'?config.team.free_defaults[position]:config.team.defaults[position];label.append(choice);target.append(label);
 }
}
function getAssignments(){return Object.fromEntries([...$('assignments').querySelectorAll('select')].map(x=>[x.dataset.position,x.value]));}
$('assignAll').onclick=()=>{const val=$('allProvider').value;if(val)for(const x of $('assignments').querySelectorAll('select'))x.value=val;};
$('restoreAssignments').onclick=()=>{initAssignments();modeHint();};
function modeHint(){
 const demo=$('runMode').value==='demo',group=$('mode').value==='team';
 show('assignPanel',group);$('repo').disabled=demo;
 if(demo)$('repo').value='';
 const onlyFree=!demo&&!config.team?.paid_allowed;
 for(const x of $('assignments').querySelectorAll('select')){
   for(const opt of x.options)opt.disabled=onlyFree&&!isFree(opt.value);
   if(onlyFree&&!isFree(x.value))x.value=config.team.free_provider;
   x.disabled=false;
 }
 for(const opt of $('allProvider').options)opt.disabled=onlyFree&&!!opt.value&&!isFree(opt.value);
 if(onlyFree&&!isFree($('allProvider').value))$('allProvider').value=config.team.free_provider;
 $('allProvider').disabled=false;$('assignAll').disabled=false;
 show('soloProviderPanel',!demo&&!group);
 $('sharing').textContent=demo?(group?'Bài thử đầy đủ cần 21 lượt, không gọi API.':'Bài thử một agent cần 2 lượt.'):onlyFree?'Groq Free (Qwen) mặc định; có thể chọn OpenRouter :free. Hết hạn mức thì chờ, không đổi sang model trả phí. Mã nguồn được gửi tới nhà cung cấp đã chọn.':'Groq Free mặc định; các nhà cung cấp khác có thể tính phí.';

}
$('mode').onchange=()=>{$('limit').value=$('mode').value==='team'?21:6;modeHint();};
$('runMode').onchange=()=>{initAssignments();modeHint();};
function roster(){
 $('leader').textContent='Quản lý → 3 Tổ trưởng → 12 Nhân viên → Tôi';
 $('roster').replaceChildren();
 row('roster','Quản lý','Nhận yêu cầu, điều phối 3 tổ và tổng hợp kết quả.');
 row('roster','Tổ Backend','Dữ liệu, API, logic, tích hợp.');
 row('roster','Tổ Frontend','Kiến trúc, UX, giao diện, di động.');
 row('roster','Tổ Chất lượng','Kiểm thử, rà soát, bảo vệ dữ liệu, tài liệu.');
 row('roster','Tôi · Kiểm duyệt độc lập','Rà từng yêu cầu, ghi lỗi có vị trí, bằng chứng, cách sửa và test hồi quy. Trả lại Quản lý nếu chưa đạt.');
 $('teamHint').textContent='Mọi chức vụ đều có thể chọn nhà cung cấp. Kiểm duyệt tĩnh chưa thay thế chạy thử thực tế.';
}
function renderTeam(p){
 const t=p.team;show('teamPanel',!!t);if(!t)return;
 const v2=t.version===2;
 $('teamTitle').textContent=(t.demo?'MÔ PHỎNG':'API THẬT')+' · NHÓM '+(v2?'17':'13');
 const first=t.queue[0];
 if(v2){
    const pos=t.phase==='work'?first.role:['lead_plan','lead_review'].includes(t.phase)?'lead_'+t.group.group:['audit','done'].includes(t.phase)?'auditor':'manager';
    const stage={plan:'Phân chia',manager_review:'Tổng hợp',lead_plan:'Giao nhiệm vụ',lead_review:'Duyệt tổ',work:'Thực hiện',audit:'Kiểm duyệt độc lập',done:t.audit?.verdict==='partial_reviewed'?'Rà soát một phần':'Rà soát tĩnh xong'};
    $('assignment').textContent=config.team.positions[pos][1]+' · '+t.assignments[pos]+' · '+stage[t.phase];
    $('taskText').textContent=first?.task||t.group?.task||p.next||'Chờ bắt đầu';
 } else {
    $('assignment').textContent=first?config.team.roles[first.role].join(' · '):'OpenAI · '+({plan:'Phân công',review:'Duyệt kết quả',done:'Đã duyệt'})[t.phase];
    $('taskText').textContent=first?.task||p.next||'Chờ bắt đầu';
 }
 $('pending').replaceChildren();$('reports').replaceChildren();
 if(t.queue.length>1)row('pending','Nhân viên chờ ('+(t.queue.length-1)+')',t.queue.slice(1).map(x=>config.team.roles[x.role][1]).join(' → '));
 if(v2&&t.groups.length)row('pending','Tổ chờ',t.groups.map(x=>x.group).join(' → '));
 $('historyTitle').textContent='Báo cáo bàn giao ('+t.history.length+')';
 for(const item of [...t.history].reverse())row('reports',item.provider+' · '+item.label+' · '+item.tokens+' token',item.summary);
 show('auditPanel',Boolean(t.audit));$('audit').replaceChildren();
 if(t.audit){
   const verdicts={needs_fixes:'TRẢ LẠI QUẢN LÝ',in_progress:'Đang rà soát từng phần',partial_reviewed:'Chỉ rà soát một phần',static_reviewed:'Rà soát tĩnh xong'};
   row('audit',verdicts[t.audit.verdict]||'Rà soát',t.demo?'Kết quả mô phỏng.':'Chưa xác nhận chất lượng thực tế; cần chạy kiểm thử.');
   if(t.audit.coverage){const c=t.audit.coverage;row('audit','Phạm vi mã đã đọc',c.reviewed.length+'/'+c.total+' tệp đầy đủ · '+c.remaining.length+' tệp chờ · '+c.partial.length+' tệp chỉ đọc trích đoạn'+(c.partial.length?' ('+c.partial.join(', ')+')':''));}
   const names={pass:'Đạt tĩnh',fail:'Không đạt',untested:'Chưa thử',na:'Không áp dụng'};
   for(const [k,v] of Object.entries(t.audit.checks))row('audit',config.audit_checks[k],names[v]||v);
   for(const f of t.audit.findings)row('audit',f.severity.toUpperCase()+' · '+f.path,f.evidence+' | Sửa: '+f.fix+' | Kiểm thử: '+f.test);
 }
}

if(key)connect().catch(e=>{key="";sessionStorage.removeItem("liencode_auth");notice(e.message,true);});
