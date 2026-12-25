/* NOOR_CITY_VEHICLE_DEMO - uses existing server readings, never invents brightness. */
(() => {
  'use strict';
  const dashboard = document.querySelector('.dashboard');
  if (!dashboard) return;
  const section = document.createElement('section');
  section.id = 'vehicleDemo'; section.className = 'panel'; section.dir = 'rtl';
  section.innerHTML = `
  <style>
    #vehicleDemo{padding:20px;margin:15px 0;color:#eaf6ff;scroll-margin-top:110px}
    #vehicleDemo .vd-head{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:14px}
    #vehicleDemo h3{margin:0;color:#ffd078;font-size:21px} #vehicleDemo p{margin:6px 0;color:#a9c5d5;font-size:13px}
    #vehicleDemo button,#vehicleDemo select{font:inherit;padding:10px 14px;border:1px solid #486475;border-radius:10px;background:#173343;color:#eaf6ff;cursor:pointer}
    #vehicleDemo button.vd-start{background:#f6c66c;color:#142332;border-color:#f6c66c;font-weight:700} #vehicleDemo button:disabled{opacity:.45;cursor:not-allowed}
    #vehicleDemo .vd-actions{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
    #vehicleDemo .vd-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:9px;margin:12px 0}
    #vehicleDemo .vd-metric{padding:12px;background:#102a3a;border:1px solid #29495b;border-radius:11px;min-width:0}
    #vehicleDemo .vd-metric span{display:block;color:#a9c5d5;font-size:12px} #vehicleDemo .vd-metric strong{display:block;font-size:23px;color:#ffd078;margin-top:4px;overflow-wrap:anywhere}
    #vehicleDemo svg{display:block;width:100%;height:auto;border:1px solid #3a5665;border-radius:13px;background:#091724}
    #vehicleDemo .vd-progress{height:6px;border-radius:9px;background:#314957;overflow:hidden;margin-top:12px} #vehicleDemo .vd-progress i{display:block;height:100%;background:#efbd67;width:0;transition:width .3s}
    #vehicleDemo .vd-steps{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px} #vehicleDemo .vd-steps span{flex:1;min-width:125px;border:1px solid #385365;border-radius:9px;padding:9px;color:#acc7d5;font-size:13px} #vehicleDemo .vd-steps .verified{border-color:#35cfa0;color:#35cfa0} #vehicleDemo .vd-steps .current{background:#433725;border-color:#efbd67;color:#ffd078}
    #vehicleDemo .vd-note{color:#a9c5d5;font-size:12px;line-height:1.8;margin-top:8px} #vdStatus{min-height:24px;color:#ffd078;font-size:14px}
    @media(max-width:650px){#vehicleDemo .vd-grid{grid-template-columns:repeat(2,minmax(0,1fr))}#vehicleDemo{padding:12px}}
  </style>
  <div class="vd-head"><div><h3>محاكاة حية لمرور المركبات والإنارة الذكية</h3><p>اختبار متصل بالخادم — السيارة والحساس والسطوع عبر MQTT وSQLite</p></div>
  <div class="vd-actions"><label for="vdZone">الفرع</label><select id="vdZone"></select><button id="vdAuto" type="button">تفعيل التحكم التلقائي</button><button id="vdStart" class="vd-start" type="button">بدء مرور سيارة</button></div></div>
  <svg viewBox="0 0 1000 300" role="img" aria-label="محاكاة شارع وسيارة وأعمدة إنارة مرتبطة بحالة الفرع">
    <defs><linearGradient id="vdSky" x2="0" y2="1"><stop stop-color="#091522"/><stop offset="1" stop-color="#1b394c"/></linearGradient><radialGradient id="vdGlow"><stop stop-color="#ffdf8b" stop-opacity=".9"/><stop offset="1" stop-color="#ffcb63" stop-opacity="0"/></radialGradient></defs>
    <rect width="1000" height="300" fill="url(#vdSky)"/><circle cx="920" cy="45" r="22" fill="#e8e2c4"/><circle cx="930" cy="38" r="21" fill="#0e1e2c"/>
    ${Array.from({length:12},(_,i)=>`<rect x="${i*87}" y="${93+(i%4)*13}" width="71" height="${77-(i%4)*13}" rx="3" fill="#223e50"/>${[0,1,2].map(j=>`<rect x="${i*87+13+j*17}" y="${105+(i%4)*13}" width="7" height="11" fill="#b79b62" opacity=".65"/>`).join('')}`).join('')}
    <rect y="170" width="1000" height="20" fill="#58717e"/><rect y="190" width="1000" height="110" fill="#303e4a"/><path d="M0 249H1000" stroke="#e7e1c7" stroke-width="3" stroke-dasharray="35 26"/>
    <rect x="270" y="190" width="460" height="110" fill="#21bd93" opacity=".07"/><path d="M270 190V295M730 190V295" stroke="#49d3b3" stroke-width="2" stroke-dasharray="7 6"/><text x="500" y="181" fill="#75e8ce" font-size="15" text-anchor="middle">نطاق حساس الحركة الافتراضي</text>
    ${[155,390,625,860].map(x=>`<g><path d="M${x} 191V54Q${x} 41 ${x+16} 41H${x+43}" stroke="#92a8b6" stroke-width="5" fill="none"/><path class="vd-beam" d="M${x+23} 48L${x-68} 204H${x+145}L${x+49} 48Z" fill="#ffcf70" opacity="0"/><ellipse class="vd-glow" cx="${x+37}" cy="203" rx="106" ry="24" fill="url(#vdGlow)" opacity="0"/><rect class="vd-bulb" x="${x+20}" y="39" width="34" height="10" rx="4" fill="#778e9c"/></g>`).join('')}
    <g id="vdCar" visibility="hidden" transform="translate(-150 233)"><ellipse cx="58" cy="43" rx="62" ry="7" fill="#101923" opacity=".65"/><path d="M0 14L12 5L31 -12H75L95 4L112 11V35H0Z" fill="#3b9ce8" stroke="#85caff" stroke-width="1.5"/><path d="M24 5L35 -8H70L83 5Z" fill="#b9e0f4"/><path d="M53 -8V5" stroke="#2c627d" stroke-width="2"/><rect x="103" y="14" width="8" height="7" rx="2" fill="#fff2b0"/><rect x="2" y="16" width="5" height="7" fill="#ff777e"/><circle cx="22" cy="35" r="11" fill="#101923" stroke="#a5b4bf" stroke-width="2"/><circle cx="87" cy="35" r="11" fill="#101923" stroke="#a5b4bf" stroke-width="2"/></g>
  </svg>
  <div class="vd-grid"><div class="vd-metric"><span>السطوع الفعلي من قاعدة البيانات</span><strong id="vdBrightness">—</strong></div><div class="vd-metric"><span>حساس الحركة الفعلي</span><strong id="vdMotion">—</strong></div><div class="vd-metric"><span>الإضاءة المحيطة</span><strong id="vdLux">—</strong></div><div class="vd-metric"><span>السطوع المتوقع حسب القواعد</span><strong id="vdExpected">—</strong></div></div>
  <div id="vdStatus" role="status" aria-live="polite">جارٍ الاتصال بالخادم…</div><div class="vd-progress"><i id="vdProgress"></i></div>
  <div class="vd-steps"><span id="vd-approach">1. قبل المرور · 40%</span><span id="vd-passing">2. داخل نطاق الحساس · 90%</span><span id="vd-departed">3. بعد المرور · 40%</span></div>
  <div class="vd-note">تجربة ليلية مضبوطة عند 15 Lux لمدة 28 ثانية. السيارة تمثل إشارة الحركة المجدولة من الخادم؛ سطوع الأعمدة مأخوذ من بيانات المصباح الفعلية لا من الرسم. الأعمدة المعروضة تمثل الفرع نفسه، وليست أجهزة مستقلة. بعد الاختبار تستأنف الحساسات المحاكاة الاعتيادية تلقائيًا.</div>`;
  dashboard.after(section);
  const jump=document.createElement('button');jump.type='button';jump.className='btn btn-sm';jump.textContent='محاكاة مرور سيارة';jump.style.cssText='display:block;margin:10px auto;color:#ffd078';jump.onclick=()=>section.scrollIntoView({behavior:'smooth',block:'start'});
  section.before(jump);
  const el=id=>document.getElementById(id), zone=el('vdZone');
  const areas=['البلدية','المستشفى','التعليم','الشرطة','النقل','المرافق','الحدائق','الطوارئ'];
  zone.replaceChildren();
  areas.forEach((name,i)=>{
    const o=document.createElement('option');
    o.value=String(i+1);
    o.textContent='فرع '+name;
    zone.append(o);
  });
  zone.value='5';
  let data=null, fetchedAt=0, requestBusy=false, polling=false, generation=0, run=null, verified=new Set();
  const status=t=>el('vdStatus').textContent=t;
  async function api(path, options){const r=await fetch(path,{cache:'no-store',...options});const j=await r.json();if(!r.ok)throw Error(typeof j.detail==='string'?j.detail:'HTTP '+r.status);return j;}
  function paint(d){
    if(run!==d.run_started_at){run=d.run_started_at;verified.clear();}
    data=d;fetchedAt=performance.now();
    if(d.matched)verified.add(d.phase);
    const b=d.lamp.brightness, s=d.sensor;
    el('vdBrightness').textContent=b+'%';el('vdMotion').textContent=s?(s.motion_detected?'توجد حركة':'لا توجد حركة'):'—';el('vdLux').textContent=s?s.ambient_lux+' lx':'—';el('vdExpected').textContent=d.expected_brightness===null?'—':d.expected_brightness+'%';
    section.querySelectorAll('.vd-beam').forEach(n=>n.setAttribute('opacity',String(b/100*.45)));
    section.querySelectorAll('.vd-glow').forEach(n=>n.setAttribute('opacity',String(b/100*.8)));
    section.querySelectorAll('.vd-bulb').forEach(n=>n.setAttribute('fill',b>0?'#ffda78':'#778e9c'));
    for(const p of ['approach','passing','departed']){const n=el('vd-'+p);n.classList.toggle('current',d.active&&d.phase===p);n.classList.toggle('verified',verified.has(p));}
    zone.disabled=d.active||requestBusy;el('vdAuto').disabled=d.active||requestBusy||d.lamp.mode==='auto';el('vdStart').disabled=d.active||requestBusy||d.lamp.mode!=='auto';
    if(d.active){const names={approach:'قبل وصول السيارة',passing:'السيارة داخل نطاق الحساس',departed:'السيارة غادرت نطاق الحساس'};status(names[d.phase]+' — '+(d.matched?'تم التحقق من الحساس والسطوع في الخادم ✓':'بانتظار وصول القراءة وتطبيق أمر السطوع…'));}
    else if(d.phase==='finished'){status(verified.size===3?'اكتمل الاختبار وتم التحقق من المراحل الثلاث ✓ — عادت المحاكاة الاعتيادية.':'انتهى الاختبار؛ المراحل المتحقق منها أثناء المشاهدة: '+verified.size+'/3. عادت المحاكاة الاعتيادية.');}
    else status(d.lamp.mode==='auto'?'جاهز: اضغط بدء مرور سيارة.':'فعّل التحكم التلقائي أولًا.');
  }
  async function poll(){if(polling||requestBusy)return;polling=true;const g=generation;try{const d=await api('/api/vehicle-demo/'+zone.value);if(g===generation&&!requestBusy)paint(d);}catch(e){if(g===generation&&!requestBusy){data=null;status('تعذر الاتصال بخدمة المحاكاة: '+e.message);el('vdBrightness').textContent='—';el('vdMotion').textContent='—';el('vdLux').textContent='—';el('vdExpected').textContent='—';section.querySelectorAll('.vd-beam,.vd-glow').forEach(n=>n.setAttribute('opacity','0'));el('vdStart').disabled=true;el('vdAuto').disabled=true;zone.disabled=false;}}finally{polling=false;}}
  async function action(start){if(requestBusy)return;requestBusy=true;generation++;zone.disabled=true;el('vdStart').disabled=true;el('vdAuto').disabled=true;try{const id=zone.value;if(start){const d=await api('/api/vehicle-demo/'+id+'/start',{method:'POST'});paint(d);}else{await api('/api/lamps/'+id+'/mode',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({mode:'auto'})});} }catch(e){status('لم ينفذ الطلب: '+e.message);}finally{requestBusy=false;zone.disabled=false;await poll();}}
  zone.addEventListener('change',()=>{generation++;data=null;run=null;verified.clear();poll();});el('vdAuto').onclick=()=>action(false);el('vdStart').onclick=()=>action(true);
  el('vdStart').disabled=true;el('vdAuto').disabled=true;
  function frame(){const car=el('vdCar');if(data&&data.active&&performance.now()-fetchedAt<3500){const t=Math.min(data.duration,data.elapsed+(performance.now()-fetchedAt)/1000);let x=t<6?-125+(270+125-56)*t/6:t<18?214+(460)*(t-6)/12:674+(340)*(t-18)/10;car.setAttribute('visibility','visible');car.setAttribute('transform',`translate(${x} 233)`);el('vdProgress').style.width=(t/data.duration*100)+'%';}else{car.setAttribute('visibility','hidden');el('vdProgress').style.width=data&&data.phase==='finished'?'100%':'0%';}requestAnimationFrame(frame);}
  poll();setInterval(poll,1000);requestAnimationFrame(frame);
})();
