(function(){
  var h=document.querySelector("header"),pg=document.getElementById("prog"),tk=0;
  function onScroll(){h.classList.toggle("scrolled",window.scrollY>8);if(!tk){tk=1;requestAnimationFrame(function(){var m=document.documentElement.scrollHeight-innerHeight;pg.style.transform="scaleX("+(m>0?scrollY/m:0)+")";tk=0})}}
  var shotEl=document.querySelector(".shot");
  document.querySelectorAll(".tabs button").forEach(function(b){b.addEventListener("click",function(){var m=b.dataset.m;shotEl.dataset.mode=m;document.querySelectorAll(".tabs button").forEach(function(x){x.setAttribute("aria-selected",x===b)});document.querySelectorAll(".pane").forEach(function(p){p.hidden=p.dataset.p!==m})})});
  addEventListener("scroll",onScroll,{passive:true});onScroll();

  var vs=document.querySelectorAll(".sc .v"),rm=matchMedia("(prefers-reduced-motion: reduce)").matches;
  if("IntersectionObserver" in window&&!rm){
    vs.forEach(function(v){v.style.opacity=0;v.style.transition="opacity .5s";if(+v.dataset.to)v.textContent="0"});
    var so=new IntersectionObserver(function(l){l.forEach(function(x){if(!x.isIntersecting)return;so.disconnect();
      vs.forEach(function(v){var to=+v.dataset.to,d=+(v.dataset.dec||0);v.style.opacity=1;if(!to)return;
        var t0=performance.now();(function f(t){var p=Math.min(1,(t-t0)/800),e=1-Math.pow(1-p,3);v.textContent=(to*e).toFixed(d);if(p<1)requestAnimationFrame(f)})(t0)})
    })},{threshold:.4});
    so.observe(document.querySelector(".strip"));
  }
  var els=document.querySelectorAll(".reveal");
  if(!("IntersectionObserver" in window)){els.forEach(function(e){e.classList.add("on")});return}
  var io=new IntersectionObserver(function(list){list.forEach(function(x){if(x.isIntersecting){x.target.classList.add("on");io.unobserve(x.target)}})},{threshold:.12});
  els.forEach(function(e){io.observe(e)});
  if(matchMedia("(prefers-reduced-motion: reduce)").matches||!matchMedia("(pointer: fine)").matches)return;
  var hero=document.querySelector(".hero"),shot=document.querySelector(".shot");
  hero.addEventListener("pointermove",function(e){
    var r=shot.getBoundingClientRect(),x=(e.clientX-r.left-r.width/2)/innerWidth,y=(e.clientY-r.top-r.height/2)/innerHeight;
    shot.style.transform="rotateY("+(-8+x*6).toFixed(2)+"deg) rotateX("+(-y*5).toFixed(2)+"deg)";
  });
  hero.addEventListener("pointerleave",function(){shot.style.transform=""});
})();
