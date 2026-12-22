"""Construct the portable expression representation."""
def L(x): return {"kind":"lit","value":x}
def V(x): return {"kind":"var","name":x}
def A(*x): return {"kind":"arguments","items":list(x)}
def P(n,*x): return {"kind":"prim","name":L(n),"args":A(*x)}
def C(n,*x): return {"kind":"call","name":L(n),"args":A(*x)}
def I(t,a,b): return {"kind":"if","test":t,"then":a,"else":b}
def B(n,v,b): return {"kind":"let","name":n,"value":v,"body":b}
def G(x,k): return P("get",x,L(k))
def AND(a,b): return I(a,b,L(False))
def OR(a,b): return I(a,L(True),b)
def F(params,body): return {"params":params,"body":body}
