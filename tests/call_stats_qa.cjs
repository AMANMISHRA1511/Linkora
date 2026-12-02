const assert=require('node:assert/strict'),{summarize}=require('../static/call_stats.js');
const report=rows=>new Map(rows.map(x=>[x.id,x]));
const empty=summarize(report([]));for(const k of ['uploadKbps','downloadKbps','rttMs','jitterMs','videoFps','lossPercent','route'])assert.equal(empty[k],null);
const base=[{id:'in',type:'inbound-rtp',kind:'audio',bytesReceived:1000,timestamp:1000,packetsReceived:90,packetsLost:10,jitter:0.008},{id:'out',type:'outbound-rtp',bytesSent:2000,timestamp:1000},{id:'video',type:'inbound-rtp',kind:'video',framesPerSecond:24},{id:'t',type:'transport',selectedCandidatePairId:'pair'},{id:'pair',type:'candidate-pair',currentRoundTripTime:0.032,localCandidateId:'l',remoteCandidateId:'r'},{id:'l',type:'local-candidate',candidateType:'host'},{id:'r',type:'remote-candidate',candidateType:'relay'}];
const a=summarize(report(base));assert.equal(a.downloadKbps,null);assert.equal(a.lossPercent,10);assert.equal(a.jitterMs,8);assert.equal(a.rttMs,32);assert.equal(a.videoFps,24);assert.equal(a.route,'host / relay');
const b=summarize(report(base.map(x=>({...x,timestamp:2000,bytesReceived:x.id==='in'?11000:undefined,bytesSent:x.id==='out'?22000:undefined}))),a.samples);assert.equal(b.downloadKbps,80);assert.equal(b.uploadKbps,160);
const reset=summarize(report([{id:'in',type:'inbound-rtp',bytesReceived:0,timestamp:3000}]),b.samples);assert.equal(reset.downloadKbps,null);
console.log('PASS: call statistics arithmetic with labeled WebRTC report fixtures; unknown/reset values not fabricated');
