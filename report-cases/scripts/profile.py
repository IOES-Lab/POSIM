"""Independent profile metrics from ping-by-beam native complex amplitude and range axes."""
import numpy as np
def case_gates(case):
    return {'rod':(.50,.62) if case=='lf-30deg' else (.45,.56), 'wall':(1.54,1.68)}
def measures(x,ranges,case):
    """x: mean amplitude vector, one value per native range."""
    idx=np.flatnonzero((ranges>=.8)&(ranges<=1.2))
    background=float(np.median(x[idx]))
    result={'background':{'interval_m':[.8,1.2],'bins':int(len(idx)),'median_amplitude':background,'median_db':float(20*np.log10(background))}}
    for key,(lo,hi) in case_gates(case).items():
        keep=np.flatnonzero((ranges>=lo)&(ranges<=hi)); tied=keep[x[keep]==x[keep].max()]
        k=tied[0];a=float(x[k])
        result[key]={'index':int(k),'range_m':float(ranges[k]),'last_tied_range_m':float(ranges[tied[-1]]),'tied_bins':len(tied),'mean_amplitude':a,'db':float(20*np.log10(a)),'above_tank_background_db':float(20*np.log10(a/background))}
    return result
