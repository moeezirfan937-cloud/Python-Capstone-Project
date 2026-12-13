import numpy as np
from airfoil_project import naca4412, fit_cst, cst_coords, geometry, optimize


def test_geometry():
    a=fit_cst(naca4412())
    assert len(a)==8
    assert geometry(a)['valid']
    assert .10 < geometry(a)['max_thickness'] < .14
    assert .03 < geometry(a)['max_camber'] < .05
    assert np.isfinite(cst_coords(a)).all()


def test_invalid():
    assert not geometry(np.zeros(8))['valid']


def test_optimizer_plumbing():
    # Artificial function ONLY to test loop mechanics; not an aerodynamic result.
    def dummy(coords,re,alpha):
        return dict(CL=1.,CD=.01,CM=-.10,LD=100.)
    a=fit_cst(naca4412())
    best,r,h=optimize(dummy,a,population=5,generations=3)
    assert geometry(best)['valid']
    assert h[-1]['evaluations']==15
    assert r['LD']==100.
