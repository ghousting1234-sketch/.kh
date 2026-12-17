self.addEventListener("install",event=>{event.waitUntil(self.skipWaiting())});
self.addEventListener("activate",event=>{event.waitUntil(self.clients.claim())});
self.addEventListener("push",event=>{
 let payload={};
 try{payload=event.data?event.data.json():{}}catch{}
 event.waitUntil((async()=>{
  const windows=await self.clients.matchAll({type:"window",includeUncontrolled:true});
  const chatIsVisible=windows.some(client=>{
   try{return new URL(client.url).pathname==="/comunidade"&&client.visibilityState==="visible"}catch{return false}
  });
  if(chatIsVisible){
   for(const client of windows){
    try{if(new URL(client.url).pathname==="/comunidade")client.postMessage({type:"FRS_COMMUNITY_PUSH",payload})}catch{}
   }
   return;
  }
  await self.registration.showNotification(payload.title||"FRS · #geral",{
   body:payload.body||"Há uma nova mensagem no Chat Geral.",
   tag:"frs-community-"+String(payload.message_id||"new"),
   renotify:false,
   data:{url:payload.url||"/comunidade"}
  });
 })());
});
self.addEventListener("notificationclick",event=>{
 event.notification.close();
 const target=event.notification.data&&event.notification.data.url||"/comunidade";
 event.waitUntil((async()=>{
  const windows=await self.clients.matchAll({type:"window",includeUncontrolled:true});
  for(const client of windows){
   try{
    const url=new URL(client.url);
    if(url.origin===self.location.origin){
     await client.focus();
     if(url.pathname!==target&&client.navigate)await client.navigate(target);
     return;
    }
   }catch{}
  }
  if(self.clients.openWindow)await self.clients.openWindow(target);
 })());
});
