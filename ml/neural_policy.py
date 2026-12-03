"""Small action-conditioned MLP, pure Python. Experimental imitation, not a value model."""
import hashlib,math,random
D=64
H=16
def features(row,action):
    tokens=["species="+row["species"],"action="+action,"pair="+row["species"]+"|"+action,
            "hp="+("low" if row["hp_percent"]<=25 else "mid" if row["hp_percent"]<=60 else "high")]
    tokens+=["opp="+s for s in sorted(row["opponents"])]
    tokens+=["oppaction="+s+"|"+action for s in sorted(row["opponents"])]
    return sorted({int.from_bytes(hashlib.sha256(t.encode()).digest()[:4],"big")%D for t in tokens})

def init(seed=42):
    rng=random.Random(seed)
    return {"w":[[rng.uniform(-.1,.1) for _ in range(D)] for _ in range(H)],"b":[0.0]*H,
            "v":[rng.uniform(-.1,.1) for _ in range(H)]}
def forward(model,x):
    hidden=[math.tanh(b+sum(w[i] for i in x)) for w,b in zip(model["w"],model["b"])]
    return sum(a*b for a,b in zip(model["v"],hidden)),hidden
def distribution(model,row):
    choices=sorted(set(row["legal_actions"]))
    if len(choices)<2:raise ValueError("two legal actions required")
    xs=[features(row,a) for a in choices];out=[forward(model,x) for x in xs]
    peak=max(z for z,_ in out);ex=[math.exp(z-peak) for z,_ in out];total=sum(ex)
    return choices,xs,out,[v/total for v in ex]
def fit(rows,epochs=15,lr=.03,seed=42):
    if not rows or not 1<=epochs<=100 or not 0<lr<=.1:raise ValueError("invalid training settings")
    model=init(seed);rng=random.Random(seed);order=list(range(len(rows)));losses=[]
    for _ in range(epochs):
        rng.shuffle(order);loss=0.0
        for i in order:
            row=rows[i];actions,xs,out,prob=distribution(model,row)
            target=actions.index(row["chosen"]);loss-=math.log(max(prob[target],1e-300))
            gv=[0.0]*H;gb=[0.0]*H;gw=[[0.0]*D for _ in range(H)]
            for j,(x,(_,hidden)) in enumerate(zip(xs,out)):
                delta=prob[j]-int(j==target)
                for k,h in enumerate(hidden):
                    gv[k]+=delta*h
                    g=delta*model["v"][k]*(1-h*h);gb[k]+=g
                    for feature in x:gw[k][feature]+=g
            for k in range(H):
                model["v"][k]-=lr*gv[k];model["b"][k]-=lr*gb[k]
                for col in range(D):model["w"][k][col]-=lr*gw[k][col]
        losses.append(loss/len(rows))
    return model,losses
def evaluate(model,rows):
    top1=top3=0;loss=0.0
    for row in rows:
        actions,_,_,p=distribution(model,row)
        rank=sorted(zip(actions,p),key=lambda x:(-x[1],x[0]))
        top1+=rank[0][0]==row["chosen"];top3+=row["chosen"] in [a for a,_ in rank[:3]]
        loss-=math.log(max(p[actions.index(row["chosen"])],1e-300))
    n=len(rows)
    return {"rows":n,"top1_all":top1/n if n else None,"top3_all":top3/n if n else None,"log_loss":loss/n if n else None}
