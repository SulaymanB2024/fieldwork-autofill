'use strict';
const shapes={
 layers:'<path d="m2 7 10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5"/>',
 scan:'<path d="M3 8V5a2 2 0 0 1 2-2h3m8 0h3a2 2 0 0 1 2 2v3m0 8v3a2 2 0 0 1-2 2h-3m-8 0H5a2 2 0 0 1-2-2v-3M2 12h20"/><rect x="7" y="7" width="10" height="10" rx="1.5" opacity=".55"/>',
 branch:'<circle cx="6" cy="5" r="3"/><circle cx="18" cy="5" r="3"/><circle cx="6" cy="19" r="3"/><path d="M6 8v8m12-8c0 6-12 2-12 8"/>',
 pen:'<path d="M15 5l4 4M4 16 17 3a2.8 2.8 0 0 1 4 4L8 20l-5 1zM13 21h8"/>',
 shield:'<path d="M12 2c3 2 6 3 9 3v6c0 5-3 9-9 11-6-2-9-6-9-11V5c3 0 6-1 9-3zm-4 9 3 3 5-5"/>',
 undo:'<path d="M3 4v6h6M3 10a9 9 0 1 1 2 8"/>',
 chart:'<path d="M3 3v18h18M8 16v-5m5 5V5m5 11V8"/>',
 download:'<path d="M12 3v12m-5-5 5 5 5-5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/>',
 prev:'<path d="m15 6-6 6 6 6"/>',next:'<path d="m9 6 6 6-6 6"/>',down:'<path d="m6 9 6 6 6-6"/>',
 play:'<path d="m7 4 13 8-13 8z" fill="currentColor" stroke="none"/>',pause:'<path d="M8 5v14m8-14v14" stroke-width="4"/>',
 close:'<path d="m6 6 12 12M6 18 18 6"/>',search:'<circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/>',
 book:'<path d="M6 3h14v18H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zm-2 16a2 2 0 0 1 2-2h14M9 3v7l2-1.5 2 1.5V3"/>',
 chip:'<rect x="5" y="5" width="14" height="14" rx="2"/><path d="M9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3M9 9h6v6H9z"/>',
 panel:'<rect x="2" y="4" width="20" height="16" rx="2"/><path d="M2 9h20M15 9v11M6 6.5h.01m3 0h.01"/>',
 code:'<path d="m7 7-5 5 5 5m10-10 5 5-5 5m-3-13-4 16"/>',
 box:'<path d="m3 7 9-5 9 5v10l-9 5-9-5zm0 0 9 5 9-5m-9 5v10m-4-17L16 9"/>',
 check:'<path d="m5 12 4 4L19 6"/>',star:'<path d="m12 2 3 6.5 7 1-5 5 1.2 7L12 18l-6.2 3.5L7 14.5l-5-5 7-1z"/>',
 info:'<circle cx="12" cy="12" r="9"/><path d="M12 16v-5m0-3v-.1"/>',
 expand:'<path d="M3 9V3h6m6 0h6v6M3 15v6h6m6 0h6v-6"/>',
 git:'<path fill="currentColor" stroke="none" d="M12 1.5C6.16 1.5 1.5 6.18 1.5 12a10.5 10.5 0 0 0 7.18 9.98c.53.1.73-.23.73-.5v-1.94c-2.92.63-3.54-1.25-3.54-1.25-.47-1.21-1.16-1.53-1.16-1.53-.95-.65.07-.64.07-.64 1.05.07 1.61 1.08 1.61 1.08.94 1.6 2.46 1.14 3.06.87.1-.68.37-1.14.67-1.4-2.33-.26-4.78-1.16-4.78-5.19 0-1.15.41-2.09 1.08-2.82-.11-.27-.47-1.34.11-2.79 0 0 .88-.28 2.89 1.08a10.03 10.03 0 0 1 5.26 0c2.01-1.36 2.89-1.08 2.89-1.08.58 1.45.22 2.52.11 2.79.67.73 1.08 1.67 1.08 2.82 0 4.04-2.46 4.92-4.8 5.18.38.33.71.96.71 1.94v2.88c0 .28.19.61.73.5A10.5 10.5 0 0 0 22.5 12c0-5.82-4.67-10.5-10.5-10.5Z"/>'
};
function icon(name,size=18){return '<svg class="ic" aria-hidden="true" width="'+size+'" height="'+size+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">'+shapes[name]+'</svg>'}
function drawMap(){
 const plane='M-161 -5 L-14 -68 Q0 -74 14 -68 L161 -5 Q173 0 161 5 L14 68 Q0 74 -14 68 L-161 5 Q-173 0 -161 -5Z';
 const side='M-167 0V12Q-167 15 -161 18L-14 81Q0 87 14 81L161 18Q167 15 167 12V0L0 63Z';
 let s=`<svg class="engine" viewBox="0 0 720 530" fill="none" aria-hidden="true"><defs>
  <linearGradient id="body" x1="0%" y1="8%" x2="14%" y2="100%"><stop stop-color="#202937"/><stop offset=".66" stop-color="#223040"/><stop offset="1" stop-color="#354354"/></linearGradient>
  <linearGradient id="rim"><stop stop-color="#273746"/><stop offset=".47" stop-color="#151f2d"/><stop offset=".5" stop-color="#3c4a5c"/><stop offset=".54" stop-color="#243242"/><stop offset="1" stop-color="#16202e"/></linearGradient>
  <linearGradient id="on" x1="0%" y1="0%" x2="80%" y2="100%"><stop stop-color="#0f4849"/><stop offset=".55" stop-color="#11786d"/><stop offset="1" stop-color="#27b79b"/></linearGradient>
  <linearGradient id="edge"><stop stop-color="#41eed0"/><stop offset=".1" stop-color="#168475"/><stop offset=".46" stop-color="#136d5f"/><stop offset=".5" stop-color="#7df8da"/><stop offset=".55" stop-color="#1ba487"/><stop offset="1" stop-color="#0c625a"/></linearGradient>
  <filter id="glow" x="-70%" y="-70%" width="240%" height="240%"><feGaussianBlur stdDeviation="12"/></filter>
  <pattern id="mesh" width="30" height="13" patternUnits="userSpaceOnUse"><path d="M0 0L30 13M0 13L30 0" stroke="#b9e0e8" stroke-width=".55" opacity=".33"/></pattern>
  <g id="trace" stroke="currentColor" stroke-width="1.15"><path d="m-130 4 50 21 24 -10 21 9M-120 15l41 18 23-10 18 8M-79 40l24-10 36 16M-30 55l15-6 12 5M-150 0l48 20 17-7M-30 35l29 13"/><g fill="currentColor" stroke="none"><circle cx="-35" cy="24" r="2.5"/><circle cx="-38" cy="31" r="2"/><circle cx="-19" cy="46" r="2.5"/><circle cx="-3" cy="54" r="2"/><circle cx="-85" cy="13" r="2.3"/></g></g>
  <g id="deck"><path d="${side}" class="edge"/><path d="${plane}" class="plate"/><path d="${plane}" fill="url(#mesh)" opacity=".5"/><path d="${plane}" transform="scale(.937)" stroke="currentColor" opacity=".68"/><use href="#trace"/><use href="#trace" transform="scale(-1 1)"/><g fill="currentColor"><path d="M-150 -1l6 -2 6 2-6 3zm288 0 6-2 6 2-6 3zM0 60l6 2-6 3-6-3z"/><path d="M-110 31l16 7v3l-16-7z" opacity=".8"/></g></g>
  </defs>
  <g stroke="#5b7786" opacity=".36" stroke-width=".95" stroke-dasharray="4 5"><path d="M193 115V414M527 115V414M360 52V490"/><path d="M162 420l198 86 198-86M162 417v-8m396 8v-8"/></g>
  <path d="${plane}" fill="#02050a" filter="url(#glow)" transform="translate(360 433)"/>
  <g stroke="#70808d" opacity=".55">${[[28,84],[692,84],[28,481],[692,481]].map(([x,y])=>`<path d="M${x-4} ${y}h8m-4 -4v8"/>`).join('')}</g>`;
 for(let i=5;i>=0;i--){
   const y=117+i*58;
   s+=`<g class="slab slab${i}" transform="translate(360 ${y})" data-stage="${i}">
   <path d="${plane}" transform="translate(0,14)" fill="#03080f" filter="url(#glow)" opacity=".86"/>
   <path class="light" d="${plane}" filter="url(#glow)" fill="#18e9ba"/>
   <use href="#deck"/>
   <g class="ports" fill="currentColor" transform="matrix(1 -.43 0 1 105 32)"><rect width="9" height="3" rx="1"/><rect x="13" width="5" height="3" rx="1"/><rect x="22" width="5" height="3" rx="1"/></g>
   ${i===0?`<g class="formart" transform="matrix(.96 .416 -1 .425 -1 -3)" stroke="currentColor" stroke-width="2.5">
   <rect x="-53" y="-49" width="106" height="98" rx="9" fill="#0c282e" fill-opacity=".7"/>
   <path d="M-53 -29H53"/><g fill="currentColor" stroke="none"><circle cx="-41" cy="-39" r="3"/><circle cx="-31" cy="-39" r="3"/><circle cx="-21" cy="-39" r="3"/></g>
   <g stroke-width="2.1"><rect x="-40" y="-15" width="13" height="13" rx="2"/><rect x="-40" y="7" width="13" height="13" rx="2"/>
   <path d="M-17 -8H37M-17 14H23M-38 -10l5 5 8-12"/><rect x="-40" y="29" width="76" height="7" rx="3.5" fill="currentColor" opacity=".76"/></g></g>`:''}</g>`
 }
 for(let i=0;i<6;i++){
   const y=117+i*58, v=i%2;
   s+=`<g class="lead lead${i}" stroke="currentColor" transform="translate(${v?720:0} ${y}) scale(${v?-1:1} 1)"><path d="M146 0H193" stroke-width="1.35"/><circle cx="193" r="4" fill="currentColor"/><circle cx="193" r="8" opacity=".32"/></g>`;
 }
 return s+'</svg>';
}
