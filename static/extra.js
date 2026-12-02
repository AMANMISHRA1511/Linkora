'use strict';
let extraRoom=null, extraRequest=0;
async function extraGameDialog(){
  const room=state.room;if(!room)return;
  extraRoom=room;openDialog('Linkora Play · More games','<p class="muted">Play with a participant while your call continues. Games use the server connection.</p><div id="extra-game"></div>');await refreshExtraGame(room);
}
async function refreshExtraGame(room){
  const seq=++extraRequest;const g=await api(`/rooms/${room}/play`);const area=$('#extra-game');if(!area||!$('#dialog').open||extraRoom!==room||seq!==extraRequest)return;
  area.replaceChildren();const players=state.rooms.find(r=>r.id===room)?.members||[];const name=id=>players.find(p=>p.id===id)?.display||'Participant';
  const start=()=>{const sel=el('select');for(const p of players.filter(p=>p.id!==state.me.id)){const o=el('option','',p.display);o.value=p.id;sel.append(o);}area.append(sel);for(const [kind,label] of [['connect4','Connect Four'],['rps','Rock paper scissors']]){const b=btn(label,'primary',async()=>{await api(`/rooms/${room}/play`,'POST',{kind,opponent:sel.value});await refreshExtraGame(room);});b.disabled=!sel.value;area.append(b);}};
  if(!g){start();return;}const mine=g.players.includes(state.me.id);const status=g.winner?g.winner==='draw'?'Draw':`${name(g.winner)} wins`:g.kind==='connect4'?`${name(g.turn)}'s turn`:`${g.played.length}/2 players have chosen`;
  area.append(el('h3','',g.kind==='connect4'?'Connect Four':'Rock paper scissors'),el('p','',status),el('p','muted',g.players.map(name).join(' vs ')+(mine?'':' · Spectating')));
  const move=async value=>{try{await api(`/rooms/${room}/play/move`,'POST',{move:String(value),revision:g.revision});}finally{await refreshExtraGame(room);}};
  if(g.kind==='connect4'){
    const board=el('div','connect-four');for(let i=0;i<7;i++){const b=btn('↓','secondary',()=>move(i));b.disabled=!mine||g.turn!==state.me.id||!!g.winner||g.board[i]!=='.';b.setAttribute('aria-label','Drop in column '+(i+1));board.append(b);}for(const v of g.board){const cell=el('span','connect-cell '+(v==='X'?'red':v==='O'?'yellow':''),v==='.'?'':v);cell.setAttribute('aria-label',v==='.'?'Empty':v);board.append(cell);}area.append(board);
  }else{if(g.revealed){for(const [id,choice] of Object.entries(g.revealed))area.append(el('p','',`${name(id)}: ${choice}`));}else if(g.myChoice)area.append(el('p','','Your choice: '+g.myChoice));else if(mine&&!g.winner)for(const value of ['rock','paper','scissors'])area.append(btn(value,'primary',()=>move(value)));}
  if(g.winner)start();else if(mine)area.append(btn('Forfeit','danger',async()=>{await api(`/rooms/${room}/play/forfeit`,'POST');await refreshExtraGame(room);}));
}
const oldExtraHandle=handleEvent;handleEvent=async function(e){if(e.type==='extra_game_changed'){if(extraRoom===e.room_id&&$('#extra-game')&&$('#dialog').open)await refreshExtraGame(e.room_id);return;}await oldExtraHandle(e);};
async function securityDialog(){
 const d=openDialog('Account security','<p class="muted">Manage active sessions. Revoking a session signs that browser/device out.</p>');
 for(const item of await api('/security/sessions')){const row=el('div','file-row');row.append(el('span','',item.current?'This device':'Other session'),el('small','muted','Expires '+new Date(item.expires*1000).toLocaleString()));if(!item.current)row.append(btn('Revoke','danger',async()=>{await api('/security/sessions/'+item.id,'DELETE');await securityDialog();}));d.append(row);}
 const form=el('form');form.innerHTML='<h3>Change password</h3><p class="muted">Other sessions will be revoked.</p><label>Current password<input id="current-password" type="password" autocomplete="current-password" required></label><label>New password<input id="new-password" type="password" autocomplete="new-password" minlength="10" maxlength="128" required></label><label>Authenticator code (if enabled)<input id="password-otp" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" autocomplete="one-time-code"></label><button class="primary">Change password</button>';form.onsubmit=safe(async e=>{e.preventDefault();await api('/security/password','POST',{current:$('#current-password').value,new:$('#new-password').value,...($('#password-otp').value?{otp:$('#password-otp').value}:{})});form.reset();toast('Password changed; other sessions revoked.');await securityDialog();});d.append(form);
}
const oldExtraProfile=profile;profile=function(){oldExtraProfile();$('#content .panel').append(btn('Manage sessions and password','secondary',securityDialog));};
let qualityMode='normal';
async function setMediaQuality(mode){qualityMode=mode;const q=LinkoraRecovery.quality(mode);if(!q)return;for(const p of state.call?.peers.values()||[]){const sender=p.videoSender;if(!sender?.track)continue;try{const params=sender.getParameters();if(!params.encodings?.length)continue;Object.assign(params.encodings[0],q);await sender.setParameters(params);}catch(e){toast('Media quality change unavailable: '+e.message);}}}
const oldExtraAttach=attachLocal;attachLocal=function(p,initiator){oldExtraAttach(p,initiator);setMediaQuality(qualityMode).catch(()=>{});};
const oldExtraPeer=newPeer;newPeer=function(id){const p=oldExtraPeer(id);if(!p||p.recoveryInstalled)return p;p.recoveryInstalled=true;p.lastRecovery=0;let timer;const check=()=>{clearTimeout(timer);if(['failed','disconnected'].includes(p.pc.iceConnectionState))timer=setTimeout(()=>recoverLink(id,p,false),1500);};p.pc.addEventListener('iceconnectionstatechange',check);p.pc.addEventListener('connectionstatechange',check);return p;};
function recoverLink(id,p,force){if(!state.me||state.call?.peers.get(id)!==p)return;const pc=p.pc;if(!LinkoraRecovery.shouldRestart({online:state.online,stable:pc.signalingState==='stable',busy:p.offerBusy,connected:['connected','completed'].includes(pc.iceConnectionState),force,elapsed:Date.now()-(p.lastRecovery||0)}))return;p.lastRecovery=Date.now();if(state.me.id<id)restartPeer(id,p);else signalTo(id,{recover:true});}
const oldExtraSignal=handleSignal;handleSignal=async function(id,sig){if(sig?.recover===true){const p=state.call?.peers.get(id);if(p&&state.me.id<id)recoverLink(id,p,true);return;}await oldExtraSignal(id,sig);};
let recoveryTimer;function networkChanged(){clearTimeout(recoveryTimer);recoveryTimer=setTimeout(()=>{if(!state.call)return;for(const [id,p] of state.call.peers)recoverLink(id,p,true);},1200);}
navigator.connection?.addEventListener?.('change',networkChanged);window.addEventListener('online',networkChanged);
setInterval(()=>{if(state.call)for(const [id,p] of state.call.peers)if(['failed','disconnected'].includes(p.pc.iceConnectionState))recoverLink(id,p,false);},5000);
const oldExtraBind=bindChat;bindChat=function(r){oldExtraBind(r);$('.chat-controls').append(btn('More games','secondary',extraGameDialog));const actions=$('.call-actions');const q=el('select');q.setAttribute('aria-label','Video quality');for(const [v,label] of [['low','Low data'],['normal','Standard video'],['high','High quality']]){const o=el('option','',label);o.value=v;q.append(o);}q.value=qualityMode;q.onchange=safe(()=>setMediaQuality(q.value));actions.append(q,btn('Recover media','secondary',()=>{if(state.call)for(const [id,p] of state.call.peers)recoverLink(id,p,true);}));};
/* Permission-free receiving mode for a TV or another device with no camera. */
async function startViewer(){
 if(state.call)return;if(!state.online||!window.RTCPeerConnection||!window.isSecureContext)throw Error('Viewing requires a connected, secure WebRTC browser.');
 const room=state.room;if(!room)throw Error('Choose an approved room.');const local=new MediaStream();
 state.call={room,local,videoTrack:null,screen:null,peers:new Map(),recordAuthorized:false,rec:null,viewer:true};
 $('#call-panel').hidden=false;$('#video-grid').replaceChildren();for(const id of ['mic-toggle','cam-toggle','share-screen','record-call'])$('#'+id).disabled=true;
 $('#media-note').textContent='View-only participation. No camera, microphone or screen capture.';
 if(!wsSend({type:'call_join',room_id:room})){endCall();throw Error('Signaling disconnected');}updateCallStatus();
}
const oldViewerAttach=attachLocal;attachLocal=function(p,initiator){if(!state.call?.viewer){oldViewerAttach(p,initiator);return;}if(initiator){p.pc.addTransceiver('audio',{direction:'recvonly'});p.pc.addTransceiver('video',{direction:'recvonly'});}else for(const t of p.pc.getTransceivers())t.direction='recvonly';};
const oldViewerEnd=endCall;endCall=function(){oldViewerEnd();for(const id of ['mic-toggle','cam-toggle','share-screen','record-call'])if($('#'+id))$('#'+id).disabled=false;};
const oldViewerBind=bindChat;bindChat=function(r){oldViewerBind(r);$('.chat-controls').append(btn('Join view-only','secondary',startViewer));if(new URLSearchParams(location.search).get('tv')==='1'){for(const id of ['audio-call','video-call'])$('#'+id).hidden=true;document.body.classList.add('tv-mode');}};
