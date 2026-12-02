/* Pure network recovery helpers; actual ICE/media negotiation is browser-dependent. */
(function(root){
  'use strict';
  function shouldRestart({online,stable,busy,connected,force,elapsed}){
    return !!(online&&stable&&!busy&&(force||!connected)&&elapsed>=5000);
  }
  function quality(mode){
    return {low:{maxBitrate:180000,maxFramerate:10,scaleResolutionDownBy:3},normal:{maxBitrate:1000000,maxFramerate:24,scaleResolutionDownBy:1},high:{maxBitrate:2500000,maxFramerate:30,scaleResolutionDownBy:1}}[mode]||null;
  }
  const out={shouldRestart,quality};if(typeof module!=='undefined'&&module.exports)module.exports=out;else root.LinkoraRecovery=out;
})(globalThis);
