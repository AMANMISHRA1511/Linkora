/* Derive only values actually reported by WebRTC getStats(). */
(function(root){
'use strict';
const number=x=>typeof x==='number'&&Number.isFinite(x);
function summarize(report,previous={}){
 const rows=Array.from(report.values()),byId=new Map(rows.map(x=>[x.id,x]));
 const samples={},bitrates={inbound:0,outbound:0},known={inbound:false,outbound:false};
 let received=0,lost=0,packetSamples=0,jitter=null,rtt=null,fps=null,route=null;
 for(const row of rows){
  if(row.type==='transport'&&row.selectedCandidatePairId){const pair=byId.get(row.selectedCandidatePairId);if(pair){if(number(pair.currentRoundTripTime)&&pair.currentRoundTripTime>=0)rtt=pair.currentRoundTripTime*1000;const local=byId.get(pair.localCandidateId),remote=byId.get(pair.remoteCandidateId);if(local&&remote)route=[local.candidateType,remote.candidateType].map(x=>['host','srflx','prflx','relay'].includes(x)?x:'unknown').join(' / ');}}
  if(row.type!=='inbound-rtp'&&row.type!=='outbound-rtp')continue;
  const dir=row.type==='inbound-rtp'?'inbound':'outbound',bytes=dir==='inbound'?row.bytesReceived:row.bytesSent,old=previous[row.id];
  if(number(bytes)&&number(row.timestamp)){samples[row.id]={bytes,timestamp:row.timestamp};if(old&&bytes>=old.bytes&&row.timestamp>old.timestamp){bitrates[dir]+=(bytes-old.bytes)*8/(row.timestamp-old.timestamp);known[dir]=true;}}
  if(dir==='inbound'){
   if(number(row.packetsLost)&&number(row.packetsReceived)&&row.packetsReceived>=0){lost+=Math.max(0,row.packetsLost);received+=row.packetsReceived;packetSamples++;}
   if(row.kind==='audio'&&number(row.jitter)&&row.jitter>=0)jitter=Math.max(jitter??0,row.jitter*1000);
   if(row.kind==='video'&&number(row.framesPerSecond)&&row.framesPerSecond>=0)fps=Math.max(fps??0,row.framesPerSecond);
  }
 }
 return {samples,downloadKbps:known.inbound?bitrates.inbound:null,uploadKbps:known.outbound?bitrates.outbound:null,lossPercent:packetSamples&&received+lost>0?100*lost/(received+lost):null,jitterMs:jitter,rttMs:rtt,videoFps:fps,route};
}
const out={summarize};if(typeof module!=='undefined'&&module.exports)module.exports=out;else root.LinkoraCallStats=out;
})(globalThis);
