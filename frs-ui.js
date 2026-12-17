(function(){
"use strict";
const body=document.body;
if(!body||body.dataset.frsOneMenuReady==="1")return;
body.dataset.frsOneMenuReady="1";
body.classList.add("frs-one-menu");

const channels=[
 ["/comunidade","Geral"],
 ["/minha-carta","Área do jogador"],
 ["/filiacao","Filiação de clubes"],
 ["/clube","Cadastrar clube"],
 ["/seu-clube","Workspace do clube"],
 ["/parcerias","Parcerias"],
  ["/parcerias/painel","Painel de Parcerias"],
 ["/institucional","Institucional"],
 ["/admin","Painel da Diretoria"],
 ["/denunciar","Denúncias"],
 ["/conta","Minha conta"],
 ["/","Portal público"]
];

const legacyNavigation=[
 ".frs-server-rail",".admin-server-rail",".server-rail",".rail",".frs-unified-rail",
 ".channel-sidebar",".frs-channel-sidebar","#admin-sidebar",".side",".sidebar",
 ".frs-unified-sidebar",".frs-global-channels"
];
document.querySelectorAll(legacyNavigation.join(",")).forEach(el=>{
 el.classList.add("frs-retired-navigation");
 el.setAttribute("aria-hidden","true");
});

document.querySelectorAll("header").forEach(header=>{
 if(header.matches(".channel-head,.channel-topbar"))return;
 header.querySelectorAll(":scope > nav,:scope > .top-actions,:scope > .actions,:scope > a:not(.brand)").forEach(el=>{
  el.classList.add("frs-retired-navigation");
  el.setAttribute("aria-hidden","true");
 });
});
document.querySelectorAll(".app-topbar > nav,.app-topbar > .top-actions,.topbar > nav,.topbar > .top-actions").forEach(el=>{
 el.classList.add("frs-retired-navigation");
 el.setAttribute("aria-hidden","true");
});

document.querySelectorAll("header:not(.channel-head):not(.channel-topbar)").forEach(header=>{
 [...header.children].forEach(child=>{
  const isBrand=child.matches(".brand,.brand-mark,.brand-copy,.crest")||child.querySelector(".brand,.brand-mark,.brand-copy,.crest");
  if(!isBrand&&child.querySelector("a,button")){
   child.classList.add("frs-retired-navigation");
   child.setAttribute("aria-hidden","true");
  }
 });
});
const pageHeader=[...body.children].find(el=>el.tagName==="HEADER");
if(pageHeader)pageHeader.classList.add("frs-page-topbar");

const backdrop=document.createElement("div");
backdrop.className="frs-menu-backdrop";
backdrop.setAttribute("aria-hidden","true");

const drawer=document.createElement("aside");
drawer.id="frs-navigation-drawer";
drawer.className="frs-navigation-drawer";
drawer.setAttribute("role","dialog");
drawer.setAttribute("aria-modal","true");
drawer.setAttribute("aria-label","Menu da FRS");
drawer.setAttribute("aria-hidden","true");
drawer.inert=true;
drawer.innerHTML=
 '<div class="frs-drawer-head">'+
   '<div class="frs-drawer-brand">'+
     '<span class="frs-drawer-logo">FRS</span>'+
     '<span><b>FRS OFFICIAL</b><small>COMUNIDADE DA FEDERAÇÃO</small></span>'+
   '</div>'+
   '<button class="frs-drawer-close" type="button" aria-label="Fechar menu">×</button>'+
 '</div>'+
 '<div class="frs-drawer-caption">CANAIS DA FEDERAÇÃO</div>'+
 '<nav class="frs-drawer-channels" aria-label="Canais principais"></nav>'+
 '<div class="frs-drawer-foot">FRS OFFICIAL · FEDERAÇÃO DE RAGDOLL SOCCER</div>';

const nav=drawer.querySelector(".frs-drawer-channels");
const current=location.pathname.replace(/\/$/,"")||"/";
channels.forEach(([path,name])=>{
 const link=document.createElement("a");
 link.className="frs-drawer-channel";
 link.href=path;
 link.innerHTML='<span class="frs-drawer-hash">#</span><span class="frs-drawer-name"></span>';
 link.querySelector(".frs-drawer-name").textContent=name;
 if(path===current||(path!=="/"&&current.startsWith(path+"/"))||(path==="/minha-carta"&&current.startsWith("/jogador/")))link.setAttribute("aria-current","page");
 nav.appendChild(link);
});

const toggle=document.createElement("button");
toggle.className="frs-menu-toggle";
toggle.type="button";
toggle.setAttribute("aria-label","Abrir menu");
toggle.setAttribute("aria-controls",drawer.id);
toggle.setAttribute("aria-expanded","false");
toggle.innerHTML='<span></span><span></span><span></span>';

const closeButton=drawer.querySelector(".frs-drawer-close");
function closeMenu(){
 body.classList.remove("frs-menu-open");
 drawer.setAttribute("aria-hidden","true");
 drawer.inert=true;
 toggle.setAttribute("aria-expanded","false");
 toggle.setAttribute("aria-label","Abrir menu");
 toggle.focus();
}
function openMenu(){
 body.classList.add("frs-menu-open");
 drawer.setAttribute("aria-hidden","false");
 drawer.inert=false;
 toggle.setAttribute("aria-expanded","true");
 toggle.setAttribute("aria-label","Fechar menu");
 closeButton.focus();
}
toggle.addEventListener("click",()=>body.classList.contains("frs-menu-open")?closeMenu():openMenu());
backdrop.addEventListener("click",closeMenu);
closeButton.addEventListener("click",closeMenu);
drawer.querySelectorAll("a").forEach(link=>link.addEventListener("click",closeMenu));
document.addEventListener("keydown",event=>{if(event.key==="Escape"&&body.classList.contains("frs-menu-open"))closeMenu()});
body.append(backdrop,drawer,toggle);
})();