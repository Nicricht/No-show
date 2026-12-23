import {formatCL,parseCL,formatDatesInText} from "/web/fechas.mjs";
import {calcularIndicadores,estimarIngresoBruto,motivos} from "/panel/indicadores.mjs";
const $ = id => document.getElementById(id);
const labels = {agendada:"Agendada",confirmada:"Confirmada",llego:"Llegó",atendida:"Atendida",cancelada:"Cancelada",no_asistio:"No asistió",disponible:"Disponible",en_oferta:"En oferta",reservado:"Reservado",agotado:"Sin elegibles",vencido:"Vencido",acepta:"Aceptó",rechaza:"Rechazó",no_contesta:"No contesta"};
let config, currentView="agenda", selectedEvent=null, metrics=null, busy=false;
const number = new Intl.NumberFormat("es-CL");
const money = new Intl.NumberFormat("es-CL",{style:"currency",currency:"CLP"});
const pct = new Intl.NumberFormat("es-CL",{style:"percent",maximumFractionDigits:1});
function el(tag,text,cls){
  const node=document.createElement(tag);
  if(text!==undefined && text!==null) node.textContent=String(text);
  if(cls) node.className=cls;
  return node;
}
function button(text,handler,cls=""){
  const b=el("button",text,cls);
  b.addEventListener("click",()=>run(handler));
  return b;
}
function labelState(state){ return labels[state] ?? state; }
function pill(state){
  return el("span",labelState(state),"pill "+(["atendida","reservado","acepta"].includes(state)?"good":["no_asistio","cancelada","rechaza","vencido"].includes(state)?"bad":""));
}
function msg(message,error=false){
  $("notice").textContent=message;
  $("notice").className=message?"notice"+(error?" error":""):"";
}
async function run(fn){
  if(busy)return;
  busy=true;
  try { await fn(); }
  catch(error){msg(error.message||"Error de comunicación",true);}
  finally {busy=false;}
}
async function api(path,body){
  const response=await fetch(path,body===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
  if(!response.ok){
    let d;try{d=await response.json();}catch{d={};}
    throw new Error(typeof d.detail==="string"?d.detail:"No se pudo completar la solicitud ("+response.status+").");
  }
  return response.json();
}
function options(select,values,blank){
  const previous=select.value;
  select.replaceChildren();
  if(blank)select.append(new Option(blank,""));
  for(const [value,text] of values)select.append(new Option(text,value));
  if([...select.options].some(o=>o.value===previous))select.value=previous;
}
function actor(){return $("operador").value;}
function centerQuery(extra={}){
  return new URLSearchParams({...( $("centro").value?{centro:$("centro").value}:{}),...extra}).toString();
}
function setClock(value){
  config.reloj=value;
  $("reloj").value=formatCL(value);
  $("clock").textContent="Hora activa: "+formatCL(value);
}
async function init(){
  config=await api("/api/config");
  $("new-demo").hidden=!config.demo_aislada;
  options($("operador"),Object.entries(config.operadores));
  options($("centro"),config.centros.map(c=>[c.id,c.nombre]),"Todos los centros");
  options($("profesional"),config.profesionales.map(p=>[p,p]),"Todos");
  options($("box"),config.boxes.map(b=>[b,b]),"Todos");
  setClock(config.reloj);
  $("dia").value=formatCL(config.reloj.slice(0,10));
  if(!config.importado)msg("No hay datos importados. Carga el ZIP oficial con el comando indicado en el README.",true);
  await refresh();
}
async function show(name){
  currentView=name;
  document.querySelectorAll(".view").forEach(v=>v.hidden=v.id!==name);
  document.querySelectorAll("nav button").forEach(b=>b.classList.toggle("selected",b.dataset.view===name));
  await refresh();
}
async function refresh(){
  if(currentView==="agenda")await loadAgenda();
  if(currentView==="cupos")await loadCupos();
  if(currentView==="gestion")await loadMetrics();
  if(currentView==="recordatorios")await loadReminders();
}
async function loadAgenda(){
  const filters={dia:parseCL($("dia").value)};
  if($("profesional").value)filters.profesional=$("profesional").value;
  if($("box").value)filters.box=$("box").value;
  const rows=await api("/api/agenda?"+centerQuery(filters));
  const body=$("agenda-body");body.replaceChildren();
  for(const c of rows){
    const tr=el("tr");
    tr.append(el("td",c.inicio.slice(11,16)+" · "+c.duracion_min+" min"),el("td",c.profesional_id+" · "+c.box),el("td",c.especialidad));
    const patient=el("td",c.paciente_id);
    patient.append(el("div",c.id,"muted"));
    if(c.riesgo){const risk=el("span","Riesgo · "+c.inasistencias_90_dias,"pill risk");risk.title=c.inasistencias_90_dias+" inasistencias en los 90 días anteriores";patient.append(risk);}
    tr.append(patient);
    const state=el("td");state.append(pill(c.estado));tr.append(state);
    const actions=el("td",null,"actions");
    const available=c.transiciones.filter(t=>!["no_asistio","atendida"].includes(t)||config.reloj>=c.inicio);
    if(available.length){
      const select=el("select");
      select.setAttribute("aria-label","Nuevo estado para "+c.id);
      for(const t of available)select.append(new Option(labelState(t),t));
      actions.append(select,button("Registrar",async()=>{
        const result=await api("/api/citas/"+encodeURIComponent(c.id)+"/estado",{estado:select.value,estado_esperado:c.estado,operador:actor()});
        msg(result.cupo_liberado?"Cupo liberado. Selecciona al siguiente paciente.":result.estado==="cancelada"?"Cancelación registrada. Faltan menos de 60 minutos: no se ofrece el cupo.":result.estado==="no_asistio"?"Inasistencia registrada; este estado no libera el cupo.":"Estado actualizado.");
        if(result.cupo_liberado){selectedEvent=result.evento_id;await show("cupos");}else await loadAgenda();
      }));
    }else actions.append(el("span","Sin transición disponible","muted"));
    actions.append(button("Historial",async()=>{
      const events=await api("/api/citas/"+encodeURIComponent(c.id)+"/eventos");
      const existing=tr.nextElementSibling;
      if(existing?.dataset.history===c.id){existing.remove();return;}
      const line=el("tr");line.dataset.history=c.id;
      const cell=el("td");cell.colSpan=6;
      cell.textContent=events.length?events.map(e=>formatCL(e.ocurrido_en)+" · "+labelState(e.estado_anterior)+" → "+labelState(e.estado_nuevo)+" · "+e.operador).join(" | "):"Estado de origen; sin cambios registrados.";
      line.append(cell);tr.after(line);
    },"secondary"));
    tr.append(actions);body.append(tr);
  }
  if(!rows.length){const tr=el("tr");const td=el("td","No hay citas para los filtros seleccionados.","empty");td.colSpan=6;tr.append(td);body.append(tr);}
}
async function loadCupos(){
  const list=await api("/api/cupos?"+centerQuery());
  const target=$("cupo-list");target.replaceChildren();
  for(const c of list){
    const item=el("div",null,"item");
    const info=el("div");info.append(el("strong",c.especialidad),el("p",formatCL(c.inicio)+" · "+c.box+" · "+c.cita_id),pill(c.estado_cupo));
    item.append(info,button("Ver",async()=>{selectedEvent=c.id;await loadDetail();},"secondary"));
    target.append(item);
  }
  if(!list.length)target.append(el("p","Sin liberaciones auditadas. Cancela una cita con al menos 60 minutos de anticipación.","empty"));
  if(selectedEvent!==null && list.some(c=>c.id===selectedEvent))await loadDetail();
  else {selectedEvent=null;$("cupo-detail").replaceChildren(el("p","Selecciona una liberación."));}
}
function offerTable(history){
  if(!history.length)return el("p","Sin ofertas registradas.");
  const wrap=el("div",null,"mini-table"),table=el("table"),head=el("thead"),tr=el("tr");
  for(const title of ["Paciente","Oferta","Secretaria","Respuesta","Registro"])tr.append(el("th",title));
  head.append(tr);table.append(head);
  const body=el("tbody");
  for(const o of history){
    const row=el("tr");row.append(el("td",o.paciente_id),el("td",formatCL(o.ofrecida_en)),el("td",o.ofrecida_por),el("td",o.respuesta?labelState(o.respuesta):"Pendiente"),el("td",o.respondida_en?formatCL(o.respondida_en)+" · "+o.registrada_por:"—"));body.append(row);
  }
  table.append(body);wrap.append(table);return wrap;
}
async function loadDetail(){
  const c=await api("/api/cupos/"+selectedEvent);
  const target=$("cupo-detail");target.replaceChildren(el("h2",c.especialidad+" · "+formatCL(c.inicio)),pill(c.estado_cupo));
  target.append(el("p","Centro "+c.centro_id+" · "+c.profesional_id+" · "+c.box));
  const pending=c.ofertas.find(o=>o.respuesta===null);
  if(pending){
    target.append(el("h2","Oferta pendiente · "+pending.paciente_id),el("p","Prioridad "+({1:"Alta",2:"Media",3:"Baja"}[pending.prioridad])+" · Ingreso "+formatCL(pending.fecha_ingreso)));
    const buttons=el("div",null,"row-actions");
    for(const [value,text,css] of [["acepta","Acepta",""],["rechaza","Rechaza","danger"],["no_contesta","No contesta","secondary"]]){
      const b=button(text,async()=>{
        const r=await api("/api/ofertas/"+pending.id+"/respuesta",{respuesta:value,operador:actor()});
        msg(r.cita_reemplazo?"Reserva creada: "+r.cita_reemplazo:"Respuesta registrada. Siguiente oferta disponible si corresponde.");
        await loadCupos();
      },css);
      if(value==="acepta" && c.estado_cupo==="vencido")b.disabled=true;
      buttons.append(b);
    }
    target.append(buttons);
  }else if(c.siguiente){
    target.append(el("h2","Siguiente: "+c.siguiente.paciente_id),el("p",formatDatesInText(c.siguiente.motivo)),button("Registrar oferta",async()=>{await api("/api/cupos/"+c.id+"/ofertas",{operador:actor()});msg("Oferta registrada.");await loadCupos();}));
  }else target.append(el("p","No hay otro candidato ofrecible en este momento."));
  if(c.candidatos.length>1){
    const details=el("details"),summary=el("summary","Ver orden de candidatos"),list=el("ol");
    for(const p of c.candidatos)list.append(el("li",p.paciente_id+" · "+p.prioridad_texto+" · "+formatCL(p.fecha_ingreso)));
    details.append(summary,list);target.append(details);
  }
  target.append(el("h2","Historial de ofertas"),offerTable(c.ofertas));
}
function metric(label,value){
  const card=el("div",null,"card");card.append(el("span",label,"muted"),el("strong",value));return card;
}
async function loadMetrics(){
  const q=centerQuery(),data=await api("/api/indicadores?"+q);
  metrics=calcularIndicadores(data.franjas);
  const m=metrics,k=$("kpis");
  k.replaceChildren(metric("Cupos liberados",m.liberadas),metric("Reasignados alguna vez",m.reasignadas),metric("Atendidos recuperados",m.recuperadas),metric("Tiempo recuperado",Math.floor(m.minutosRecuperados/60)+" h "+m.minutosRecuperados%60+" min"),metric("Tasa sobre finalizadas",m.tasaRecuperacion===null?"No aplica":pct.format(m.tasaRecuperacion)));
  const segments=[["Atendidos",m.recuperadas,"recovered"],["Pendientes",m.pendientes,"pending"],["Perdidos",m.perdidas,"lost"]];
  const bar=el("div",null,"outcome-bar");bar.setAttribute("aria-hidden","true");
  for(const [label,count,cls] of segments){if(count){const segment=el("span",null,cls);segment.style.flexGrow=String(count);bar.append(segment);}}
  const legend=el("div",null,"outcome-legend");for(const [label,count,cls] of segments){const item=el("span",null,"legend-item");item.append(el("i",null,cls),el("span",label+": "+number.format(count)));legend.append(item);}
  $("result-chart").replaceChildren(bar,legend);
  $("outcomes").replaceChildren(el("p","Perdidos: "+m.perdidas+" · Pendientes: "+m.pendientes+" · Ofertas: "+data.ofertas),el("p","Eventos de liberación: "+data.eventos_liberacion),el("p","Cancelaciones de origen sin hora: "+data.cancelaciones_sin_hora+" · Tardías: "+data.cancelaciones_tardias+" · Inasistencias: "+data.inasistencias));
  $("losses").replaceChildren(...Object.entries(m.motivos).map(([code,n])=>el("li",motivos[code]+": "+n)));
  if(!$("losses").children.length)$("losses").append(el("li","Sin pérdidas finalizadas."));
  updateEstimate();
  const releases=await api("/api/cupos?"+q),audit=$("audit");audit.replaceChildren();
  for(const c of releases){
    const d=await api("/api/cupos/"+c.id);const wrap=el("details");wrap.append(el("summary",c.especialidad+" · "+formatCL(c.inicio)+" · "+d.ofertas.length+" ofertas"),offerTable(d.ofertas));audit.append(wrap);
  }
  if(!audit.children.length)audit.append(el("p","Sin historial registrado."));
}
function updateEstimate(){
  if(!metrics)return;
  const price=$("precio");
  try{
    if(price.validity.badInput || (price.value&&!/^\d+$/.test(price.value)))throw Error("Ingrese pesos enteros no negativos.");
    const result=estimarIngresoBruto(metrics.recuperadas,price.value===""?null:Number(price.value));
    $("ingreso").textContent=result===null?"Sin estimación":money.format(result);
  }catch(e){$("ingreso").textContent=e.message;}
}
async function loadReminders(){
  const rows=await api("/api/recordatorios?"+centerQuery());
  const target=$("reminders");target.replaceChildren();
  for(const c of rows){const item=el("div",null,"item"),info=el("div");
    info.append(el("strong",c.paciente_id+" · "+c.especialidad),el("p",formatCL(c.inicio)+" · "+c.centro_id+" · "+c.inasistencias_90_dias+" inasistencias en 90 días"));
    item.append(info,c.riesgo?el("span","Riesgo prioritario","pill risk"):el("span","Recordatorio habitual","pill"));target.append(item);}
  if(!rows.length)target.append(el("p","No hay citas futuras activas."));
}
document.querySelectorAll("nav button").forEach(b=>b.addEventListener("click",()=>run(()=>show(b.dataset.view))));
for(const id of ["dia","centro","profesional","box"])$(id).addEventListener("change",()=>run(refresh));
for(const id of ["refresh","refresh-cupos","refresh-metrics","refresh-reminders"])$(id).addEventListener("click",()=>run(refresh));
$("avance").addEventListener("click",()=>run(async()=>{
  const value=parseCL($("reloj").value,true);
  const r=await api("/api/reloj",{valor:value});
  setClock(r.reloj);msg("Reloj actualizado.");await refresh();
}));
$("new-demo").addEventListener("click",()=>run(async()=>{
  await api("/api/demo/nueva",{});
  selectedEvent=null;metrics=null;$("precio").value="";
  for (const id of ["centro","profesional","box"]) $(id).value="";
  currentView="agenda";
  document.querySelectorAll(".view").forEach(v=>v.hidden=v.id!=="agenda");
  document.querySelectorAll("nav button").forEach(b=>b.classList.toggle("selected",b.dataset.view==="agenda"));
  await init();msg("Nueva demostración lista. Los registros anteriores no se borraron.");
}));
$("precio").addEventListener("input",updateEstimate);
run(init);
