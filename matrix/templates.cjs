'use strict';
const {Meter,Limit,index,bucket,legal,apply,coefficients,start,rng,choose}=require('./flips.cjs');

// Encode each factor in the basis supplied by earlier independent vectors.
// The resulting coefficient masks survive any injective linear change of coordinates.
function layout(terms,m){
  const maps=[new Map([[0,0]]),new Map([[0,0]]),new Map([[0,0]])];
  const order=[],pattern=[],dimensions=[0,0,0],unused=terms.map((_,i)=>i);
  while(unused.length){
    let best=-1,score=-1;
    for(const i of unused){
      let n=0;for(let d=0;d<3;d++){m.pay('index');n+=maps[d].has(terms[i][d]);}
      if(n>score){score=n;best=i;}
    }
    if(order.length && !score)return null;
    order.push(best);unused.splice(unused.indexOf(best),1);
    pattern.push(terms[best].map((v,d)=>{
      const map=maps[d];m.pay('index');
      if(!map.has(v)){
        const bit=1<<dimensions[d]++;
        for(const [value,mask] of [...map]){m.pay('xor',2);m.pay('index');map.set(value^v,mask^bit);}
      }
      m.pay('index');return map.get(v);
    }));
  }
  return {pattern,order,dimensions};
}
function bindings(pattern,s,ix,m){
  const all=s.map((_,i)=>i);
  function visit(slots,tables){
    if(slots.length===pattern.length)return slots;
    const row=pattern[slots.length];let choices=all;
    for(let d=0;d<3;d++){
      if(row[d]<tables[d].length){
        const ids=bucket(ix,d,tables[d][row[d]],m);
        if(ids.length<choices.length)choices=ids;
      }
    }
    for(const i of choices){
      m.pay('binding');if(slots.includes(i))continue;
      let ok=true;const next=tables.slice();
      for(let d=0;d<3 && ok;d++){
        const tab=tables[d],mask=row[d],v=s[i][d];
        if(mask<tab.length){m.pay('factorCompare');ok=tab[mask]===v;}
        else{
          if(mask!==tab.length)throw Error('nonincremental basis');
          for(const seen of tab){m.pay('factorCompare');if(seen===v){ok=false;break;}}
          if(ok){m.pay('xor',tab.length);next[d]=tab.concat(tab.map(x=>x^v));}
        }
      }
      if(ok){const found=visit(slots.concat(i),next);if(found)return found;}
    }
    return null;
  }
  return visit([],[[0],[0],[0]]);
}
function resolve(s,remaining,m){
  m.pay('localState');
  const {reductions,flips}=legal(s,index(s,m),m);
  if(reductions.length)return [reductions[0]];
  if(!remaining)return null;
  for(const op of flips){
    const suffix=resolve(apply(s,op,m),remaining-1,m);
    if(suffix)return [op,...suffix];
  }
  return null;
}
function certify(terms,path,m){
  let s=terms;
  for(const op of path)s=apply(s,op,m);
  const dims=[0,1,2].map(d=>Math.max(...terms.map(t=>32-Math.clz32(t[d]))));
  const a=coefficients(terms,dims,m),b=coefficients(s,dims,m);
  m.pay('verify',a.length);
  if(s.length>=terms.length || a.some((v,i)=>v!==b[i]))throw Error('bad template');
}
function mine(arm,limit=4000000){
  const m=new Meter(limit),random=rng(arm==='tail'?31031:31037);
  const rules=[],seen=new Set(),stats={episodes:0,near:0,proposals:0,shallow:0,capped:0},examples=[];
  function propose(terms,supplied){
    const enc=layout(terms,m);if(!enc)return;
    const key=JSON.stringify(enc.pattern);
    if(seen.has(key))return;
    seen.add(key);stats.proposals++;
    const local=new Meter(Math.min(36000,m.cap-m.total));
    try{
      // A verified two-flip solution is enough for depth >=2. For a three-flip
      // witness, also test depth two before reporting its minimum.
      if(resolve(enc.pattern,1,local)){stats.shallow++;return;}
      let path;
      if(supplied){
        path=supplied.map(([i,j,...rest])=>[enc.order.indexOf(i),enc.order.indexOf(j),...rest]);
        if(path.length===4)path=resolve(enc.pattern,2,local)||path;
      }else{
        path=resolve(enc.pattern,2,local)||resolve(enc.pattern,3,local);
      }
      if(!path)return;
      certify(enc.pattern,path,local);
      rules.push({pattern:enc.pattern,path,depth:path.length-1});
      examples.push({episode:stats.episodes,terms,order:enc.order,source:arm,...(supplied?{observedTail:supplied}:{})});
    }catch(e){if(!(e instanceof Limit))throw e;stats.capped++;}
    finally{for(const [k,n] of Object.entries(local.counts))m.pay(k,n);}
  }
  function neighbors(s,ix,ids){
    const next=new Set();for(const id of ids)for(let d=0;d<3;d++)
      for(const k of bucket(ix,d,s[id][d],m)){m.pay('binding');if(!ids.includes(k))next.add(k);}
    return [...next];
  }
  function probe(s,ix,flips){
    const [i,j,d]=flips[random(flips.length)],u=(d+1)%3,v=(d+2)%3;
    const near=new Set();
    for(const axis of [u,v]){
      m.pay('xor');const x=s[i][axis]^s[j][axis];
      for(const k of bucket(ix,axis,x,m))if(k!==i && k!==j)near.add(k);
    }
    if(!near.size)return;
    stats.near++;
    const third=[...near][random(near.size)],ids=[i,j,third],size=3+random(3);
    while(ids.length<size){const next=neighbors(s,ix,ids);if(!next.length)break;ids.push(next[random(next.length)]);}
    propose(ids.map(k=>s[k]),null);
  }
  try{
    while(rules.length<8){
      let s=start([2,2,2],random,stats.episodes%2===1,m,false),history=[];
      stats.episodes++;
      for(let turn=0;turn<256 && rules.length<8;turn++){
        const ix=index(s,m),{flips,reductions}=legal(s,ix,m);
        if(reductions.length){
          if(arm==='tail'){
            const red=reductions[random(reductions.length)];
            for(const n of [2,3]){
              if(history.length<n||rules.length===8)continue;
              const tail=history.slice(-n),ops=tail.map(x=>x.op).concat([red]);
              const ids=[...new Set(ops.flatMap(op=>op.slice(0,2)))];
              if(ids.length<3||ids.length>5)continue;
              propose(ids.map(id=>tail[0].before[id]),ops.map(([i,j,...rest])=>[ids.indexOf(i),ids.indexOf(j),...rest]));
            }
          }
          break;
        }
        if(!flips.length)break;
        if(arm==='frontier')probe(s,ix,flips);
        const op=choose(s,ix,flips,'random',random,m);
        history.push({before:s,op});if(history.length>3)history.shift();
        s=apply(s,op,m);
      }
    }
  }catch(e){if(!(e instanceof Limit))throw e;}
  return {rules,examples,stats,work:m.total,counts:m.counts};
}
module.exports={mine,layout,bindings,resolve,certify};
