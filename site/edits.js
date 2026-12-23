/* user edits made with site/editor (desktop >= 900px only) */
(function(){var d=document.getElementById("ui-edits-data");if(!d||/[?&]editing/.test(location.search))return;var m;try{m=JSON.parse(d.textContent)}catch(e){return}
var s=m.css||{},css="";for(var k in s){var r="";for(var a in s[k])r+=a+":"+s[k][a]+" !important;";css+=k+"{"+r+"}"}
if(css){var st=document.createElement("style");st.id="ui-edits-style";st.textContent="@media (min-width:900px){"+css+"}";document.head.appendChild(st)}
var t=m.text||{};window.__uiTexts=function(){for(var k in t){var el;try{el=document.querySelector(k)}catch(e){}if(el)el.innerHTML=t[k]}};
if(document.documentElement.lang==="ko")window.__uiTexts()})();
