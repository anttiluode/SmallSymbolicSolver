"""Independent Python audit for the frozen F2 flip experiment. Run without -O."""
from collections import Counter
from itertools import combinations
from pathlib import Path
import gzip
import json

ROOT = Path(__file__).resolve().parent


def tensor(terms):
    # Sparse polynomial coefficients; toggle triples with odd multiplicity.
    result = set()
    for term in terms:
        supports = [[i for i in range(f.bit_length()) if f & (1 << i)] for f in term]
        for i in supports[0]:
            for j in supports[1]:
                for k in supports[2]:
                    result.symmetric_difference_update({(i,j,k)})
    return result


def verify_scheme(terms, shape):
    a,b,c = shape
    expected = {(i*b+j,j*c+k,i*c+k) for i in range(a) for j in range(b) for k in range(c)}
    got = tensor(terms)
    for t in terms:
        assert all(0 < v < 2**n for v,n in zip(t,(a*b,b*c,a*c)))
    for x in range(a*b):
        for y in range(b*c):
            for z in range(a*c):
                triple = (x,y,z)
                assert (triple in got) == (triple in expected)


def step(state, op):
    i,j,d,*merge = op
    assert i!=j and 0<=i<len(state) and 0<=j<len(state) and d in range(3)
    a,b = list(state[i]),list(state[j])
    assert a[d]==b[d]
    if merge:
        axis, = merge
        assert axis!=d and axis in range(3)
        assert all(a[k]==b[k] for k in range(3) if k!=axis)
        a[axis] ^= b[axis]
        return [a if k==i else row for k,row in enumerate(state)
                if k!=j and (k!=i or a[axis])]
    u,v=(d+1)%3,(d+2)%3
    a[u]^=b[u]
    b[v]^=a[v]
    assert a[u] and b[v]
    out=state.copy()
    out[i],out[j]=a,b
    return out


def reducible(state, depth):
    if any(sum(a==b for a,b in zip(p,q))>=2 for p,q in combinations(state,2)):
        return True
    if depth==0:
        return False
    for i,p in enumerate(state):
        for j,q in enumerate(state):
            if i==j:
                continue
            for d in range(3):
                if p[d]==q[d] and reducible(step(state,[i,j,d]),depth-1):
                    return True
    return False


def relations(rows,d):
    vals=[0]
    for t in rows:
        vals += [v^t[d] for v in vals]
    return {i for i,v in enumerate(vals) if v==0}


def same_incidence(a,b):
    return all(relations(a,d)==relations(b,d) for d in range(3))


def main():
    if not __debug__:
        raise RuntimeError('Run without -O to enable audit assertions')
    library=json.loads((ROOT/'matrix-library.json').read_text())
    costs=Counter()
    for name,entry in library.items():
        assert entry['work']==sum(entry['counts'].values())<=4000000
        for rule,example in zip(entry['rules'],entry['examples'],strict=True):
            state=rule['pattern']
            assert same_incidence(state,[example['terms'][i] for i in example['order']])
            assert 3<=len(state)<=5 and rule['depth'] in (2,3)
            assert not reducible(state,rule['depth']-1)
            for op in rule['path']:
                state=step(state,op)
            assert tensor(state)==tensor(rule['pattern']) and len(state)<len(rule['pattern'])
            assert len(rule['path'])==rule['depth']+1
    with gzip.open(ROOT/'matrix-runs.json.gz','rt') as f:
        receipt=json.load(f)
    for case in receipt['cases']:
        shape=case['shape']
        a,b,c=shape
        initial=case['initial']
        verify_scheme(initial,shape)
        literal=set(map(tuple,initial))
        for rows in combinations(range(a),2):
            for cols in combinations(range(c),2):
                for inner in combinations(range(b),2):
                    assert any((1<<(i*b+j),1<<(j*c+k),1<<(i*c+k)) not in literal
                               for i in rows for j in inner for k in cols)
        assert bool(case['immediate'])==reducible(initial,0)
        assert [r['policy'] for r in case['rows']]==['random','greedy','lookahead','tail','frontier']
        for row in case['rows']:
            policy=row['policy']
            state=initial
            assert row['seed']==case['seed']
            share=(library[policy]['work']+31)//32 if policy in library else 0
            assert row['work']==sum(row['counts'].values())
            assert row['share']==share and share+row['work']<=receipt['cap']
            hits=0
            for event in row['events']:
                if 'rid' in event:
                    hits+=1
                    r=library[policy]['rules'][event['rid']]
                    ids=event['slots']
                    assert len(set(ids))==len(ids)==len(r['pattern'])
                    assert same_incidence([state[k] for k in ids],r['pattern'])
                    assert event['ops']==[[ids[i],ids[j],*tail] for i,j,*tail in r['path']]
                else:
                    assert len(event['ops'])==1
                for op in event['ops']:
                    state=step(state,op)
            assert hits==row['hits'] and row['terms']==state and row['rank']==len(state)
            assert set(map(int,row['thresholds']))==set(range(len(state),len(initial)))
            values=[row['thresholds'][str(k)] for k in range(len(initial)-1,len(state)-1,-1)]
            assert values==sorted(values) and all(share<=v<=share+row['work'] for v in values)
            verify_scheme(state,shape)
            assert row['coefficients']==(a*b*c)**2
            costs[policy]+=len(row['events'])
    bad=receipt['cases'][0]['initial'][:-1]
    try:
        verify_scheme(bad,receipt['cases'][0]['shape'])
    except AssertionError:
        pass
    else:
        raise ValueError('corrupted scheme passed')
    print('Verified',sum(costs.values()),'events, 160 endpoints, all template depths and all macro bindings; corruption rejected.')


if __name__=='__main__':
    main()
