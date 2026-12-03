
(function(){
"use strict";
var reduce=matchMedia("(prefers-reduced-motion: reduce)").matches;
var $=function(s,r){return (r||document).querySelector(s)},$$=function(s,r){return Array.prototype.slice.call((r||document).querySelectorAll(s))};
function esc(s){return String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/"/g,"&quot;")}

/* theme */
var themes=["sunrise","noon","ember","dusk","midnight"],ti=0;
function setTheme(t,anim){
  ti=themes.indexOf(t);
  if(anim&&!reduce&&document.startViewTransition){document.startViewTransition(function(){document.documentElement.dataset.theme=t})}else document.documentElement.dataset.theme=t;
  $$("#tlist button").forEach(function(b){b.classList.toggle("on",b.dataset.t===t);b.setAttribute("aria-pressed",b.dataset.t===t)});
  try{localStorage.setItem("sunshine-theme",t)}catch(e){}
  var m=document.querySelector('meta[name="theme-color"]');if(m)m.content=getComputedStyle(document.documentElement).getPropertyValue("--bg").trim();
  setTimeout(function(){dispatchEvent(new Event("themechange"))},0);
}
var saved=null;try{saved=localStorage.getItem("sunshine-theme")}catch(e){}
setTheme(themes.indexOf(saved)>-1?saved:"sunrise");
function next(){setTheme(themes[(ti+1)%themes.length],true)}
$("#cycle").onclick=next;$("#cycle2").onclick=next;
$$("#tlist button").forEach(function(b){b.onclick=function(){setTheme(b.dataset.t,true)}});
document.addEventListener("keydown",function(e){
  if((e.key==="t"||e.key==="T")&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&!/INPUT|TEXTAREA/.test((e.target||{}).tagName))next();
});

/* nav */
var nav=$("#nav"),hero=$(".hero");
function navState(){nav.classList.toggle("solid",scrollY>hero.offsetHeight-90)}
addEventListener("scroll",navState,{passive:true});navState();
$("#menub").onclick=function(){var o=$("#menu").classList.toggle("open");this.setAttribute("aria-expanded",o)};
$$("#menu a").forEach(function(a){a.addEventListener("click",function(){$("#menu").classList.remove("open")})});

/* reveal + typed heading */
var rio=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){e.target.classList.add("in");rio.unobserve(e.target)}})},{threshold:.12});
$$(".rv,.blk,.srow,.row,.cmd").forEach(function(el){if(!el.classList.contains("rv"))el.classList.add("rv");rio.observe(el)});
var th=$("#typed"),tt=$(".tt",th),full=th.dataset.typed;
function typeIt(){if(reduce){tt.textContent=full;return}var i=0;(function s(){tt.textContent=full.slice(0,++i);if(i<full.length)setTimeout(s,70)})()}
if(reduce)tt.textContent=full;else{var tio=new IntersectionObserver(function(es){if(es[0].isIntersecting){tio.disconnect();setTimeout(typeIt,300)}},{threshold:.6});tio.observe(th)}

/* terminal demos */
var DEMOS={
 doctor:{title:"user@sunshine:~", lines:[
  ["p","$ sunshine-doctor"],["d","Sunshine OS doctor  (check only; add --fix to repair)"],[""],
  ["sec","☀ Identity"],["ok","  ✔ this is Sunshine OS (Sunshine OS)"],[""],
  ["sec","☀ Package manager"],["ok","  ✔ no lock file"],["ok","  ✔ package keyring present"],["ok","  ✔ package database consistent"],["ok","  ✔ no pending .pacnew files"],[""],
  ["sec","☀ Desktop"],["ok","  ✔ icon font is the tested version (4.0.0-1)"],[""],
  ["sec","☀ Boot"],["ok","  ✔ kernel image present"],["ok","  ✔ initramfs present"],["ok","  ✔ kernel image fully allocated (GRUB can read it)"],["ok","  ✔ GRUB menu present"],["ok","  ✔ EFI partition mounted"],[""],
  ["sec","☀ Restore points"],["ok","  ✔ snapper configured for /"],["ok","  ✔ snapper-timeline.timer enabled"],["ok","  ✔ grub-btrfsd.service enabled"],["ok","  ✔ automatic snapshot before/after every update (snap-pac)"],[""],
  ["ok","All good"]]},
 snap:{title:"user@sunshine:~", lines:[
  ["p","$ sudo pacman -S --noconfirm --needed cowsay"],["d","(3/3) Performing snapper post snapshots for the following configurations..."],["d","==> root: 3"],[""],
  ["p","$ sudo snapper -c root list"],
  ["","0 │ single │       │ current"],["","1 │ single │       │ Fresh install"],["","2 │ pre    │       │ pacman -S --noconfirm --needed cowsay"],["","3 │ post   │     2 │ cowsay"],[""],
  ["wn","Something broke? Reboot, pick \"Sunshine OS snapshots\" in the boot menu,"],["wn","then restore from Btrfs Assistant."]]},
 id:{title:"user@sunshine:~", lines:[
  ["p","$ sunshine-identity check"],["ok","Identity OK: Sunshine OS"],[""],
  ["p","$ head -3 /etc/os-release"],["","NAME=\"Sunshine OS\""],["","PRETTY_NAME=\"Sunshine OS\""],["","ID=sunshineos"],[""],
  ["d","A pacman hook runs this after every update of the filesystem package."],["d","Without it, an update would turn the system back into plain \"Arch Linux\"."]]}
};
var pre=document.getElementById("tpre"), ttl=document.getElementById("ttl"), run=0;
function esc(s){ return s.replace(/&/g,"&amp;").replace(/</g,"&lt;"); }
function play(name){
  var d=DEMOS[name], my=++run; ttl.textContent=d.title; pre.innerHTML="";
  var i=0;
  (function next(){
    if(my!==run||i>=d.lines.length) return;
    var L=d.lines[i++], cls=L[0], txt=L[1]||"", span=document.createElement("span"); if(cls) span.className=cls; pre.appendChild(span);
    if(cls==="p" && !reduce){ var k=0; (function ty(){ if(my!==run) return; span.textContent=txt.slice(0,++k); if(k<txt.length) setTimeout(ty,28); else { pre.appendChild(document.createTextNode("\n")); setTimeout(next,350);} })(); }
    else { span.innerHTML=esc(txt); pre.appendChild(document.createTextNode("\n")); setTimeout(next, reduce?0:120); }
  })();
}



$$("[data-demo]").forEach(function(b){b.addEventListener("click",function(){$$("[data-demo]").forEach(function(o){o.classList.remove("on")});b.classList.add("on");play(b.dataset.demo)})});
var started=false,tmio=new IntersectionObserver(function(es){if(es[0].isIntersecting&&!started){started=true;play("doctor")}},{threshold:.3});tmio.observe($(".term2"));

/* pixel field */
function rgb(v){v=(v||"").trim();if(v[0]==="#"){if(v.length===4)v="#"+v[1]+v[1]+v[2]+v[2]+v[3]+v[3];return[parseInt(v.slice(1,3),16),parseInt(v.slice(3,5),16),parseInt(v.slice(5,7),16)]}return[255,177,46]}
function hash(i,j){var h=(i*374761393+j*668265263)^0x5bd1e995;h=(h^(h>>>13))*1274126177;return((h^(h>>>16))>>>0)/4294967295}
function Field(cv,host,o){
  var ctx=cv.getContext("2d"),W,H,P,col,crest,light,t0=performance.now(),raf=0,on=true;
  var heat=new Map(),ripples=[],lx=null,ly=null,ptr=false;
  function pal(){var s=getComputedStyle(document.documentElement);col=rgb(s.getPropertyValue("--lit"));crest=rgb(s.getPropertyValue("--crest"));var b=rgb(s.getPropertyValue("--field-bg"));light=(b[0]+b[1]+b[2])/3>140}
  function size(){var d=Math.min(devicePixelRatio||1,2),r=host.getBoundingClientRect();W=r.width;H=r.height;cv.width=Math.round(W*d);cv.height=Math.round(H*d);ctx.setTransform(d,0,0,d,0,0);P=Math.max(10,Math.min(20,Math.round(W/72)))}
  function dens(i,j){var x=(i*P)/W-.5,y=(j*P)/H,ex=Math.min(1,Math.pow(Math.abs(x)*2,1.6));return o.up?Math.min(.5,.012+.34*ex+.28*Math.pow(1-y,2.5)*(.3+.7*ex)):Math.min(.55,.012+.34*ex+.30*Math.pow(y,3)*(.25+.75*ex))}
  /* pointer: light up the cells around the cursor and leave a fading trail */
  function poke(x,y,str,R){
    var ci=Math.floor(x/P),cj=Math.floor(y/P),rc=Math.ceil(R/P);
    for(var dj=-rc;dj<=rc;dj++)for(var di=-rc;di<=rc;di++){
      var i=ci+di,j=cj+dj,dx=(i+.5)*P-x,dy=(j+.5)*P-y,d=Math.sqrt(dx*dx+dy*dy);if(d>=R)continue;
      var v=Math.pow(1-d/R,1.5)*str,k=j*4096+i,o2=heat.get(k)||0;if(v>o2)heat.set(k,v);
    }
  }
  function move(e){
    var r=host.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top;
    if(y<0||y>H)return;
    if(lx!==null){var dx=x-lx,dy=y-ly,n=Math.max(1,Math.ceil(Math.sqrt(dx*dx+dy*dy)/(P*.6)));for(var s=1;s<=n;s++)poke(lx+dx*s/n,ly+dy*s/n,1,P*8)}else poke(x,y,1,P*8);
    lx=x;ly=y;
  }
  if(o.interactive&&!reduce){
    host.addEventListener("pointermove",move,{passive:true});
    host.addEventListener("pointerleave",function(){lx=ly=null});
    host.addEventListener("pointerdown",function(e){var r=host.getBoundingClientRect();ripples.push({x:e.clientX-r.left,y:e.clientY-r.top,t:performance.now()})},{passive:true});
  }
  function draw(now){
    var t=(now-t0)/1000;ctx.clearRect(0,0,W,H);
    var nc=Math.ceil(W/P)+1,nr=Math.ceil(H/P)+1,sz=Math.max(3,Math.round(P*.5)),off=Math.round((P-sz)/2);
    for(var j=0;j<nr;j++)for(var i=0;i<nc;i++){
      var h=hash(i+7,j+13);if(h>dens(i,j))continue;
      var cx=(i*P)/W-.5,k=reduce||!o.intro?1:Math.min(1,Math.max(0,(t-Math.abs(cx)*.9-hash(j,i)*.6)/.5));
      if(k<=0)continue;k=Math.round(k*3)/3;
      var a=(.08+.22*hash(i,j*3+1))*(light?1.5:1);
      if(hash(i*5,j*7)<.14&&!reduce)a*=.55+.45*Math.sin(t*(.6+hash(i,j)*1.4)+h*20);
      ctx.fillStyle="rgba("+col[0]+","+col[1]+","+col[2]+","+(a*k).toFixed(3)+")";
      ctx.fillRect(i*P+off,j*P+off,sz,sz);
    }
    if(o.interactive&&!reduce){
      var nowMs=performance.now();
      ripples=ripples.filter(function(r){return nowMs-r.t<1500});
      ripples.forEach(function(r){var age=(nowMs-r.t)/1000,rad=age*520,str=.85*(1-age/1.5),steps=Math.max(12,Math.round(6.283*rad/(P*.8)));for(var q=0;q<steps;q++){var an=q/steps*6.283;poke(r.x+Math.cos(an)*rad,r.y+Math.sin(an)*rad,str,P*1.6)}});
      heat.forEach(function(v,k){
        v*=.9;if(v<.04){heat.delete(k);return}heat.set(k,v);
        var i=k%4096,j=(k-i)/4096,s2=Math.round(P*(.3+.62*v)),o2=Math.round((P-s2)/2),m=Math.min(1,v*1.1);
        var r=Math.round(col[0]+(crest[0]-col[0])*m),g=Math.round(col[1]+(crest[1]-col[1])*m),b=Math.round(col[2]+(crest[2]-col[2])*m);
        ctx.fillStyle="rgba("+r+","+g+","+b+","+Math.min(1,.18+.95*v).toFixed(3)+")";
        ctx.fillRect(i*P+o2,j*P+o2,s2,s2);
      });
    }
  }
  var last=0;function loop(n){if(!on)return;if(n-last>(o.interactive?30:66)){last=n;draw(n)}raf=requestAnimationFrame(loop)}
  function go(){cancelAnimationFrame(raf);pal();size();draw(performance.now());if(!reduce&&on)raf=requestAnimationFrame(loop)}
  var rz;addEventListener("resize",function(){clearTimeout(rz);rz=setTimeout(function(){size();draw(performance.now())},120)});
  addEventListener("themechange",function(){pal();draw(performance.now())});
  new IntersectionObserver(function(es){on=es[0].isIntersecting;if(on&&!reduce){cancelAnimationFrame(raf);raf=requestAnimationFrame(loop)}else cancelAnimationFrame(raf)}).observe(host);
  go();setTimeout(go,60);
}
Field($("#px"),hero,{intro:true,interactive:true});
/* animated logo: build-up once, then the 10 s idle loop (assets/logo-anim); the strip is cut out of it after the build-up */
(function(){
  var stage=$("#stage"), cv=$("#logo"), ctx=cv.getContext("2d");
  var CROP={x:9,y:3}, N=64, NH=76, MID=32, BAND=10, CUT_AT=4.7, CUT_DUR=1.1, base="assets/logo-anim/";
  ctx.imageSmoothingEnabled=false;
  var V="?v=20261113f"; /* bump to force every browser to re-fetch the logo sheets */
  function img(src){return new Promise(function(res,rej){var i=new Image();i.onload=function(){res(i)};i.onerror=rej;i.src=src+(src.indexOf("logo-pixel")<0?V:"")})}
  function ease(x){x=Math.min(1,Math.max(0,x));return x<.5?4*x*x*x:1-Math.pow(-2*x+2,3)/2}
  function cutRows(t){return reduce?BAND:Math.round(BAND*ease((t-CUT_AT)/CUT_DUR))}
  function fallback(){img("assets/logo-pixel.png").then(function(i){ctx.drawImage(i,0,0,N,N);cut(BAND);stage.classList.add("lines");setTimeout(function(){stage.classList.add("cut")},500)})}
  function cut(rows){if(rows>0){var y0=Math.floor(MID-rows/2);ctx.clearRect(0,y0,N,rows)}}
  fetch(base+"sprite-lite.json"+V).then(function(r){return r.json()}).then(function(m){
    return Promise.all([img(base+m.intro.file),img(base+m.loop.file)]).then(function(im){
      var fw=m.frame_w,fh=m.frame_h,cols=m.cols,fps=m.fps,introDur=m.intro.frames/fps,last="",vis=true,start=0;
      function draw(sheet,i,t){
        ctx.clearRect(0,0,N,NH);
        ctx.drawImage(sheet,(i%cols)*fw+CROP.x,Math.floor(i/cols)*fh+CROP.y,N,NH,0,0,N,NH);
        cut(cutRows(t));
      }
      if(reduce){stage.classList.remove("js");draw(im[0],m.intro.frames-1,99);return}
      start=performance.now();window.SUNSHINE_T0=start;
      new IntersectionObserver(function(es){vis=es[0].isIntersecting}).observe(cv);
      function tick(now){
        var t=(now-start)/1000;
        if(t>=CUT_AT-.5&&!stage.classList.contains("lines"))stage.classList.add("lines");
        if(t>=CUT_AT&&!stage.classList.contains("cut"))stage.classList.add("cut");
        if(vis){
          var sheet,i;
          if(t<introDur){sheet=im[0];i=Math.min(m.intro.frames-1,Math.floor(t*fps))}
          else{sheet=im[1];i=Math.floor((t-introDur)*fps)%m.loop.frames}
          var key=(sheet===im[0]?"a":"b")+i+":"+cutRows(t);
          if(key!==last){last=key;draw(sheet,i,t)}
        }
        requestAnimationFrame(tick);
      }
      requestAnimationFrame(tick);
    });
  }).catch(fallback);
})();
/* halo: nine pixel rays on one half circle (180 to 0 degrees, 22.5 apart). The circle is centred low, below the strip, so its top ray sits exactly where the logo's own top ray used to be, just above the apex; the rays appear from the centre outwards, both sides together, then slide in and out */
(function(){
  var cv=$("#halo"), ctx=cv.getContext("2d"), W=104, H=76, CX=51, CY=70, HALO_AT=4.5;
  var ANG=[180,157.5,135,112.5,90,67.5,45,22.5,0], LEN=[7,7,7,7,7,7,7,7,7], R0=[41,41,41,41,41,41,41,41,41];   // centre (51,70); the top ray runs from y 29 to y 22
  var pal;
  function rgb(v){v=(v||"").trim();if(v[0]==="#"){if(v.length===4)v="#"+v[1]+v[1]+v[2]+v[2]+v[3]+v[3];return"rgb("+parseInt(v.slice(1,3),16)+","+parseInt(v.slice(3,5),16)+","+parseInt(v.slice(5,7),16)+")"}return"#ffb12e"}
  function colors(){var s=getComputedStyle(document.documentElement);pal=["--crest","--hover","--lit","--mid"].map(function(n){return rgb(s.getPropertyValue(n))})}
  function out(x){x=Math.min(1,Math.max(0,x));return 1-Math.pow(1-x,2.2)}
  function ray(i,grow,off){
    var th=ANG[i]*Math.PI/180, dx=Math.cos(th), dy=-Math.sin(th), px=Math.sin(th), py=Math.cos(th), len=LEN[i], seen={};
    for(var s=0;s<=len*grow;s+=.5){
      var hw=1.05*(1-s/len)+.3, f=s/len, c=f<.35?pal[2]:f<.7?pal[1]:pal[0];
      for(var u=-hw;u<=hw;u+=.5){
        var x=Math.floor(CX+dx*(R0[i]+off+s)+px*u), y=Math.floor(CY+dy*(R0[i]+off+s)+py*u), k=y*W+x;
        if(x<0||y<0||x>=W||y>=H||seen[k])continue; seen[k]=1; ctx.fillStyle=c; ctx.fillRect(x,y,1,1);
      }
    }
  }
  function frame(t){
    ctx.clearRect(0,0,W,H);
    for(var i=0;i<9;i++){
      var d=Math.abs(i-4), g=reduce?1:out((t-HALO_AT-.16*d)/.3);      // d = steps from the central ray
      if(g<=0)continue;
      var tt=t-HALO_AT-1.9, off=(!reduce&&tt>0)?Math.round(2*Math.pow(Math.sin(Math.PI*(tt-.28*d)/3.2),2)):0;
      ray(i,g,off);
    }
  }
  colors(); addEventListener("themechange",function(){colors();last=""; if(reduce)frame(99)});
  var last="";
  if(reduce){frame(99);return}
  function tick(now){
    var base=window.SUNSHINE_T0||now, t=(now-base)/1000;
    if(t>=HALO_AT-.2){
      var key=Math.floor(t*20); if(key!==last){last=key;frame(t)}
    }
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
})();
/* name written into the strip cut through the logo */
(function(){
  var stage=$("#stage"),cv=$("#wm"),ctx=cv.getContext("2d");
  var F={S:[".####","#....","#....",".###.","....#","....#","####."],U:["#...#","#...#","#...#","#...#","#...#","#...#",".###."],N:["#...#","##..#","#.#.#","#..##","#...#","#...#","#...#"],H:["#...#","#...#","#...#","#####","#...#","#...#","#...#"],I:["#####","..#..","..#..","..#..","..#..","..#..","#####"],E:["#####","#....","#....","####.","#....","#....","#####"],O:[".###.","#...#","#...#","#...#","#...#","#...#",".###."]};
  var TX="SUNSHINE OS",COLS=TX.length*6-1,cells=[];
  for(var k=0;k<TX.length;k++){var g=F[TX[k]];if(!g)continue;for(var r=0;r<7;r++)for(var c=0;c<5;c++)if(g[r][c]==="#")cells.push({c:k*6+c,r:r,d:(k*6+c)/COLS*.85+hash(k*6+c,r)*.5})}
  var P,w,h,pal,t0=performance.now(),raf=0,on=true;
  var band=["--crest","--hover","--lit","--lit","--mid","--mid","--dim"];
  function colors(){var s=getComputedStyle(document.documentElement);pal=band.map(function(n){return rgb(s.getPropertyValue(n))});pal.f=rgb(s.getPropertyValue("--text"))}
  function size(){var d=Math.min(devicePixelRatio||1,2),sw=stage.getBoundingClientRect().width,G=parseFloat(getComputedStyle(stage).getPropertyValue("--G"))||128,S=parseFloat(getComputedStyle(stage).getPropertyValue("--S"))||768;
    P=Math.max(3,Math.floor(sw*.94/COLS));w=COLS*P;h=7*P;cv.style.width=w+"px";cv.style.height=h+"px";cv.style.top=(S/2-h/2)+"px";cv.width=Math.round(w*d);cv.height=Math.round(h*d);ctx.setTransform(d,0,0,d,0,0)}
  function draw(now){
    var t=(now-(window.SUNSHINE_T0||t0))/1000;ctx.clearRect(0,0,w,h);var sz=Math.max(2,Math.round(P*.8)),off=Math.round((P-sz)/2);
    cells.forEach(function(q){
      var k=reduce?1:Math.min(1,Math.max(0,(t-5.85-q.d)/.4));if(k<=0)return;k=Math.round(k*3)/3;
      var p=pal[q.r],gl=(reduce||k<1)?0:Math.max(0,Math.sin(t*.8-q.c*.3)-.94)*14;
      ctx.fillStyle="rgba("+p[0]+","+p[1]+","+p[2]+","+k.toFixed(2)+")";ctx.fillRect(q.c*P+off,q.r*P+off,sz,sz);
      if(gl>.2){ctx.fillStyle="rgba("+pal.f[0]+","+pal.f[1]+","+pal.f[2]+","+Math.min(.55,gl*.5).toFixed(2)+")";ctx.fillRect(q.c*P+off,q.r*P+off,sz,sz)}
    });
  }
  var last=0;function loop(n){if(!on)return;if(n-last>50){last=n;draw(n)}raf=requestAnimationFrame(loop)}
  function go(){cancelAnimationFrame(raf);colors();size();draw(performance.now());if(!reduce&&on)raf=requestAnimationFrame(loop)}
  var rz;addEventListener("resize",function(){clearTimeout(rz);rz=setTimeout(function(){size();draw(performance.now())},120)});
  addEventListener("themechange",function(){colors();draw(performance.now())});
  new IntersectionObserver(function(es){on=es[0].isIntersecting;if(on&&!reduce){cancelAnimationFrame(raf);raf=requestAnimationFrame(loop)}else cancelAnimationFrame(raf)}).observe(stage);
  go();setTimeout(go,60);
})();
Field($("#fpx"),$("footer"),{up:true});

/* Releases and the ISO download. The ISO is stored on GitHub Releases in parts (GitHub caps a release file at 2 GB). A Cloudflare Worker
   (worker/iso-download.js in the Sunshine OS repo) streams the parts back as ONE file and answers with "Content-Disposition: attachment",
   so a click on the button is a normal link: the browser saves the file and stays on this page. release.json, next to this page,
   lists the releases; tools/release-github.sh in the repo adds an entry on every publish. */
var RELS="https://github.com/tak0dan/SunshineOS/releases/tag/";
function mb(n){return n>1e9?(n/1e9).toFixed(2)+" GB":Math.round(n/1e6)+" MB"}
function fd(s){try{return new Date(s).toLocaleDateString("en",{year:"numeric",month:"long",day:"numeric"})}catch(e){return s}}
var isoUrl="",btn=$("#dlbtn");
btn.addEventListener("click",function(e){
  if(!isoUrl){e.preventDefault();$("#dlsm").textContent="No ISO has been published yet.";return}
  $("#dlsm").textContent="Your download is starting. Look in your browser's downloads.";   /* default action: the link downloads */
});
fetch("release.json",{cache:"no-cache"})
.then(function(r){if(!r.ok)throw 0;return r.json()})
.then(function(d){
  /* the newest file named SunshineOS_<version>_Release_<date>.iso wins (newest date first, then highest version) */
  var rs=(d.releases||[]).filter(function(r){return r.url&&/^SunshineOS_.+_Release_.+\.iso$/.test(r.file||"")});
  rs.sort(function(a,b){return String(b.date).localeCompare(String(a.date))||String(b.version).localeCompare(String(a.version),undefined,{numeric:true})});
  if(!rs.length)throw 0;
  var top=rs[0];isoUrl=top.url;btn.href=top.url;
  $("#releases").hidden=false;$$(".rl").forEach(function(a){a.hidden=false});
  var lab="Sunshine OS "+top.version;$("#relpilltext").textContent=lab+" is available";$("#relpill").hidden=false;
  $("#dlinfo").textContent="Latest ISO: "+lab+", published "+fd(top.date)+".";
  $("#dlbtntext").textContent=lab+" (x86_64) · "+mb(top.size);
  /* the USB command uses the real file name from release.json; replace sdX with your USB stick */
  $("#ddcmd").textContent="cd ~/Downloads\nsudo dd if="+top.file+" of=/dev/sdX bs=4M status=progress oflag=sync";
  $("#dlsm").innerHTML='<a href="'+esc(RELS+top.tag)+'">All files</a><span title="'+esc(top.sha256)+'">SHA-256 '+esc(top.sha256.slice(0,12))+'&hellip;</span>';
  var ul=$("#newslist");ul.innerHTML="";
  rs.slice(0,6).forEach(function(r){
    var li=document.createElement("li");li.className="rv";
    li.innerHTML='<a href="'+esc(RELS+r.tag)+'"><time datetime="'+esc(r.date)+'">'+esc(fd(r.date))+'</time><span class="ti">Sunshine OS '+esc(r.version)+'</span><span class="ex">'+esc(mb(r.size))+", SHA-256 "+esc(r.sha256.slice(0,12))+"&hellip;</span></a>";
    ul.appendChild(li);rio.observe(li);
  });
}).catch(function(){
  $("#dlinfo").textContent="No release has been published yet. You can build the ISO yourself, see below.";
  $("#dlbtntext").textContent="Download the ISO";
  $("#newslist").innerHTML='<li style="padding:20px 0;color:var(--text-secondary);font-size:14px">No releases yet.</li>';
});
})();
