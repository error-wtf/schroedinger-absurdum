"""Network-free independent synthetic population benchmark for data minimization."""
import argparse, json, math, random, statistics
from collections import Counter
from pathlib import Path
from privacy_audit import mutual_information

K=8


def dilution_share(real_records: int, synthetic_records: int) -> float:
    """Theoretical dilution ratio q = N_real / (N_real + N_synthetic)."""
    if real_records < 0 or synthetic_records < 0 or (real_records == 0 and synthetic_records == 0):
        raise ValueError('record counts must be non-negative and not both zero')
    return real_records / (real_records + synthetic_records)

def population(seed, n, events):
    rng=random.Random(seed)
    return [(label, [label if rng.random()<.65 else rng.randrange(K) for _ in range(events)]) for label in (rng.randrange(K) for _ in range(n))]

def train_nb(data):
    totals=[[1]*K for _ in range(K)]; priors=[1]*K
    for label, seq in data:
        priors[label]+=1
        for x in seq: totals[label][x]+=1
    return priors, totals

def posterior(model, seq):
    priors, totals=model; counts=Counter(seq)
    scores=[math.log(priors[y]/sum(priors))+sum(n*math.log(totals[y][x]/sum(totals[y])) for x,n in counts.items()) for y in range(K)]
    m=max(scores); p=[math.exp(s-m) for s in scores]; return [v/sum(p) for v in p]

def evaluate(model, data, seed):
    pairs=[]; correct=[]; losses=[]; confidence=[]; ents=[]
    for y, seq in data:
        p=posterior(model,seq); pred=max(range(K),key=p.__getitem__)
        pairs.append((y,pred)); correct.append(int(y==pred)); losses.append(-math.log(max(p[y],1e-300),2)); confidence.append(max(p)); ents.append(-sum(v*math.log2(v) for v in p if v))
    rng=random.Random(seed); n=len(correct); boot=sorted(sum(rng.choices(correct,k=n))/n for _ in range(300))
    f1=[]
    for y in range(K):
        tp=sum(a==b==y for a,b in pairs); fp=sum(b==y and a!=y for a,b in pairs); fn=sum(a==y and b!=y for a,b in pairs)
        f1.append(2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0)
    return dict(accuracy=statistics.mean(correct), accuracy_bootstrap_95=[boot[7],boot[292]], macro_f1=statistics.mean(f1), log_loss_bits=statistics.mean(losses), mean_confidence=statistics.mean(confidence), posterior_entropy_bits=statistics.mean(ents), label_prediction_mi_bits=mutual_information(pairs), mean_observed_events=statistics.mean(len(s) for _,s in data))

def run(seed=42, users=1000, events=60):
    if not 20<=users<=20000 or not 1<=events<=1000: raise ValueError('invalid population size')
    training=population(seed,users,events); test=population(seed+1,users,events); model=train_nb(training)
    rng=random.Random(seed+2); marks=[[rng.random() for _ in s] for _,s in test]
    results={}
    for ratio in (1,.5,.2,.05,0):
        observed=[(y,[x for x,u in zip(s,m) if u<ratio]) for (y,s),m in zip(test,marks)]
        results[str(ratio)]=evaluate(model,observed,seed+3)
    return dict(version=1,seed=seed,train_users=users,test_users=users,events=events,external_requests=0,model='categorical naive Bayes',results=results,limitations='Synthetic categorical data; independent train/test populations; model posterior not verified calibrated; bootstrap conditional on trained model; prediction MI is not full-stream MI; no real broker evidence.')

def main(argv=None):
    p = argparse.ArgumentParser(description='Lokales Privacy Lab (synthetische Daten)')
    p.add_argument('--seed', type=int, default=42)
    p.add_argument('--users', type=int, default=1000)
    p.add_argument('--output', type=Path)
    a = p.parse_args(argv)
    if not 20 <= a.users <= 20000:
        p.error('20–20000 users required.')
    s = json.dumps(run(a.seed, a.users), indent=2)
    print(s)
    if a.output:
        a.output.write_text(s + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
