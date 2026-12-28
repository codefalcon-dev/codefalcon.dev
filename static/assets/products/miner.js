'use strict';
const coins={fjar:{solo:8758,tides:8858,surge:9058},bc3:{solo:8757,tides:8857,surge:9057}};
const hints={
 solo:'The block finder receives the reward minus the pool fee.',
 tides:'Rewards follow accepted work in a rolling window.',
 surge:'Round rewards combine finder and work prizes with a shared portion.'
};
const byId=id=>document.getElementById(id);
let coin='fjar',mode='solo';
function update(){
 if(coin==='bc3' && mode.startsWith('falconlink'))mode='solo';
 const gateway=mode.startsWith('falconlink'),symbol=coin.toUpperCase();
 for(const button of document.querySelectorAll('[data-coin]'))button.setAttribute('aria-pressed',button.dataset.coin===coin);
 for(const button of document.querySelectorAll('[data-mode]')){
  button.hidden=coin==='bc3' && button.dataset.mode.startsWith('falconlink');
  button.setAttribute('aria-pressed',button.dataset.mode===mode);
 }
 byId('help').textContent=gateway?'Choose FalconLink '+(mode==='falconlink'?'TIDES':'Surge')+' in your gateway. Use its actual LAN IP and local port below.':hints[mode];
 byId('endpoint').textContent='stratum+tcp://'+(gateway?'YOUR_GATEWAY_IP:3333':'stratum.codefalcon.dev:'+coins[coin][mode]);
 byId('worker').textContent='YOUR_'+symbol+'_ADDRESS.rig01';
 byId('dashboard').href='https://pool.codefalcon.dev/?coin='+coin+'&mode='+mode+'#dashboard';
 byId('dashboard').textContent='Open '+symbol+' dashboard →';
 for(const button of document.querySelectorAll('[data-copy]'))button.textContent='Copy';
}
for(const button of document.querySelectorAll('[data-coin]'))button.onclick=()=>{coin=button.dataset.coin;update()};
for(const button of document.querySelectorAll('[data-mode]'))button.onclick=()=>{mode=button.dataset.mode;update()};
for(const button of document.querySelectorAll('[data-copy]')){
 const field=byId(button.dataset.copy);
 button.setAttribute('aria-label','Copy '+field.previousElementSibling.textContent);
 button.onclick=async()=>{
  const value=field.textContent;
  try{
   await navigator.clipboard.writeText(value);
   if(value===field.textContent)button.textContent='Copied';
  }catch{
   const range=document.createRange();
   range.selectNodeContents(field);
   getSelection().removeAllRanges();
   getSelection().addRange(range);
   button.textContent='Selected';
  }
 };
}
update();
