'use strict';
// An action [i,j,d] anchors the flip on factor d. Reduction also stores
// which remaining factor to add. Slots are stable until a term is removed.
class Limit extends Error {}
class Meter {
  constructor(cap=Infinity) { this.cap=cap; this.total=0; this.counts={}; }
  pay(key,n=1) {
    if(this.total+n>this.cap) throw new Limit();
    this.total+=n; this.counts[key]=(this.counts[key]||0)+n;
  }
}
function rng(seed) {
  let state=seed>>>0;
  return n=>{state=(Math.imul(state,1664525)+1013904223)>>>0;return Math.floor(state*n/4294967296);};
}
function school([a,b,c]) {
  const s=[];
  for(let i=0;i<a;i++)for(let j=0;j<b;j++)for(let k=0;k<c;k++)
    s.push([1<<(i*b+j),1<<(j*c+k),1<<(i*c+k)]);
  return s;
}
function index(s,m) {
  const maps=[new Map(),new Map(),new Map()];
  s.forEach((t,i)=>t.forEach((v,d)=>{
    m.pay('index',2);
    const bucket=maps[d].get(v);
    if(bucket)bucket.push(i);else maps[d].set(v,[i]);
  }));
  return maps;
}
function bucket(ix,d,v,m) {m.pay('index');return ix[d].get(v)||[];}
function legal(s,ix,m) {
  const flips=[], reductions=[];
  for(let d=0;d<3;d++){
    const u=(d+1)%3,v=(d+2)%3;
    for(const ids of ix[d].values())for(let x=0;x<ids.length;x++)for(let y=x+1;y<ids.length;y++){
      const i=ids[x],j=ids[y];m.pay('candidate');m.pay('factorCompare',2);
      const eu=s[i][u]===s[j][u],ev=s[i][v]===s[j][v];
      if(eu||ev) {
        // The same reducible pair can occur in multiple buckets. Use the first shared axis.
        let first=true;
        for(let h=0;h<d;h++){m.pay('factorCompare');if(s[i][h]===s[j][h])first=false;}
        if(first)reductions.push([i,j,d,eu?v:u]);
      } else flips.push([i,j,d],[j,i,d]);
    }
  }
  return {flips,reductions};
}
function apply(s,op,m) {
  const [i,j,d,z]=op,u=(d+1)%3,v=(d+2)%3;
  if(i===j || !s[i] || !s[j])throw Error('bad term slots');
  m.pay('factorCompare');
  if(s[i][d]!==s[j][d])throw Error('illegal shared factor');
  const out=s.slice(),p=s[i].slice(),q=s[j].slice();
  if(z!==undefined){
    m.pay('factorCompare');
    if(![u,v].includes(z)||p[3-d-z]!==q[3-d-z])throw Error('illegal reduction');
    m.pay('xor');p[z]^=q[z];out[i]=p;out.splice(j,1);
    if(!p[z])out.splice(out.indexOf(p),1);
  }else{
    m.pay('xor',2);p[u]^=q[u];q[v]^=p[v];
    if(!p[u]||!q[v])throw Error('degenerate neutral flip');
    out[i]=p;out[j]=q;
  }
  return out;
}
// Return the full coefficient vector, independently of any flip identities.
function coefficients(s,dims,m) {
  const [p,q,r]=dims, out=new Uint8Array(p*q*r);
  for(const t of s){
    if(t.some((v,d)=>!Number.isInteger(v)||v<=0||v>=2**dims[d]))throw Error('bad vector');
    for(let i=0;i<p;i++)for(let j=0;j<q;j++)for(let k=0;k<r;k++){
      if(m)m.pay('verify');
      out[(i*q+j)*r+k]^=((t[0]>>i)&(t[1]>>j)&(t[2]>>k)&1);
    }
  }
  return out;
}
function audit(s,shape) {
  const [a,b,c]=shape,dim=[a*b,b*c,a*c],vec=coefficients(s,dim);
  for(let x=0;x<dim[0];x++)for(let y=0;y<dim[1];y++)for(let z=0;z<dim[2];z++){
    const expected=+(x%b===Math.floor(y/c) && Math.floor(x/b)===Math.floor(z/c) && y%c===z%c);
    if(vec[(x*dim[1]+y)*dim[2]+z]!==expected)throw Error('wrong multiplication tensor');
  }
  return vec.length;
}
function cleanBlock(s,shape) {
  const [a,b,c]=shape, keys=new Set(s.map(t=>t.join(',')));
  function pairs(n){return Array.from({length:n},(_,j)=>Array.from({length:j},(_,i)=>[i,j])).flat();}
  for(const rows of pairs(a))for(const inner of pairs(b))for(const cols of pairs(c)){
    let intact=true;
    for(const i of rows)for(const j of inner)for(const k of cols)
      if(!keys.has([1<<(i*b+j),1<<(j*c+k),1<<(i*c+k)].join(',')))intact=false;
    if(intact)return true;
  }
  return false;
}
function start(shape,random,nine,m,filter) {
  for(let attempt=0;attempt<100;attempt++){
    let s=school(shape);
    if(nine){
      const i=random(s.length),p=s[i].slice(),q=s[i].slice(),d=random(3);
      let h;do{h=1+random(15);m.pay('factorCompare');}while(h===p[d]);
      m.pay('xor');p[d]^=h;q[d]=h;s[i]=p;s.push(q);
    }
    const steps=24+random(33);
    for(let j=0;j<steps;j++){
      const {flips}=legal(s,index(s,m),m);
      if(!flips.length)break;
      s=apply(s,flips[random(flips.length)],m);
    }
    if(!filter||!cleanBlock(s,shape))return s;
  }
  throw Error('scramble rejection exhausted');
}
// Only the two edited rows can create a reducible pair in a blocked state.
function exposes(s,ix,op,m){
  const after=apply(s,op,m),[i,j]=op;
  for(const pos of [i,j])for(let d=0;d<3;d++){
    const row=after[pos],u=(d+1)%3,v=(d+2)%3;
    for(const k of bucket(ix,d,row[d],m)){
      if(k===i||k===j)continue;
      m.pay('factorCompare',2);
      if(s[k][u]===row[u]||s[k][v]===row[v])return true;
    }
  }
  return false; // the edited pair still shares exactly the anchor
}
function choose(s,ix,flips,policy,random,m) {
  if(policy==='random')return flips[random(flips.length)];
  const best=[];let score=-Infinity;
  for(const op of flips){
    m.pay('candidate');
    let val=0;
    if(policy==='greedy'){
      const [i,j,d]=op,u=(d+1)%3,v=(d+2)%3;
      for(const [pos,other,axis] of [[i,j,u],[j,i,v]]){
        const old=s[pos][axis];m.pay('xor');
        val+=bucket(ix,axis,old^s[other][axis],m).length-bucket(ix,axis,old,m).length+1;
      }
    }else val=+exposes(s,ix,op,m);
    if(val>score){score=val;best.length=0;}
    if(val===score)best.push(op);
  }
  return best[random(best.length)];
}
module.exports={Limit,Meter,rng,school,index,bucket,legal,apply,audit,coefficients,cleanBlock,start,choose,exposes};
