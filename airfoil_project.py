"""Independent educational reproduction of Ullah et al. (2026), DOI 10.1016/j.ast.2025.111314.
Not the authors' code. See RUN_GUIDE.md for assumptions and setup.
"""
import argparse
import csv
import json
import math
import os
from pathlib import Path
import shutil
import sys

import numpy as np

RE_DESIGN = 1_000_000
ALPHA_DESIGN = 5.0
RE_SWEEP = [500_000, 1_000_000, 2_000_000, 3_000_000]
ALPHA_SWEEP = np.arange(-4, 13, dtype=float)
CM_TARGET = -0.10
X = (1 - np.cos(np.linspace(0, np.pi, 151))) / 2


def naca4412():
    """Analytical NACA four-digit coordinates, finite trailing edge."""
    x = X
    m, p, t = .04, .4, .12
    yc = np.where(x < p, m/p**2*(2*p*x-x*x), m/(1-p)**2*((1-2*p)+2*p*x-x*x))
    dy = np.where(x < p, 2*m/p**2*(p-x), 2*m/(1-p)**2*(p-x))
    yt = 5*t*(.2969*np.sqrt(x)-.1260*x-.3516*x*x+.2843*x**3-.1015*x**4)
    theta = np.arctan(dy)
    upper = np.column_stack((x-yt*np.sin(theta), yc+yt*np.cos(theta)))
    lower = np.column_stack((x+yt*np.sin(theta), yc-yt*np.cos(theta)))
    return np.vstack((upper[::-1], lower[1:]))


def basis(x):
    """Third-order CST basis with conventional round-nose/sharp-tail class exponents."""
    x = np.asarray(x)
    return np.column_stack([np.sqrt(x)*(1-x)*math.comb(3,i)*x**i*(1-x)**(3-i) for i in range(4)])


def surfaces(a):
    b = basis(X)
    return b @ a[:4], b @ a[4:]


def cst_coords(a):
    u, l = surfaces(a)
    return np.vstack((np.column_stack((X,u))[::-1], np.column_stack((X,l))[1:]))


def fit_cst(coords):
    """Least squares separately on each surface; sharp trailing edge assumed."""
    mid = (len(coords)+1)//2
    result = []
    for side, s in enumerate((coords[:mid], coords[mid-1:])):
        s = s[(s[:,0] > 0) & (s[:,0] < 1)]
        b = basis(s[:,0])
        coeff = np.linalg.lstsq(b, s[:,1], rcond=None)[0]
        # Enforce the one-sided radius constraint in the initial fit. A small
        # margin avoids floating-point rejection at exactly r/c = .01.
        bound = math.sqrt(.02) + .001
        if (side == 0 and coeff[0] < bound) or (side == 1 and coeff[0] > -bound):
            coeff[0] = bound if side == 0 else -bound
            coeff[1:] = np.linalg.lstsq(b[:,1:], s[:,1] - b[:,0]*coeff[0], rcond=None)[0]
        result.extend(coeff)
    return np.array(result)


def geometry(a):
    u,l = surfaces(a)
    thick = u-l
    camber = (u+l)/2
    # CST leading-edge asymptotic radius on each surface, normalized by chord.
    # Conservative minimum of the two one-sided values; not a fitted circle.
    radius = min(a[0]**2, a[4]**2)/2
    return dict(max_thickness=float(max(thick)), thickness_x=float(X[np.argmax(thick)]),
                max_camber=float(max(camber)), camber_x=float(X[np.argmax(camber)]),
                le_radius=float(radius), te_gap=float(thick[-1]),
                crossover=bool(np.any(thick[1:-1] <= 0)),
                valid=bool(max(thick)>=.06 and radius>=.01 and a[0]>0 and a[4]<0
                           and np.all(thick[1:-1]>0) and abs(thick[-1])<=.01))


def solver_factory(command, ncrit):
    """Return a real XFOIL evaluator. Missing solver is a setup error, never fake data."""
    import aerosandbox as asb
    exe = shutil.which(command)
    if exe is None and Path(command).is_file():
        exe = str(Path(command).resolve())
    if exe is None:
        raise FileNotFoundError(f'XFOIL executable not found: {command}. See RUN_GUIDE.md.')
    def evaluate(coords, re, alpha):
        airfoil = asb.Airfoil(name='candidate', coordinates=coords)
        solver = asb.XFoil(airfoil=airfoil, Re=float(re), mach=0.0, n_crit=ncrit,
                           xtr_upper=.3, xtr_lower=.6, max_iter=150, hinge_point_x=0.75,
                           xfoil_command=exe, timeout=30)
        try:
            r = solver.alpha(float(alpha))
            al = np.asarray(r['alpha']).reshape(-1)
            hits = np.flatnonzero(np.isclose(al, alpha, atol=1e-3))
            if len(hits)==0:
                return None
            j = hits[0]
            cl,cd,cm = (float(np.asarray(r[k]).reshape(-1)[j]) for k in ('CL','CD','CM'))
            if not np.all(np.isfinite([cl,cd,cm])) or cd<=0:
                return None
            return dict(CL=cl, CD=cd, CM=cm, LD=cl/cd)
        except (RuntimeError, TimeoutError, ValueError, KeyError, IndexError, asb.XFoil.XFoilError) as exc:
            print(f'XFOIL failure at Re={re}, alpha={alpha}: {exc}', file=sys.stderr)
            return None
    return evaluate


def optimize(evaluate, a0, seed=42, population=30, generations=33, penalty=1000.):
    """Global-best PSO, independently selected bounds and scalarization."""
    if population < 2 or generations < 1 or penalty < 0:
        raise ValueError('Invalid PSO settings')
    rng = np.random.default_rng(seed)
    # Not published: +/-0.15 absolute CST search bounds around baseline.
    lo,hi = a0-.15,a0+.15
    near = round(.8*population)
    pos = rng.uniform(lo,hi,size=(population,8))
    pos[:near] = a0 + rng.normal(size=(near,8))*.05*np.maximum(abs(a0),.05)
    pos[0] = a0
    pos = np.clip(pos,lo,hi)
    vel = np.zeros_like(pos)
    personal = pos.copy()
    pscore = np.full(population,np.inf)
    best, best_result, best_score = None,None,np.inf
    history=[]
    evaluations=0
    for g in range(generations):
        valid_count=0
        for i,a in enumerate(pos):
            evaluations+=1
            if not geometry(a)['valid']:
                continue
            r = evaluate(cst_coords(a),RE_DESIGN,ALPHA_DESIGN)
            if r is None:
                continue
            valid_count+=1
            score = -r['LD'] + penalty*abs(r['CM']-CM_TARGET)
            if score < pscore[i]:
                pscore[i]=score
                personal[i]=a.copy()
            if score < best_score:
                best_score,best,best_result=score,a.copy(),r.copy()
        if best is None:
            raise RuntimeError('No valid converged candidates in initial swarm; check baseline and settings.')
        history.append(dict(generation=g+1,evaluations=evaluations,valid_converged=valid_count,
                            objective=best_score,**best_result))
        print(f'Generation {g+1}/{generations}: L/D={best_result["LD"]:.3f}, Cm={best_result["CM"]:.5f}; {valid_count} valid')
        w=.6-(.6-.2)*g/max(1,generations-1)
        vel=w*vel+.5*rng.random(pos.shape)*(personal-pos)+1.*rng.random(pos.shape)*(best-pos)
        vel=np.clip(vel,-.05,.05)  # independent numerical safeguard
        pos=np.clip(pos+vel,lo,hi)
    return best,best_result,history


def write_csv(path, rows):
    if not rows: return
    with path.open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)


def save_json(path, obj):
    path.write_text(json.dumps(obj,indent=2,allow_nan=False),encoding='utf-8')


def plot_geometry(out, raw, fitted, opt=None):
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(8,3))
    for label,coords in [('NACA 4412',raw),('CST baseline fit',fitted),('PSO optimized',opt)]:
        if coords is not None: ax.plot(coords[:,0],coords[:,1],label=label)
    ax.set(xlabel='x/c',ylabel='y/c',aspect='equal'); ax.legend(); ax.grid(alpha=.25)
    fig.tight_layout(); fig.savefig(out/'geometry.png',dpi=180); plt.close(fig)


def plot_history(out, rows):
    import matplotlib.pyplot as plt
    for key in ['LD','CL','CD','CM']:
        fig,ax=plt.subplots(); ax.plot([r['evaluations'] for r in rows],[r[key] for r in rows],marker='.')
        ax.set(xlabel='Candidate evaluations (including rejected shapes)',ylabel=key); ax.grid(alpha=.25)
        fig.tight_layout(); fig.savefig(out/f'convergence_{key}.png',dpi=180); plt.close(fig)


def sweep(evaluate, raw, opt):
    rows=[]
    for name,coords in [('NACA4412',raw),('PSO',opt)]:
        for re in RE_SWEEP:
            for alpha in ALPHA_SWEEP:
                r=evaluate(coords,re,alpha)
                rows.append(dict(airfoil=name,Re=re,alpha=float(alpha),status='converged' if r else 'failed',
                                 **(r or dict(CL='',CD='',CM='',LD=''))))
            print(f'Sweep: {name}, Re={re} completed')
    return rows


def plot_sweep(out,rows):
    import matplotlib.pyplot as plt
    for key in ['CL','CD','CM','LD']:
        fig,axes=plt.subplots(2,2,figsize=(10,7),sharex=True)
        for re,ax in zip(RE_SWEEP,axes.ravel()):
            for name in ['NACA4412','PSO']:
                rr=[r for r in rows if r['Re']==re and r['airfoil']==name]
                ax.plot([r['alpha'] for r in rr],[r[key] if r['status']=='converged' else np.nan for r in rr],marker='.',label=name)
            ax.set(title=f'Re = {re:,}',xlabel='Alpha (deg)',ylabel=key); ax.grid(alpha=.25); ax.legend()
        fig.tight_layout(); fig.savefig(out/f'polar_{key}.png',dpi=180); plt.close(fig)
    # Compare only paired, successfully converged points, and avoid divide-by-zero.
    lookup={(r['airfoil'],r['Re'],r['alpha']):r for r in rows}
    comparison=[]
    for re in RE_SWEEP:
        for a in ALPHA_SWEEP:
            b=lookup['NACA4412',re,a]; o=lookup['PSO',re,a]
            ok=b['status']==o['status']=='converged'
            comparison.append(dict(Re=re,alpha=float(a),delta_LD=o['LD']-b['LD'] if ok else '',
                percent_LD_gain=100*(o['LD']-b['LD'])/b['LD'] if ok and b['LD']>1e-6 else '',
                delta_CM=o['CM']-b['CM'] if ok else '',status='paired' if ok else 'missing'))
    write_csv(out/'off_design_comparison.csv',comparison)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=['geometry','baseline','optimize','sweep','all'])
    p.add_argument('--xfoil',default=os.getenv('XFOIL_COMMAND','xfoil'))
    p.add_argument('--out',type=Path,default=Path('results'))
    p.add_argument('--seed',type=int,default=42)
    p.add_argument('--population',type=int,default=30)
    p.add_argument('--generations',type=int,default=33)
    p.add_argument('--penalty',type=float,default=1000.)
    p.add_argument('--ncrit',type=float,default=9.)
    args=p.parse_args(); out=args.out; out.mkdir(parents=True,exist_ok=True)
    raw=naca4412(); a0=fit_cst(raw); fitted=cst_coords(a0)
    np.savetxt(out/'naca4412.dat',raw,header='NACA 4412',comments='')
    np.savetxt(out/'cst_baseline.dat',fitted,header='CST baseline fit',comments='')
    save_json(out/'baseline_geometry.json',{'CST':a0.tolist(),**geometry(a0)})
    if args.stage=='geometry':
        plot_geometry(out,raw,fitted); return
    evaluate=solver_factory(args.xfoil,args.ncrit)
    if args.stage in ('baseline','optimize','all'):
        b=evaluate(raw,RE_DESIGN,ALPHA_DESIGN); f=evaluate(fitted,RE_DESIGN,ALPHA_DESIGN)
        save_json(out/'baseline_aero.json',{'raw':b,'CST_fit':f,'Re':RE_DESIGN,'alpha':ALPHA_DESIGN,'ncrit':args.ncrit})
        plot_geometry(out,raw,fitted)
        print('Baseline:',b,'CST fit:',f)
        if b is None or f is None:
            raise RuntimeError('Baseline did not converge; resolve before optimization.')
    if args.stage in ('optimize','all'):
        a,r,h=optimize(evaluate,a0,args.seed,args.population,args.generations,args.penalty)
        opt=cst_coords(a)
        save_json(out/'optimized.json',{'CST':a.tolist(),'aero':r,'geometry':geometry(a),
             'settings':{'seed':args.seed,'population':args.population,'generations':args.generations,
                         'penalty':args.penalty,'ncrit':args.ncrit}})
        np.savetxt(out/'optimized.dat',opt,header='PSO optimized',comments='')
        write_csv(out/'history.csv',h); plot_history(out,h); plot_geometry(out,raw,fitted,opt)
        print('Optimized:',r,'L/D gain %:',100*(r['LD']/b['LD']-1) if b['LD']>0 else 'undefined')
    if args.stage in ('sweep','all'):
        saved=json.loads((out/'optimized.json').read_text())
        if saved['settings']['ncrit']!=args.ncrit:
            raise ValueError('Use the same ncrit for sweep as optimization.')
        opt=cst_coords(np.array(saved['CST']))
        rows=sweep(evaluate,raw,opt); write_csv(out/'off_design.csv',rows); plot_sweep(out,rows)


if __name__=='__main__':
    main()
