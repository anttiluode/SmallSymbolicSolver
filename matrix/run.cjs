'use strict';
const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib');
const {Limit,Meter,rng,start,index,legal,choose,apply,audit,cleanBlock}=require('./flips.cjs');
const {mine,bindings}=require('./templates.cjs');
const arms=['random','greedy','lookahead','tail','frontier'], cap=1500000;
function cpu(t){const x=process.cpuUsage(t);return x.user+x.system;}
function train(){
  const library={};
  for(const name of ['tail','frontier']){
    const t=process.cpuUsage();library[name]=mine(name);library[name].cpu_us=cpu(t);
  }
  return library;
}
function run(initial,shape,seed,policy,library){
  const entry=library[policy],share=entry?Math.ceil(entry.work/32):0,m=new Meter(cap-share);
  const random=rng(seed),events=[],thresholds={},t=process.cpuUsage();
  let s=initial,hits=0,matched=0,reason='target';
  try{
    while(s.length>(shape[1]===2?11:15)){
      const ix=index(s,m),{flips,reductions}=legal(s,ix,m);
      let ops=[],rid=null,slots=null;
      if(reductions.length) ops=[reductions[random(reductions.length)]];
      else{
        if(entry){
          for(let k=0;k<entry.rules.length;k++){
            m.pay('macroProbe');
            const r=entry.rules[k],found=bindings(r.pattern,s,ix,m);
            if(found){
              rid=k;slots=found;matched++;
              ops=r.path.map(([i,j,...rest])=>[found[i],found[j],...rest]);
              break;
            }
          }
        }
        if(!ops.length){
          if(!flips.length){reason='blocked';break;}
          ops=[choose(s,ix,flips,entry?'lookahead':policy,random,m)];
        }
      }
      let next=s;
      for(const op of ops)next=apply(next,op,m);
      events.push(rid===null?{ops}:{ops,rid,slots});
      if(rid!==null)hits++;
      if(next.length<s.length)for(let rank=s.length-1;rank>=next.length;rank--)
        thresholds[rank]=share+m.total;
      s=next;
    }
  }catch(e){if(!(e instanceof Limit))throw e;reason='budget';}
  const cpu_us=cpu(t),checkTime=process.cpuUsage(),coefficients=audit(s,shape);
  return {policy,seed,reason,terms:s,rank:s.length,hits,matched,share,work:m.total,
    counts:m.counts,thresholds,events,cpu_us,audit_us:cpu(checkTime),coefficients};
}
function evaluate(lib){
  const cases=[];
  for(const [j,shape] of [[2,2,3],[2,3,3]].entries())for(let i=0;i<16;i++){
    const seed=33001+100*j+i,m=new Meter(),t=process.cpuUsage();
    const initial=start(shape,rng(9103+seed),false,m,true);
    const immediate=legal(initial,index(initial,m),m).reductions.length;
    audit(initial,shape);
    if(cleanBlock(initial,shape))throw Error('unscrambled block');
    const generation_us=cpu(t);
    cases.push({shape,initial,seed,immediate,generation_us,generation_work:m.total,
      rows:arms.map(p=>run(initial,shape,seed,p,lib))});
  }
  return {cap,cases};
}
if(require.main===module){
  const [mode,dir=__dirname]=process.argv.slice(2),libFile=path.join(dir,'matrix-library.json');
  if(mode==='train')fs.writeFileSync(libFile,JSON.stringify(train(),null,2)+'\n');
  else if(mode==='test'){
    const result=evaluate(JSON.parse(fs.readFileSync(libFile)));
    fs.writeFileSync(path.join(dir,'matrix-runs.json.gz'),zlib.gzipSync(JSON.stringify(result)));
    for(let j=0;j<2;j++)for(const [k,name] of arms.entries()){
      const rows=result.cases.slice(j*16,j*16+16).map(c=>c.rows[k]);
      console.log(j?'233':'223',name,rows.map(r=>r.rank).join(','),'macro uses',rows.reduce((a,r)=>a+r.hits,0));
    }
  }else throw Error('use train or test [output directory]');
}
module.exports={train,evaluate};
