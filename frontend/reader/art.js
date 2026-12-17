// Original landscape prints. A fixed sequence keeps the illustration stable on resize.
export function scene(i) {
  const [sky, sun, far, mid, near, ink] = [
    ["#e1ece4","#e9ae59","#aecbc0","#699f93","#337569","#134c46"],
    ["#fbedd7","#d87a4c","#ebc493","#d9986a","#a75c43","#733f34"],
    ["#172c47","#f5d391","#526986","#405472","#2b415f","#0d213b"]
  ][i];
  let seed = 272+i;
  const rand = () => (seed=seed*16807%2147483647)/2147483647;
  const repeat = (n, fn) => Array.from({length:n}, (_,k)=>fn(k)).join("");
  const ridge = (y,h,phase) => repeat(161,k => {
    const x=k*5;
    return (k?"L":"M")+x+" "+(y+h*(Math.sin(x/83+phase)+.47*Math.sin(x/34+phase)+.12*rand())+90*Math.max(0,1-x/320));
  })+"V340H0Z";
  const pine = (x,y,h) => '<use href="#fir" transform="translate('+x+' '+y+') scale('+h/100+')"/>';
  const skyArt = i===2 ? repeat(115,()=>'<circle cx="'+rand()*800+'" cy="'+rand()*210+'" r="'+(.3+rand())+'" fill="white"/>')+
    '<ellipse cx="465" cy="112" rx="143" ry="17" transform="rotate(-23 465 112)" stroke="#ffe9bc" stroke-width="4" fill="none"/>' :
    '<path d="M285 89q9 -2 15 5q6 -11 19 -12M327 67q8 0 12 4q5 -8 13 -9M351 98q5 0 9 3q4 -7 11 -8" fill="none" stroke="'+ink+'" stroke-width="2"/>';
  return `<svg viewBox="0 0 800 320" preserveAspectRatio="xMaxYMid slice" aria-hidden="true">
    <defs><path id="fir" d="M0 0L-2 -15H-23L-10 -36L-19 -33L-8 -55L-14 -52L-4 -78L-8 -75L0 -100L9 -72L5 -76L15 -50L9 -54L20 -31L11 -35L24 -14L2 -15L2 0Z"/>
    <filter id="grain"><feTurbulence baseFrequency=".65" numOctaves="3" stitchTiles="stitch"/></filter>
    <linearGradient id="fade"><stop stop-color="${sky}"/><stop offset=".34" stop-color="${sky}" stop-opacity="0"/></linearGradient></defs>
    <rect width="800" height="320" fill="${sky}"/>
    <circle cx="465" cy="112" r="69" fill="${sun}"/>${skyArt}
    <path d="${ridge(155,39,2+i)}" fill="${far}"/><path d="${ridge(194,27,4+i)}" fill="${mid}"/>
    <path d="M0 222 H800V320H0Z" fill="${far}"/>
    <g fill="${sky}" opacity=".68">${repeat(85,()=>'<rect x="'+rand()*800+'" y="'+(223+rand()*95)+'" width="'+(8+rand()*76)+'" height="1.4"/>')}</g>
    <g fill="${near}"><path d="M0 186 Q180 174 258 215T397 245H0ZM800 122Q704 135 648 180T494 233H800Z"/>
    ${repeat(90,()=>{const x=535+rand()*265;return pine(x,235-(x-535)*.4,10+rand()*60)})}</g>
    <g fill="${ink}"><path d="M800 219Q710 212 645 260T415 320H800ZM0 215Q194 230 345 320H0Z"/>
    ${repeat(26,()=>{const x=610+rand()*190;return pine(x,310-(x-610)*.36,28+rand()*(x-530)*.65)})}
    ${repeat(17,()=>pine(95+rand()*152,290,20+rand()*95))}</g>
    ${i===2?'<path d="M362 290L379 226L380 290ZM382 289L385 239L412 289Z" fill="#e5bb80"/>':
    '<path d="M419 251v-54l-36 54Z" fill="#fff9e9"/><path d="M423 251v-39l17 39Z" fill="'+sun+'"/>'}
    <path d="${i===2?'M354 292h67l-10 6h-50Z':'M379 254h67l-10 6h-50Z'}" fill="${ink}"/>
    <rect width="800" height="320" filter="url(#grain)" opacity=".12"/><rect width="800" height="320" fill="url(#fade)"/></svg>`;
}
