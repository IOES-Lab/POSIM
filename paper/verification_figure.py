"""Draw the two-case manuscript comparison and supplementary full profiles."""
import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np

DATA = Path(__file__).resolve().parents[1]/'final'
CASES = ('hf-0deg','lf-15deg','lf-30deg')
CONDITIONS = ('2.10 MHz · 0° · fit repeat','1.20 MHz · 15° · fit repeat','1.20 MHz · 30° · held out')
SOURCES = ('Oculus','WGPU','CUDA')
STYLE = {
    'Oculus': dict(color='#9aaeb8',linewidth=2.4),
    'WGPU': dict(color='#00658b',marker='o',linewidth=0,markersize=3.2),
    'CUDA': dict(color='#ba5316',marker='x',linewidth=0,markersize=4.3,markeredgewidth=1.1)
}
LABELS = ('Oculus experiment','WGPU · Metal','CUDA · Quadro')


def load(name):
    with (DATA/name).open() as f:
        return list(csv.DictReader(f))


def series(rows,case,source):
    selected=[r for r in rows if r['case']==case and r['source']==source]
    return (np.array([float(r['range_m']) for r in selected]),
            np.array([float(r['level_db']) for r in selected]))


def legend(ax):
    handles=[Line2D([],[],label=title,**STYLE[source]) for source,title in zip(SOURCES,LABELS)]
    ax.legend(handles=handles,ncol=3,loc='center',fontsize=8.5,frameon=False)
    ax.axis('off')


def range_panel(ax,rows,case,bounds,band=None):
    for source in SOURCES:
        r,y=series(rows,case,source)
        inside=(r>=bounds[0]) & (r<=bounds[1])
        assert inside.sum()>8
        style=STYLE[source].copy()
        ax.plot(r[inside],y[inside],**style)
    if band is not None:
        ax.axvspan(*band,color='#dddddd',alpha=.4,zorder=-1)
    ax.set_xlim(bounds)
    ax.grid(axis='y',alpha=.2)


def figure_profiles():
    """Use the HF calibration block and the LF 30-degree validation block."""
    root=DATA.parent
    rows=[]
    evaluation=load('profiles.csv')
    case='hf-0deg'
    with np.load(root/'report-measurements'/f'{case}-center.npz') as measured:
        ranges=measured['range_m']
        mean=measured['center_codes'][:100].mean(axis=0)
        rows.extend(profile_rows(case,'Oculus',0,ranges,mean))
    path=root/'selected/two-mode-replays/effective_lf_source'/case/'samples.npz'
    with np.load(path) as simulated:
        values=simulated['central_complex'][:100,0].astype(np.complex128)
        rows.extend(profile_rows(case,'WGPU',0,simulated['range_m'],np.abs(values).mean(axis=0)))
    rows.extend(row for row in evaluation if row['case']=='lf-30deg' or
                (row['case']==case and row['source']=='CUDA'))
    for case in ('hf-0deg','lf-30deg'):
        assert {r['source'] for r in rows if r['case']==case}==set(SOURCES)
    with (DATA/'figure-4-profiles.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,rows[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    peak_rows=[]
    for case,role in [('hf-0deg','Calibration'),('lf-30deg','Validation')]:
        gates=list(csv.DictReader((root/'report-measurements'/f'{case}-peaks.csv').open()))
        for gate in gates:
            for source in SOURCES:
                points=[r for r in rows if r['case']==case and r['source']==source and
                        float(gate['gate_min_m'])<=float(r['range_m'])<=float(gate['gate_max_m'])]
                r=max(points,key=lambda row:float(row['mean_magnitude']))
                peak_rows.append(dict(condition=role,case=case,target=gate['target'],source=source,
                                      first_ping=r['first_ping'],last_ping=r['last_ping'],
                                      range_m=r['range_m'],level_db=r['level_db']))
    with (DATA/'figure-4-peaks.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,peak_rows[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(peak_rows)
    return rows


def profile_rows(case,source,first,ranges,amplitude):
    with np.errstate(divide='ignore'):
        levels=20*np.log10(amplitude)
    return [dict(case=case,source=source,first_ping=first,last_ping=first+99,
                 range_m=float(r),mean_magnitude=float(a),level_db=float(y))
            for r,a,y in zip(ranges,amplitude,levels)]


def manuscript_figure():
    rows=figure_profiles()
    peaks=load('peaks.csv')
    settings=json.loads((DATA.parent/'selected/two-mode-fits.json').read_text())['effective_lf_source']['settings']
    checks=json.loads((DATA/'verification.json').read_text())
    cases=('hf-0deg','lf-30deg')
    roles=('Calibration','Validation')
    modes=('HF 2.10 MHz','LF 1.20 MHz')
    angle=(0,30)
    sources=(settings['hf_source_level_db'],settings['lf_source_level_db'])
    fig=plt.figure(figsize=(8.15,7.45),facecolor='white')
    fig.text(.09,.965,'Oculus tank calibration and validation',fontsize=17,weight='bold')
    fig.text(.09,.925,'Calibration used HF 0° and LF 15°. The LF 30° acquisition was reserved for validation.',fontsize=10)
    fig.text(.09,.876,'Shared settings',fontsize=10,weight='bold')
    fig.text(.09,.842,
             f'Receive gain  {settings["sensor_gain"]:.6f}      Rod reflectivity  {settings["rod_reflectivity"]:.8f}      '
             f'Wall reflectivity  {settings["wall_reflectivity"]:.3f}',fontsize=10)
    geometry=json.loads((DATA.parent/'report-cases/proofs/hf-geometry-step1.json').read_text())
    fig.text(.09,.807,
             f'Broadside geometry     Rod center {geometry["hf0_rod_center_distance_m"]:.3f} m from sonar'
             f'     Registered wall echo {geometry["hf_native_targets_m"]["wall"]:.3f} m',fontsize=9)
    handles=[Line2D([],[],label=title,**STYLE[src]) for src,title in zip(SOURCES,LABELS)]
    handles.append(Patch(facecolor='#ebebeb',edgecolor='none',label='Rod scoring interval'))
    fig.legend(handles=handles,loc='upper left',bbox_to_anchor=(.085,.791),ncol=4,
               frameon=False,fontsize=8.6,borderaxespad=0,columnspacing=1.5)
    grid=fig.add_gridspec(2,2,left=.095,right=.98,top=.662,bottom=.253,hspace=.42,wspace=.27)
    for i,case in enumerate(cases):
        x=grid[0,i].get_position(fig).x0
        fig.text(x,.727,roles[i],fontsize=13,weight='bold')
        fig.text(x,.693,f'{modes[i]}  ·  Rod {angle[i]}°  ·  Source {sources[i]:.2f} dB',fontsize=9.1)
        for j,(target,bounds,name) in enumerate([('rod',(.45,.62),'Rod echo'),('wall',(1.54,1.69),'Wall echo')]):
            ax=fig.add_subplot(grid[j,i])
            gate=next(r for r in peaks if r['case']==case and r['target']==target)
            band=(float(gate['gate_min_m']),float(gate['gate_max_m'])) if j==0 else None
            range_panel(ax,rows,case,bounds,band)
            ax.set_ylim((-20,55) if j==0 else (-15,55))
            ax.set_yticks([0,20,40])
            ax.set_title(name,loc='left',fontsize=9.2,pad=2)
            if i==0:
                ax.set_ylabel('Level (dB re 1 code)',fontsize=9)
            if j==1:
                ax.set_xlabel('Slant range (m)',fontsize=9)
            ax.tick_params(labelsize=8.5)
    fig.text(.09,.169,'Validation errors',fontsize=10.5,weight='bold')
    fig.text(.304,.169,'Simulation minus experiment at LF 30°',fontsize=9.5)
    for j,target in enumerate(('rod','wall')):
        w,c=[next(r for r in peaks if r['case']=='lf-30deg' and r['target']==target and r['source']==s)
             for s in ('WGPU','CUDA')]
        y=.131-j*.035
        fig.text(.09,y,target.capitalize(),fontsize=9.5,weight='bold')
        fig.text(.205,y,f'WGPU  {float(w["range_error_mm"]):+.1f} mm,  {float(w["level_error_db"]):+.2f} dB',fontsize=9.5)
        fig.text(.56,y,f'CUDA  {float(c["range_error_mm"]):+.1f} mm,  {float(c["level_error_db"]):+.2f} dB',fontsize=9.5)
    shown=[r for r in checks if r['case'] in cases]
    error=max(r['relative_complex_l2'] for r in shown)
    fig.text(.09,.049,'Both backends place the validation rod closer and predict a weaker echo than measured.',fontsize=9.3,weight='bold')
    fig.text(.09,.014,f'WGPU numerical verification against FP64 gives a maximum relative L2 error of {error*1e5:.2f} × 10⁻⁵ '
             f'(limit {shown[0]["limit"]*1e4:.0f} × 10⁻⁴).',fontsize=8.6)
    return fig


def full_profiles():
    rows=load('profiles.csv')
    fig=plt.figure(figsize=(8.1,8.3),layout='constrained')
    gs=fig.add_gridspec(4,1,height_ratios=[.13,1,1,1])
    legend(fig.add_subplot(gs[0]))
    for i,case in enumerate(CASES):
        ax=fig.add_subplot(gs[i+1])
        range_panel(ax,rows,case,(.10,1.85),(.8,1.2))
        ax.set_title(CONDITIONS[i],loc='left',fontsize=10)
        ax.set_ylabel('Echo level (dB re 1 code)')
        ax.text(1.0,.025,'Background interval',ha='center',va='bottom',
                transform=ax.get_xaxis_transform(),fontsize=8)
        ax.set_xlabel('Slant range (m)')
    for ext in ('png','pdf'):
        meta={'Creator':'POSIM analysis'}
        if ext=='pdf':
            meta['CreationDate']=None
        fig.savefig(DATA/('echo-profiles.'+ext),dpi=195,bbox_inches='tight',metadata=meta)
    plt.close(fig)


if __name__=='__main__':
    full_profiles()
