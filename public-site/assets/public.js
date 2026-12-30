/* Public version of the office page.
   1. Gives the page a read-only copy of its database, with no way to start runs.
   2. Keeps the office in view and puts the issue, the agents and their setup in tabs beside it. */
(function(){
'use strict';
var PUB=window.NYC_PUBLIC,snap=PUB.snapshot;
/* The next issue ships with the page and takes over at its release time, Monday 9am in New York. */
var live=snap.next&&Date.now()>=Date.parse(snap.next.publishAt)?snap.next:snap.current;
var docs=live.documents;
/* The office script picks its room from the hash and then overwrites it, so hold on to the visitor's. */
var wanted=location.hash.slice(1);
try{history.replaceState(null,'','#nyc');}catch(e){}

window.NYC_CLAUDE={use:function(name){
  if(name!=='db')return Promise.resolve(null);
  return Promise.resolve({doc:function(path){
    var data=docs[path.replace(/^office\//,'')];
    return {
      onSnapshot:function(cb){setTimeout(function(){cb({exists:!!data,data:function(){return data;}});},0);return function(){};},
      set:function(){return Promise.reject(new Error('read-only'));}
    };
  }});
}};

var COLOR={rio:'#e3a008',fern:'#d6458f',basil:'#4f9d4a',juno:'#8a5cd6',vera:'#3a86c8',boss:'#6b7fb0',mochi:'#e0883a'};
var PER_SECTION=5;
var issue=docs.issue||{};
var calm=window.matchMedia('(prefers-reduced-motion: reduce)');

function str(v){return typeof v==='string'?v.trim():'';}
function el(tag,cls,text){var e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e;}
function add(parent){for(var i=1;i<arguments.length;i++)if(arguments[i])parent.appendChild(arguments[i]);return parent;}
function link(url,text){var a=el('a',null,text);a.href=url;a.target='_blank';a.rel='noopener noreferrer';return a;}
function inner(hash,text){var a=el('a',null,text);a.href='#'+hash;return a;}
function tint(e,id){e.style.setProperty('--wc',COLOR[id]||'var(--accent)');return e;}
function fmt(iso,opts){opts.timeZone='UTC';return new Date(iso+'T12:00:00Z').toLocaleDateString('en-US',opts);}
function addDays(iso,n){var d=new Date(iso+'T12:00:00Z');d.setUTCDate(d.getUTCDate()+n);return d.toISOString().slice(0,10);}
function nyToday(){return new Intl.DateTimeFormat('en-CA',{timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());}

/* ---------- pixel portraits, drawn by the office itself ---------- */
var faces=[];
function face(id){var c=el('canvas','face');c.width=c.height=28;c.setAttribute('aria-hidden','true');faces.push({id:id,c:c});return c;}
function drawFaces(){faces.forEach(function(f){if(f.c.offsetParent)window.NYC_OFFICE.portrait(f.id,f.c);});}

/* ---------- the week ---------- */
var sections=(Array.isArray(issue.sections)?issue.sections:[]).filter(function(s){return s&&Array.isArray(s.items);});
var byRef={};
sections.forEach(function(s){s.items.forEach(function(it){if(it&&it.ref)byRef[it.ref]=it;});});
/* issues from before the weekly change cover one day and their items list no days */
function daysOf(it){return Array.isArray(it.days)&&it.days.length?it.days:[issue.date];}
var weekly=Array.isArray(issue.days)&&issue.days.length>0;
var dates=weekly?issue.days.map(function(d){return d.date;}):[issue.date];
var shown=null,dayBox,dayBar;

function place(it){
  return [str(it.venue)!==str(it.name)?str(it.venue):'',str(it.address),str(it.neighborhood),str(it.borough)].filter(Boolean).join(', ');
}
function source(it){
  if(!/^https?:\/\//i.test(it.url||''))return null;
  var a=link(it.url,'Check the source');a.setAttribute('aria-label','Check the source for '+str(it.name));return a;
}
function row(it){
  var li=el('li'),w=el('div','w');
  add(w,el('h3',null,str(it.name)),str(it.summary)&&el('p',null,str(it.summary)),
    str(it.condition)&&el('p','quiet',str(it.condition).replace(/^./,function(c){return c.toUpperCase();})),
    place(it)&&el('p','quiet',place(it)),source(it));
  return add(li,el('span','t',str(it.time)),el('span','c',str(it.price)),w);
}
function topPicks(day){
  var picks=(Array.isArray(day.picks)?day.picks:[]).map(function(p){return {p:p,it:p&&(p.item||byRef[p.ref])};}).filter(function(x){return x.it;});
  if(!picks.length)return null;
  var s=el('section','top'),ol=el('ol');
  picks.forEach(function(x){
    var id=String(x.it.ref||x.p.ref||'').split(':')[0],sec=sections.filter(function(s){return s.agent===id;})[0];
    ol.appendChild(add(el('li'),sec&&tint(el('span','from',str(sec.section)),id),el('h3',null,str(x.it.name)),
      str(x.p.why)&&el('p','why',str(x.p.why)),
      el('p','fact',[str(x.it.time),str(x.it.price)].filter(Boolean).join(', ')),
      el('p','quiet',place(x.it)),source(x.it)));
  });
  return add(s,el('h2',null,'If you only do '+(picks.length===1?'one thing':picks.length===2?'two things':'three things')),ol);
}
/* One-off events first. Picks that repeat all week take turns being near the top. */
function itemsOn(s,date){
  var items=s.items.filter(function(it){return it&&str(it.name)&&daysOf(it).indexOf(date)>=0;});
  var turn=dates.indexOf(date);
  return items.map(function(it,i){return {it:it,n:daysOf(it).length,k:(i+items.length-turn%items.length)%items.length};})
    .sort(function(a,b){return a.n-b.n||a.k-b.k;}).map(function(x){return x.it;});
}
function sectionBlock(s,items){
  var box=tint(el('section','sec'),s.agent),ul=el('ul','rows');
  add(box,add(el('header'),face(s.agent),el('h2',null,str(s.section))),ul);
  items.slice(0,PER_SECTION).forEach(function(it){ul.appendChild(row(it));});
  if(items.length>PER_SECTION){
    var more=el('details','more'),rest=el('ul','rows');
    items.slice(PER_SECTION).forEach(function(it){rest.appendChild(row(it));});
    box.appendChild(add(more,add(el('summary'),el('span','less','Show fewer'),el('span','plus','Show '+(items.length-PER_SECTION)+' more')),rest));
  }
  return box;
}
function showDay(date){
  if(dates.indexOf(date)<0||date===shown)return;
  var dir=shown?(date>shown?'go-next':'go-prev'):'';shown=date;
  faces=faces.filter(function(f){return !dayBox.contains(f.c);});
  dayBox.textContent='';
  var day=weekly?issue.days.filter(function(d){return d.date===date;})[0]||{}:{intro:issue.intro,picks:issue.picks};
  var lead=add(el('header','lead'),el('h1',null,fmt(date,{weekday:'long',month:'long',day:'numeric'})),str(day.intro)&&el('p',null,str(day.intro)));
  add(dayBox,lead,topPicks(day));
  var any=false;
  sections.forEach(function(s){var items=itemsOn(s,date);if(items.length){any=true;dayBox.appendChild(sectionBlock(s,items));}});
  if(!any)lead.appendChild(el('p','quiet','No confirmed picks for this day.'));
  dayBox.className='day';void dayBox.offsetWidth;dayBox.className='day '+dir;
  Array.prototype.forEach.call(dayBar.children,function(b){b.setAttribute('aria-pressed',String(b.dataset.d===date));});
  drawFaces();
}
/* A new day starts at its headline, and the office stays as small or large as it was. */
function pickDay(date){
  showDay(date);
  try{history.replaceState(null,'','#day-'+date);}catch(e){}
  toTop();
}
function weekPanel(){
  var p=el('section','panel');p.setAttribute('aria-label','This week');
  dayBar=el('div','days');dayBar.setAttribute('role','group');dayBar.setAttribute('aria-label','Choose a day');
  dayBox=el('div','day');
  if(!issue.date)return add(p,el('h1',null,'The first issue is on its way'),el('p',null,'New issues come out on Mondays at 9am New York time.'));
  if(dates.length>1){
    dates.forEach(function(d){
      var b=add(el('button',d===nyToday()?'now':''),el('span',null,fmt(d,{weekday:'short'})),el('b',null,fmt(d,{day:'numeric'})));
      b.type='button';b.dataset.d=d;b.setAttribute('aria-label',fmt(d,{weekday:'long',month:'long',day:'numeric'})+(d===nyToday()?', today':''));
      b.addEventListener('click',function(){pickDay(d);});
      dayBar.appendChild(b);
    });
    p.style.paddingTop='0';p.style.gap='16px';p.appendChild(dayBar);
    var x=0,y=0;
    dayBox.addEventListener('touchstart',function(e){x=e.touches[0].clientX;y=e.touches[0].clientY;},{passive:true});
    dayBox.addEventListener('touchend',function(e){
      var dx=e.changedTouches[0].clientX-x,dy=e.changedTouches[0].clientY-y;
      if(Math.abs(dx)>70&&Math.abs(dy)<45){var d=dates[dates.indexOf(shown)+(dx<0?1:-1)];if(d)pickDay(d);}
    },{passive:true});
  }
  return add(p,dayBox,el('p','quiet','An AI agent found every pick, and another checked it against the venue’s or organizer’s own page. Times change, so check the source before you go.'));
}

/* ---------- the agents ---------- */
function setupOf(id){return PUB.agents.filter(function(a){return a.id===id;})[0];}
function agentsPanel(){
  var p=el('section','panel'),staff=el('div','staff');p.setAttribute('aria-label','Meet the agents');
  PUB.profiles.forEach(function(f){
    var a=setupOf(f.id),name=a?a.name:'Mochi',art=tint(el('article','prof'),f.id),w=el('div','words');
    art.id='profile-'+f.id;
    add(w,el('h2',null,name),el('p','job',f.job),f.line&&el('blockquote',null,'“'+f.line+'”'),el('p','bio',f.bio));
    if(f.habits.length){
      var dl=el('dl','habits');
      f.habits.forEach(function(h){add(dl,add(el('div'),el('dt',null,h[0]),el('dd',null,h[1])));});w.appendChild(dl);
    }
    staff.appendChild(add(art,add(el('div','portrait'),face(f.id)),w));
  });
  return add(p,add(el('header','lead'),el('h1',null,'Meet the agents'),el('p',null,'Four researchers, a fact-checker, a manager and a cat. The personalities are ours. The work is theirs.')),staff);
}

/* ---------- how it works ---------- */
function block(title){return add(el('section','block'),el('h2',null,title));}
/* a row that opens: a face, a title, a line of detail and an arrow */
function fold(id,agent,title,detail,body){
  var d=el('details');d.id=id;
  return add(d,add(el('summary'),face(agent),add(el('div'),el('b',null,title),detail&&el('span',null,detail)),el('span','open')),add(el('div','in'),body));
}
/* One row per researcher around the lists the office script fills in. A run that is missing gets no row. */
function foundRows(){
  var box=el('div','conf'),lists=Array.prototype.slice.call(document.getElementById('lists').children);
  PUB.agents.forEach(function(a){
    var res=docs['results-'+a.id],n=((docs['checks-'+a.id]||{}).counts)||{};
    var sec=lists.filter(function(l){return l.querySelector('h2').textContent===a.section;})[0];
    if(!res||!sec)return;
    var count=(Array.isArray(res.items)?res.items:[]).filter(function(it){return it&&str(it.name);}).length;
    var detail=[count+' found',n.fix&&n.fix+' fixed by Vera',n.drop&&n.drop+' dropped'].filter(Boolean).join(', ');
    box.appendChild(fold('found-'+a.id,a.id,a.name+'’s '+a.section.toLowerCase(),detail,sec.querySelector('.list')));
  });
  return box;
}
function howPanel(){
  var p=el('section','panel'),conf=el('div','conf'),$=function(id){return document.getElementById(id);};p.setAttribute('aria-label','How it works');
  add(p,add(el('header','lead'),el('h1',null,'How it works'),
    el('p',null,'Once a week, four researchers start at the same time. Vera re-opens every source and marks each pick checked, fixed or dropped. The Boss builds the issue and reviews the team. It comes out on Monday at 9am New York time.')));
  PUB.agents.forEach(function(a){
    var model='Claude '+a.model.charAt(0).toUpperCase()+a.model.slice(1);
    conf.appendChild(fold('setup-'+a.id,a.id,a.name,a.section+', runs on '+model,el('pre',null,a.body)));
  });
  p.appendChild(add(block('Agent configurations'),el('p','quiet','These are the real instructions the office runs on.'),conf));
  /* the office script keeps these parts up to date wherever they sit */
  var review=el('button','btn','Read the Boss’s team review');review.type='button';review.style.alignSelf='flex-start';
  review.addEventListener('click',function(){$('openReview').click();});
  p.appendChild(add(block('The latest run'),$('pipe'),review));
  p.appendChild(add(block('Activity'),$('log'),$('logEmpty')));
  var found=foundRows();
  if(found.children.length)p.appendChild(add(block('Everything the agents found'),el('p','quiet','Every item, with what Vera changed and why.'),found));
  p.appendChild(add(block('Run history'),$('histWrap'),$('histEmpty')));
  var ul=el('ul','links');ul.appendChild(add(el('li'),link(PUB.repoUrl,'Read the code on GitHub')));
  return add(p,add(block('Build on it'),ul));
}

/* ---------- the page around them ---------- */
var TABS=[
  ['week','This week','<path d="M4 6h16v14H4zM4 10h16M8 3v4M16 3v4"/>'],
  ['agents','Meet the agents','<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c0-4 3-6 6.500-6s6.500 2 6.500 6M16 5a3.500 3.500 0 0 1 0 6.500M18 14.500c2.200.8 3.500 2.700 3.500 5.500"/>'],
  ['how','How it works','<path d="M4 7h9M18 7h2M4 17h2M11 17h9"/><circle cx="15.500" cy="7" r="2.500"/><circle cx="8.500" cy="17" r="2.500"/>']
];
var panels={},nav,pane,stage,masthead,tab=null;
/* how far the page scrolls before the office is down to its strip */
function travel(){return pane.offsetHeight-parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--mini'));}
function shrink(){
  var full=pane.offsetHeight,t=travel(),y=Math.min(t,Math.max(0,window.scrollY)),p=t>0?y/t:0;
  if(calm.matches)p=p<1?0:1;
  pane.classList.toggle('mini',p>.75);
  pane.style.setProperty('--p',p);
  stage.style.transform='scale('+(1-p*(1-(full-t)/stage.offsetHeight))+')';
  /* the name rides along with the part still in view */
  masthead.style.transform='translateY('+y+'px)';
  masthead.style.height=window.innerWidth>=620?full-y+'px':'';
}
function toTop(){var t=travel();if(window.scrollY>t)window.scrollTo(0,t);}
function route(first){
  var h=first?wanted:location.hash.slice(1),m=/^(week|agents|how|day)(?:-([\w-]+))?$/.exec(h)||['','week'];
  var next=m[1]==='day'?'week':m[1],from=TABS.findIndex(function(t){return t[0]===tab;}),to=TABS.findIndex(function(t){return t[0]===next;});
  if(next!==tab){
    tab=next;
    TABS.forEach(function(t,i){
      panels[t[0]].hidden=t[0]!==next;
      if(t[0]===next)nav.children[i].setAttribute('aria-current','page');else nav.children[i].removeAttribute('aria-current');
    });
    panels[next].classList.remove('go-next','go-prev');
    if(!first){void panels[next].offsetWidth;panels[next].classList.add(to>from?'go-next':'go-prev');}
  }
  if(m[1]==='day'&&m[2])showDay(m[2]);
  drawFaces();
  var target=m[2]&&document.getElementById((m[1]==='how'?'setup-':'profile-')+m[2]);
  if(target){if(target.tagName==='DETAILS')target.open=true;target.scrollIntoView();}else if(!first)toTop();
}
document.addEventListener('DOMContentLoaded',function(){
  var site=el('div'),content=el('main','content'),office=window.NYC_OFFICE;site.id='site';
  function sky(){document.documentElement.dataset.sky=office.sky();}
  sky();setInterval(sky,2000);
  pane=el('header','office-pane');stage=document.querySelector('#view-nyc .stage');masthead=el('div','masthead');
  add(masthead,el('strong',null,'NYC Today'),el('p',null,'What to do in New York this week, picked and checked by an office of AI agents.'));
  add(pane,stage,masthead);
  nav=el('nav','tabbar');nav.setAttribute('aria-label','Main');
  TABS.forEach(function(t){var a=inner(t[0],'');a.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true">'+t[2]+'</svg>';a.appendChild(document.createTextNode(t[1]));nav.appendChild(a);});
  panels={week:weekPanel(),agents:agentsPanel(),how:howPanel()};
  add(content,nav,panels.week,panels.agents,panels.how);
  document.body.insertBefore(add(site,pane,content),document.body.firstChild);
  if(issue.date)showDay(dates.indexOf(nyToday())>=0?nyToday():dates[0]);
  try{history.replaceState(null,'','#'+(/^(week|agents|how|day)/.test(wanted)?wanted:'week'));}catch(e){}
  route(true);shrink();
  window.addEventListener('hashchange',function(){route(false);});
  window.addEventListener('scroll',shrink,{passive:true});window.addEventListener('resize',shrink);
  setInterval(drawFaces,150);
});
})();
