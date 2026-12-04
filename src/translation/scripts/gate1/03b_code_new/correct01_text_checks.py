#!/usr/bin/env python3
"""UFMT-LW-003 補助テキストチェック（stdlib のみ・決定的）。
既存の lw003_gate1_check.py は変更しない。本スクリプトは本文の新規記述の確認用で、
独立検証ではない（作成者自身による自己確認）。"""
import itertools, json, sys, re, os
ok = True
def chk(name, cond):
    global ok
    print(("PASS " if cond else "FAIL ") + name); ok = ok and cond

# [S3] 辞書式の鍵 (J2,|k|,k) が K 上の全順序で、第3成分は使われない（J2,|k| が同じなら k=±k なので…を数値確認）
tot=0; third=0; uniq=True
for pmin in range(0,8):
  for s in range(0,8):
    pmax=pmin+s
    for L in range(-2,6):
      for U in range(L,L+16):
        a,b=L-pmin,U-pmax
        if a>b: continue
        mu2=L+U  # 2μ
        K=range(a,b+1)
        key=lambda k:(abs(pmin+pmax+2*k-mu2),abs(k),k)
        keys=[key(k) for k in K]
        tot+=1
        if len(set(keys))!=len(keys): uniq=False
        best=min(keys)
        # 第3成分が必要になるのは (J2,|k|) が同点のとき
        ties=[k for k in K if key(k)[:2]==best[:2]]
        if len(ties)>1: third+=1
chk(f"[S3] 鍵は全順序（ケース {tot}）",uniq)
chk(f"[S3] (J2,|k|) だけで同点になる例は 0 件（第3成分は使われない）: {third} 件",third==0)

# [S4] 可行集合の総当たり
cnt_f=cnt_i=cnt_eq=cnt_st=0; lemma_ok=True
def Bp(P,nu,L,U):
    s=max(P)-min(P)
    if s>U-L: return -(-(s-(U-L))//12)
    a,b=L-min(P),U-max(P)
    return 0 if any((k-nu)%12==0 for k in range(a,b+1)) else 1
for P in itertools.product(range(12),repeat=3):
  for U in range(24):
    L=0
    for nu in range(12):
      opts=[[m for m in range(-4,3) if L<=p+nu+12*m<=U] for p in P]
      feas=all(opts)
      # 補題 S4-0：各音で mod 12 の実現が範囲内にあること
      alt=all(any(L<=x<=U and (x-p-nu)%12==0 for x in range(L,U+1)) for p in P)
      if feas!=alt: lemma_ok=False
      if not feas: cnt_i+=1; continue
      cnt_f+=1
      D=min(abs(m2-m1)+abs(m3-m2) for m1 in opts[0] for m2 in opts[1] for m3 in opts[2])
      B=Bp(P,nu,L,U)
      if D==B: cnt_eq+=1
      elif D>B: cnt_st+=1
      else: lemma_ok=False
chk("[S4] 補題S4-0（R≠∅ の同値条件）が全ケースで一致",lemma_ok)
chk(f"[S4] 可行 {cnt_f} == 321840",cnt_f==321840)
chk(f"[S4] 不可能 {cnt_i} == 175824",cnt_i==175824)
chk(f"[S4] 等号 {cnt_eq} == 305252",cnt_eq==305252)
chk(f"[S4] 狭義 {cnt_st} == 16588",cnt_st==16588)

# [TEXT] 本文と結果 JSON の整合
here=os.path.dirname(os.path.abspath(__file__))
md=open(sys.argv[1] if len(sys.argv)>1 else os.path.join(here,"corrected.md"),encoding="utf-8").read()
for t in ["321840","305252","16588","Undefined","Unsupported","OutOfDomain","NotEvaluated","K_feasible","lexmin"]:
    chk(f"[TEXT] 本文に {t} がある",t in md or (t.endswith("0") and re.sub(r'(\d)(?=(\d{3})+$)',r'\1,',t) in md))
chk("[TEXT] 旧記号 n̂ が本文に旧記号として残っていない（注記のみ）", md.count("n̂")<=6)
print("ALL PASS" if ok else "SOME FAIL"); sys.exit(0 if ok else 1)
