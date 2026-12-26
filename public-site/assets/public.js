/* Public version of the office page.
   1. Gives the page a read-only copy of its database, with no way to start runs.
   2. Adds the week's issue, the agents' setup and the project notes. */
(function(){
'use strict';
var PUB=window.NYC_PUBLIC,snap=PUB.snapshot;
/* The next issue ships with the page and takes over at its release time, Monday 9am in New York. */
var live=snap.next&&Date.now()>=Date.parse(snap.next.publishAt)?snap.next:snap.current;
var docs=live.documents;
/* visitors start in the office, not on the floor map */
if(!location.hash)try{history.replaceState(null,'','#nyc');}catch(e){}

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

var COLOR={rio:'#e3a008',fern:'#d6458f',basil:'#4f9d4a',juno:'#8a5cd6',vera:'#3a86c8',boss:'#6b7fb0'};
var PER_SECTION=5;
var issue=docs.issue||{};

function str(v){return typeof v==='string'?v.trim():'';}
function el(tag,cls,text){var e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e;}
function link(url,text){var a=el('a',null,text);a.href=url;a.target='_blank';a.rel='noopener noreferrer';return a;}
function fmt(iso,opts){opts.timeZone='UTC';return new Date(iso+'T12:00:00Z').toLocaleDateString('en-US',opts);}
function addDays(iso,n){var d=new Date(iso+'T12:00:00Z');d.setUTCDate(d.getUTCDate()+n);return d.toISOString().slice(0,10);}
function nyToday(){return new Intl.DateTimeFormat('en-CA',{timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());}
function section(id,title){
  var s=el('section','pub');s.setAttribute('aria-labelledby',id);
  var h=el('h2',null,title);h.id=id;s.appendChild(h);return s;
}

var sections=(Array.isArray(issue.sections)?issue.sections:[]).filter(function(s){return s&&Array.isArray(s.items);});
var byRef={};
sections.forEach(function(s){s.items.forEach(function(it){if(it&&it.ref)byRef[it.ref]=it;});});
/* issues from before the weekly change cover one day and their items list no days */
function daysOf(it){return Array.isArray(it.days)&&it.days.length?it.days:[issue.date];}
var weekly=Array.isArray(issue.days)&&issue.days.length>0;
var dates=weekly?issue.days.map(function(d){return d.date;}):[issue.date];

function itemCard(it,why){
  var li=el('li','pub-item');
  li.appendChild(el('b',null,str(it.name)));
  if(str(it.summary))li.appendChild(el('span',null,str(it.summary)));
  li.appendChild(el('span',null,[str(it.time),str(it.price),str(it.condition)].filter(Boolean).join(' · ')));
  li.appendChild(el('span','where',[str(it.venue)!==str(it.name)?str(it.venue):'',str(it.address),str(it.neighborhood),str(it.borough)].filter(Boolean).join(', ')));
  if(why)li.appendChild(el('span','why','Why we picked it: '+why));
  if(/^https?:\/\//i.test(it.url||''))li.appendChild(link(it.url,'Source'));
  return li;
}
function group(title,color,cards){
  var g=el('div','pub-group'),h=el('h3');
  if(color){var d=el('span','pub-dot');d.style.setProperty('--wc',color);h.appendChild(d);}
  h.appendChild(document.createTextNode(title));g.appendChild(h);
  var ul=el('ul','pub-list');cards.slice(0,PER_SECTION).forEach(function(c){ul.appendChild(c);});g.appendChild(ul);
  if(cards.length>PER_SECTION){
    var more=el('details'),rest=el('ul','pub-list');
    more.appendChild(el('summary',null,'Show '+(cards.length-PER_SECTION)+' more'));
    cards.slice(PER_SECTION).forEach(function(c){rest.appendChild(c);});
    more.appendChild(rest);g.appendChild(more);
  }
  return g;
}
/* One-off events first. Picks that repeat all week take turns being near the top. */
function itemsOn(s,date){
  var items=s.items.filter(function(it){return it&&str(it.name)&&daysOf(it).indexOf(date)>=0;});
  var turn=dates.indexOf(date);
  return items.map(function(it,i){return {it:it,n:daysOf(it).length,k:(i+items.length-turn%items.length)%items.length};})
    .sort(function(a,b){return a.n-b.n||a.k-b.k;}).map(function(x){return x.it;});
}
function showDay(box,date){
  box.textContent='';
  var day=weekly?issue.days.filter(function(d){return d.date===date;})[0]||{}:{intro:'',picks:issue.picks};
  box.appendChild(el('h3',null,fmt(date,{weekday:'long',month:'long',day:'numeric'})));
  if(str(day.intro))box.appendChild(el('p',null,str(day.intro)));
  var picks=(Array.isArray(day.picks)?day.picks:[]).map(function(p){return {why:str(p&&p.why),it:p&&(p.item||byRef[p.ref])};}).filter(function(p){return p.it;});
  if(picks.length)box.appendChild(group('Editor’s picks',null,picks.map(function(p){return itemCard(p.it,p.why);})));
  var any=false;
  sections.forEach(function(s){
    var items=itemsOn(s,date);if(!items.length)return;any=true;
    box.appendChild(group(str(s.section)+' · '+items.length,COLOR[s.agent],items.map(function(it){return itemCard(it);})));
  });
  if(!any)box.appendChild(el('p','pub-sub','No confirmed picks for this day.'));
}
function issueSection(){
  var s=el('section','pub');s.setAttribute('aria-labelledby','pub-week');
  if(!issue.date){var none=el('h2',null,'Latest issue');none.id='pub-week';s.appendChild(none);s.appendChild(el('p',null,'No issue yet.'));return s;}
  var h=el('h2','pub-title',weekly?
    'This week in NYC: '+fmt(issue.date,{month:'long',day:'numeric'})+' to '+fmt(addDays(issue.date,6),{month:'long',day:'numeric'}):
    'Latest issue: '+fmt(issue.date,{weekday:'long',month:'long',day:'numeric',year:'numeric'}));
  h.id='pub-week';s.appendChild(h);
  if(str(issue.intro))s.appendChild(el('p','pub-lede',str(issue.intro)));
  s.appendChild(el('p','pub-sub','Every pick was found by an AI agent and checked by another one against the venue’s or organizer’s own page. Times change, so check the source before you go.'));
  var box=el('div','pub'),first=dates.indexOf(nyToday())>=0?nyToday():dates[0];
  if(dates.length>1){
    var bar=el('div','pub-days');bar.setAttribute('role','group');bar.setAttribute('aria-label','Day');
    dates.forEach(function(d){
      var b=el('button','btn',fmt(d,{weekday:'short'})+' '+fmt(d,{day:'numeric'}));b.type='button';b.setAttribute('aria-pressed',String(d===first));
      b.addEventListener('click',function(){
        Array.prototype.forEach.call(bar.children,function(o){o.setAttribute('aria-pressed',String(o===b));});
        showDay(box,d);
      });
      bar.appendChild(b);
    });
    s.appendChild(bar);
  }
  s.appendChild(box);showDay(box,first);
  return s;
}

/* A visitor's own Claude gets a small version of the job, as a readable list. */
function tryPrompt(a){
  var monday=nyToday();while(new Date(monday+'T12:00:00Z').getUTCDay()!==1)monday=addDays(monday,1);
  var days=[0,1,2,3,4,5,6].map(function(n){var d=addDays(monday,n);return fmt(d,{weekday:'short'})+' '+d;}).join(', ');
  var week=fmt(monday,{weekday:'long',month:'long',day:'numeric'})+' to '+fmt(addDays(monday,6),{weekday:'long',month:'long',day:'numeric',year:'numeric'});
  return 'Please act as this AI research agent, using web search. This is a small trial, so find just 5 confirmed items in total, wherever the brief gives a bigger number. '+
    'Show them as a short readable list with links instead of JSON.\n\n'+
    a.body.replace(/<Week>/g,week).replace(/<DAYS>/g,days).replace(/<MAX>/g,'5');
}
function copy(btn,text){
  var label=btn.textContent,done=function(t){btn.textContent=t;setTimeout(function(){btn.textContent=label;},2500);};
  try{navigator.clipboard.writeText(text).then(function(){done('Copied. Now paste it in Claude');},function(){done('Copy blocked. Open the instructions instead');});}
  catch(e){done('Copy blocked. Open the instructions instead');}
}
function agentsSection(){
  var s=section('pub-agents','Meet the agents');
  s.appendChild(el('p',null,'These are the real settings and instructions the office runs on. You can’t run the team from here, but you can try a researcher in your own Claude account. It uses your limits and needs web search turned on.'));
  var ul=el('ul','pub-list');
  PUB.agents.forEach(function(a){
    var li=el('li','pub-item'),h=el('h3');h.style.display='flex';h.style.alignItems='center';h.style.gap='8px';
    var dot=el('span','pub-dot');dot.style.setProperty('--wc',COLOR[a.id]);h.appendChild(dot);h.appendChild(document.createTextNode(a.name));
    li.appendChild(h);
    li.appendChild(el('span',null,a.section+' · '+a.role));
    li.appendChild(el('span','where','Runs on Claude '+a.model.charAt(0).toUpperCase()+a.model.slice(1)));
    var d=el('details');d.appendChild(el('summary',null,'Read '+(a.id==='boss'?'the Boss':a.name)+'’s instructions'));d.appendChild(el('pre',null,a.body));li.appendChild(d);
    if(a.role==='researcher'){
      var row=el('div','pub-try'),b=el('button','btn','Copy '+a.name+' for your Claude');b.type='button';
      b.addEventListener('click',function(){copy(b,tryPrompt(a));});
      row.appendChild(b);row.appendChild(link('https://claude.ai/new','Open Claude'));li.appendChild(row);
    }
    ul.appendChild(li);
  });
  s.appendChild(ul);return s;
}
function aboutSection(){
  var s=section('pub-about','How it’s built');
  s.appendChild(el('p',null,'Once a week, a scheduled Claude run starts four researchers at the same time. Vera re-opens every source and marks each pick checked, fixed or dropped. The Boss builds the issue and reviews the team. The run is saved to Postgres through a Python service, and this site rebuilds itself. The new issue appears on Monday at 9am New York time.'));
  var ul=el('ul','pub-links'),a=el('li');a.appendChild(link(PUB.repoUrl,'Read the code on GitHub'));ul.appendChild(a);
  if(PUB.mcpUrl){
    var m=el('li');m.appendChild(document.createTextNode('Ask your own Claude about the picks: add this address as a custom connector (it can take a minute to wake up): '));
    m.appendChild(el('code',null,PUB.mcpUrl));ul.appendChild(m);
  }
  s.appendChild(ul);return s;
}

document.addEventListener('DOMContentLoaded',function(){
  var main=document.querySelector('#view-nyc main'),bar=main.querySelector('.bar'),lists=document.getElementById('lists');
  var week=issueSection(),agents=agentsSection();
  bar.after(week);week.after(agents);
  /* the researchers' full lists are long, so keep them folded */
  var all=el('details','pub-all');all.appendChild(el('summary',null,'See every item the agents found, with Vera’s corrections'));
  lists.before(all);all.appendChild(lists);
  main.appendChild(aboutSection());
});
})();
