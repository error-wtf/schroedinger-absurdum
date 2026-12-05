"""Offline synthetic privacy benchmark; no network, no real user histories."""
import argparse, json, math, random, statistics
from collections import Counter
from pathlib import Path

def entropy(counts):
    n=sum(counts)
    return -sum(c/n*math.log2(c/n) for c in counts if c) if n else 0.0

def mutual_information(pairs):
    a=Counter(x for x,y in pairs); b=Counter(y for x,y in pairs); joint=Counter(pairs); n=len(pairs)
    return sum(c/n*math.log2(c*n/(a[x]*b[y])) for (x,y),c in joint.items()) if n else 0.0

def experiment(seed=42, users=1000, events=60):
    if users<20 or events<2: raise ValueError('users >= 20, events >= 2 required')
    rng=random.Random(seed); k=8
    # Paired experiments, fixed synthetic ground truth. No optimization or live target.
    data=[]
    for _ in range(users):
        label=rng.randrange(k)
        truth=[label if rng.random()<.65 else rng.randrange(k) for _ in range(events)]
        data.append((label,truth))
    results={}
    for mode in ('CONTROL','MINIMIZATION','RANDOM_REFERENCE'):
        pairs=[]; ent=[]; accuracy=[]; retained=[]
        for label,truth in data:
            if mode=='CONTROL': observed=truth
            elif mode=='MINIMIZATION': observed=[x for x in truth if rng.random()<.2]
            else: observed=truth+[rng.randrange(k) for _ in truth]
            counts=[observed.count(i) for i in range(k)]
            prediction=max(range(k),key=lambda i:counts[i]) if observed else rng.randrange(k)
            pairs.append((label,prediction)); accuracy.append(label==prediction); ent.append(entropy(counts)); retained.append(len(observed))
        results[mode]={'accuracy':statistics.mean(accuracy),'topic_entropy_bits':statistics.mean(ent),'label_prediction_mi_bits':mutual_information(pairs),'mean_observed_events':statistics.mean(retained)}
    return {'seed':seed,'users':users,'events':events,'external_requests':0,'model':'synthetic categorical majority baseline','limitations':'Not a real broker, not a learned classifier; MI of label and predicted label only, not full stream. No empirical privacy guarantee.','results':results}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--seed',type=int,default=42);p.add_argument('--users',type=int,default=1000);p.add_argument('--output',type=Path);a=p.parse_args(); s=json.dumps(experiment(a.seed,a.users),indent=2); print(s)
    if a.output: a.output.write_text(s+'\n',encoding='utf-8')
