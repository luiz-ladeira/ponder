/* Minimal DOM/canvas stub: runs the explorer script headless and drives the tour. */
const fs=require('fs'),vm=require('vm'),path=require('path');
let src;
const target=process.argv[2]||'aopwiki_explorer_story_mock.html';
const ENGINE=/engine\.ts$/.test(target);
if(ENGINE){
  src=fs.readFileSync(target,'utf8').replace(/^export /gm,'');
}else{
  const html=fs.readFileSync(target,'utf8');
  src=html.slice(html.indexOf('<script>')+8, html.lastIndexOf('</script>'));
}
const RM = process.argv[3]==='rm';   // reduced motion on/off

const els=new Map();
function mkCtx(){
  const o={};
  return new Proxy(o,{get(t,k){
    if(k==='measureText')return()=>({width:12});
    if(k==='canvas')return canvas;
    if(k in t)return t[k];
    return ()=>{};
  },set(t,k,v){t[k]=v;if((k==='strokeStyle'||k==='fillStyle')&&global.__REC)global.__REC.push(k[0]+':'+String(v));return true;}});
}
let canvas;
function El(id){
  const e={
    id,_h:{},style:{},dataset:{},innerHTML:'',textContent:'',value:'',checked:true,hidden:false,
    children:[],clientWidth:1200,clientHeight:800,offsetWidth:1200,parentNode:null,
    classList:{_s:new Set(),add(c){this._s.add(c)},remove(c){this._s.delete(c)},
      toggle(c,f){f===undefined?(this._s.has(c)?this._s.delete(c):this._s.add(c)):(f?this._s.add(c):this._s.delete(c))},
      contains(c){return this._s.has(c)}},
    addEventListener(t,f){(this._h[t]=this._h[t]||[]).push(f)},
    removeEventListener(){},appendChild(c){this.children.push(c);return c},
    getBoundingClientRect(){return{left:0,top:0,width:380,height:3,right:380,bottom:3}},
    getContext(){return mkCtx()},focus(){},blur(){},remove(){},closest(){return this},
    _attr:{},getAttribute(k){return this._attr[k]===undefined?null:this._attr[k]},
    setAttribute(k,v){this._attr[k]=String(v)},
    querySelector(s){return q(s)},querySelectorAll(s){return qa(s)},
    click(){(this._h.click||[]).forEach(f=>f({target:this,preventDefault(){}}))},
    dispatchEvent(){return true}
  };
  e.parentNode=e; // sFill.parentNode.getBoundingClientRect()
  return e;
}
function get(id){if(!els.has(id))els.set(id,El(id));return els.get(id)}
function q(sel){
  const m=/#(?:pex-)?([A-Za-z0-9_-]+)/.exec(sel);
  if(/vizSeg button/.test(sel)){const v=/data-viz="(\w+)"/.exec(sel);return segBtn('viz',v?v[1]:'network');}
  if(m)return get(m[1]+(sel.includes(' ')?sel.replace(/[^A-Za-z0-9]/g,''):''));
  return get('sel:'+sel);
}
const segs={};
function segBtn(kind,val){
  const k=kind+':'+val;
  if(!segs[k]){const b=El(k);b.dataset[kind]=val;segs[k]=b;}
  return segs[k];
}
function qa(sel){
  if(/vizSeg button/.test(sel))return[segBtn('viz','network'),segBtn('viz','data')];
  if(/entSeg button/.test(sel))return[segBtn('ent','aop'),segBtn('ent','ke'),segBtn('ent','ker')];
  if(/dataMode button/.test(sel))return[segBtn('dm','count'),segBtn('dm','pct')];
  if(/chip button/.test(sel))return[];
  return[q(sel)];
}
canvas=get('cv');
const document={
  getElementById:get,querySelector:q,querySelectorAll:qa,
  createElement:()=>El('new'),addEventListener(){},body:get('body'),
  documentElement:El('html'),head:El('head')
};
document.body.classList._s=new Set();
let rafN=0;
const window={
  addEventListener(t,f){(window._h=window._h||{})[t]=(window._h[t]||[]).concat(f)},
  removeEventListener(){},
  matchMedia:()=>({matches:RM,addListener(){},addEventListener(){}}),
  devicePixelRatio:1,innerWidth:1440,innerHeight:900,
  requestAnimationFrame(f){if(process.env.NO_RAF)return 0;if(rafN++>4000)return 0;return setImmediate(()=>f(window.performance.now()+16))},
  cancelAnimationFrame(){},localStorage:{getItem:()=>null,setItem(){}},
  performance:{now:()=>global.__NOW!==undefined?global.__NOW:Date.now()},open(){},location:{href:''},getComputedStyle:()=>({})
};
const ctx=vm.createContext(Object.assign(window,{
  window,document,console,setTimeout,clearTimeout,setInterval,clearInterval,
  requestAnimationFrame:window.requestAnimationFrame,cancelAnimationFrame:window.cancelAnimationFrame,
  performance:window.performance,localStorage:window.localStorage,navigator:{userAgent:'node'},
  Image:function(){},ResizeObserver:function(){this.observe=()=>{};this.disconnect=()=>{}}
}));
if(ENGINE){
  const DATA=JSON.parse(fs.readFileSync('/home/ladeira/Ponder/frontend/public/aopwiki_graph_data.json','utf8'));
  ctx.DATA=DATA;
  const root=El('root');
  root.querySelector=q; root.querySelectorAll=qa; root.classList._s=new Set();
  ctx.__root=root;
  vm.runInContext(src+'\n;globalThis.__mount=mountExplorer;',ctx,{filename:'engine.js'});
  ctx.__unmount=ctx.__mount(root,DATA,{});
}else{
  vm.runInContext(src,ctx,{filename:'explorer.js'});
}
module.exports={ctx,get,q,qa,segs,document,window};
