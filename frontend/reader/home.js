import {scene} from "./art.js";
import {api} from "../shared/api.js";

const $ = s => document.querySelector(s);
const slides = [
  ["今日荐读","在山水之间，读懂乡土","从费孝通的《乡土中国》出发，走近村落里的人情与秩序。","查看今日荐书","乡土中国"],
  ["阅读日志","把日子写成一封信","今日摘记 · 留意窗外的季节，给远方的朋友写下三行字。","读《山间来信》","山间来信"],
  ["主题书单","当文明遇见星辰","从地球到遥远的星系，探索科幻作品中的文明与未来。","探索科幻书架","科幻"]
];
const groups = [
  ["文学小说","文学 科幻 经典 名著 爱情"],["计算机","计算机 编程 算法 机器学习 数据库 数据结构 linux web android 互联网"],
  ["历史文化","历史 传记 文化 宗教 佛教"],["经济管理","经济 金融 投资 管理 股票 理财 商业 创业"],
  ["自然科学","科学 科普 数学 科技"],["哲学心理","心理 哲学 思想 思维 心灵 判断与决策"],
  ["艺术设计","艺术 摄影 音乐 设计"],["教育成长","教育 成长 育儿 个人管理 时间管理"],
  ["生活健康","健康 生活 养生 旅行"],["社会科学","社会学 情感 两性"]
];
const paths = [
  "M3 4Q9 3 12 6Q16 3 21 4V20Q16 19 12 21Q8 19 3 20ZM12 6V21",
  "M2 4H22V17H2ZM12 17V21M7 21H17M8 8L6 10L8 12M16 8L18 10L16 12",
  "M2 9L12 3L22 9ZM5 12V18M12 12V18M19 12V18M2 21H22",
  "M3 21V4M3 21H22M7 17V13M13 17V10M19 17V6M6 9L13 5L18 3",
  "M9 3H15M10 3V10L4 19Q3 21 6 21H18Q21 21 20 19L14 10V3M8 14H16",
  "M9 20V16Q2 10 8 5Q12 1 17 6Q21 11 15 16V20ZM10 23H14M10 10L12 12L14 10M12 12V16",
  "M4 17L17 4Q20 1 22 5L9 18ZM4 17L3 22L9 18M14 7L18 10",
  "M2 9L12 4L22 9L12 14ZM6 12V17Q12 22 18 17V12M22 9V17",
  "M4 15Q1 5 21 3Q21 24 6 18M3 22L15 10",
  "M12 3A9 9 0 1 1 11.99 3M3 12H21M12 3Q3 12 12 21Q21 12 12 3"
];
export function cover(book, escape) {
  return '<span aria-hidden="true" class="cover tone'+(book.id%6)+'"><small>'+escape(book.category.name)+'</small><b>'+escape(book.title.slice(0,24))+'</b><i></i></span>';
}

export function setup({showView,showBook,escape,state,empty}) {
  let index=0, paused=matchMedia("(prefers-reduced-motion: reduce)").matches, timer, start, page=1, last=1, serial=0;
  const poster=$("#poster");
  function schedule(){
    clearTimeout(timer);
    if(!paused && !document.hidden && !poster.matches(":hover") && !poster.querySelector(":focus-visible") && state.view==="home" && state.user)
      timer=setTimeout(()=>slide(index+1),9000);
  }
  function slide(n){
    index=(n+slides.length)%slides.length;
    const [label,title,desc,cta]=slides[index];
    poster.dataset.slide=index;
    $("#issue").textContent=label+"　 /　"+new Date().toLocaleDateString("zh-CN",{month:"long",day:"numeric"});
    $("#headline").textContent=title;
    $("#dek").textContent=desc;
    $("#explore").textContent=cta+"　→";
    $("#art").innerHTML=scene(index);
    $("#dots").querySelectorAll("button").forEach((b,i)=>b.setAttribute("aria-pressed",i===index));
    schedule();
  }
  slides.forEach(([name],i)=>{
    const b=document.createElement("button");
    b.setAttribute("aria-label",name); b.onclick=()=>slide(i); $("#dots").append(b);
  });
  function pauseLabel(){
    $("#pause").textContent=paused?"▶":"Ⅱ";
    $("#pause").setAttribute("aria-label",paused?"自动播放":"暂停轮播");
  }
  pauseLabel(); slide(0);
  $("#pause").onclick=()=>{paused=!paused;pauseLabel();$("#pause").blur();schedule()};
  $("#back").onclick=()=>slide(index-1);
  $("#next").onclick=()=>slide(index+1);
  for(const event of ["mouseenter","mouseleave","focusin","focusout"])poster.addEventListener(event,()=>setTimeout(schedule,0));
  document.addEventListener("visibilitychange",schedule);
  poster.addEventListener("touchstart",e=>start=e.touches[0].clientX,{passive:true});
  poster.addEventListener("touchend",e=>{const dx=start-e.changedTouches[0].clientX;if(Math.abs(dx)>50)slide(index+Math.sign(dx))});
  function catalog(q="",id=""){
    const form=$("#catalog-form"); form.reset();form.q.value=q;form.category_id.value=id;
    state.booksPage=1;showView("catalog");
  }
  $("#explore").onclick=async()=>{
    const title=slides[index][4], epoch=state.epoch;
    if(index===2){const cat=state.categories.find(c=>c.name===title);return cat?catalog("",cat.id):catalog(title)}
    try{
      const result=await api("/books?q="+encodeURIComponent(title));
      if(epoch!==state.epoch)return;
      const book=result.items.find(b=>b.title===title);
      if(book)showBook(book.id);else catalog(title);
    }catch(e){$("#dek").textContent=e.message}
  };
  $("#mode").onchange=()=>$("#term").placeholder=$("#mode").selectedIndex?"描述你想读的内容，如探索宇宙的科幻小说":"搜索书名、作者、ISBN 或关键词";
  $("#quick").onsubmit=e=>{
    e.preventDefault();
    const q=$("#term").value.trim();
    if(!q)return;
    if(!$("#mode").selectedIndex)return catalog(q);
    showView("search");$("#semantic-form").reset();$("#semantic-form").query.value=q;$("#semantic-form").requestSubmit();
  };
  function tags(counts){
    const categories=state.categories;
    const pool=new Set(categories);
    const lists=groups.map(([label,names],i)=>{
      const items=categories.filter(c=>names.split(" ").includes(c.name));
      items.forEach(c=>pool.delete(c));
      return {label,items,i};
    }).filter(g=>g.items.length);
    if(pool.size)lists.push({label:"其他",items:[...pool],i:0});
    const target=$("#subtopics"), all=$("#all-tags");
    let selected=null;
    function select(k){
      selected=selected===k?null:k;
      target.hidden=selected===null;
      all.setAttribute("aria-expanded",selected==="all");
      all.textContent=selected==="all"?"收起分类 −":"全部分类 ＋";
      $("#topics").querySelectorAll("button").forEach((b,i)=>b.setAttribute("aria-expanded",i===selected));
      target.innerHTML=lists.map((g,i)=>selected==="all"||selected===i?
        '<div><strong>'+g.label+'</strong>'+g.items.map(c=>'<button data-cat="'+c.id+'">'+escape(c.name)+' <small>'+(counts[c.id]??"")+'</small></button>').join("")+'</div>':"").join("");
      target.querySelectorAll("button").forEach(b=>b.onclick=()=>catalog("",b.dataset.cat));
    }
    all.onclick=()=>select("all");
    target.hidden=true;all.textContent="全部分类 ＋";all.setAttribute("aria-expanded","false");
    $("#topics").innerHTML=lists.map(g=>'<button aria-expanded="false"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+paths[g.i]+'"/></svg>'+g.label+'</button>').join("");
    $("#topics").querySelectorAll("button").forEach((b,i)=>b.onclick=()=>select(i));
  }
  async function picks(){
    const req=++serial;
    try {
      const data=await api("/books?page_size=6&page="+page);
      if(req!==serial)return;
      last=Math.max(1,Math.ceil(data.total/6));
      $("#shuffle").disabled=last===1;
      $("#picks").innerHTML=data.items.map(b=>'<button data-id="'+b.id+'">'+cover(b,escape)+'<strong>'+escape(b.title)+'</strong><small>'+escape(b.authors.map(a=>a.name).join(" / "))+'</small></button>').join("")||empty("暂无在架图书");
    } catch(e){$("#picks").innerHTML=empty(e.message,true)}
  }
  $("#shuffle").onclick=()=>{page=page%last+1;picks()};
  for(const id of ["#picks","#ranking"])$(id).onclick=e=>{const b=e.target.closest("[data-id]");if(b)showBook(Number(b.dataset.id))};
  return async function home(){
    const epoch=state.epoch;
    schedule();tags({});picks();
    try{
      const data=await api("/discover");
      if(epoch!==state.epoch)return;
      tags(data.counts);
      const hot=data.popular.length>0;
      $("#rank-title").textContent=hot?"近 30 天借阅榜":"最近入库";
      $("#ranking").innerHTML=(hot?data.popular:data.newest).map((b,i)=>'<button data-id="'+b.id+'"><i>0'+(i+1)+'</i><span>'+escape(b.title)+'</span><small>'+(hot?b.n+" 次":"↗")+'</small></button>').join("")||empty("暂无记录");
    }catch(e){$("#ranking").innerHTML=empty(e.message,true)}
  };
}
