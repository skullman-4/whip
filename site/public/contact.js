(function(){
  var btn=document.getElementById("ct-btn"),p=document.getElementById("ct-panel"),msg=document.getElementById("ct-msg"),send=document.getElementById("ct-send");
  var M={ko:{sending:"보내는 중…",ok:"보냈어요. 감사합니다!",fail:"보내지 못했어요. 잠시 뒤에 다시 해 주세요.",empty:"메시지를 적어 주세요.",btn:"보내기"},
    en:{sending:"Sending…",ok:"Sent. Thank you!",fail:"Could not send. Please try again later.",empty:"Please write a message.",btn:"Send"},
    zh:{sending:"发送中…",ok:"已发送，谢谢！",fail:"发送失败，请稍后再试。",empty:"请填写消息。",btn:"发送"},
    ja:{sending:"送信中…",ok:"送信しました。ありがとうございます！",fail:"送信できませんでした。後でもう一度お試しください。",empty:"メッセージを入力してください。",btn:"送信"},
    fr:{sending:"Envoi…",ok:"Envoyé. Merci !",fail:"Échec de l'envoi. Réessayez plus tard.",empty:"Veuillez écrire un message.",btn:"Envoyer"}};
  function t(k){var l=document.documentElement.lang;return (M[l]||M.ko)[k]}
  function open(on){p.classList.toggle("open",on);if(on){msg.textContent="";setTimeout(function(){document.getElementById("ct-text").focus()},50)}}
  btn.onclick=function(){open(!p.classList.contains("open"))};
  document.getElementById("ct-x").onclick=function(){open(false)};
  document.addEventListener("keydown",function(e){if(e.key==="Escape")open(false)});
  p.onsubmit=function(e){
    e.preventDefault();
    var text=document.getElementById("ct-text").value.trim();
    if(text.length<2){msg.className="err";msg.textContent=t("empty");return}
    send.disabled=true;msg.className="";msg.textContent=t("sending");
    fetch("/api/contact",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({name:document.getElementById("ct-name").value,email:document.getElementById("ct-email").value,contact:document.getElementById("ct-contact").value,message:text,website:document.getElementById("ct-web").value})})
      .then(function(r){return r.json().catch(function(){return{}}).then(function(j){if(!r.ok||j.error)throw new Error(j.error||"")})})
      .then(function(){msg.className="ok";msg.textContent=t("ok");document.getElementById("ct-text").value=""})
      .catch(function(err){msg.className="err";msg.textContent=(document.documentElement.lang==="ko"&&err.message)?err.message:t("fail")})
      .then(function(){send.disabled=false});
  };
})();
