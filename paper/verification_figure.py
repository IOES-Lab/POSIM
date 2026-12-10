"""Verification and tank measurements from the historical report's three selected cases."""
import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np

DATA = Path(__file__).resolve().parents[1]/'selected'
CASES = ('hf-0deg','lf-15deg','lf-30deg')
CONDITIONS = ('2.10 MHz · 0°','1.20 MHz · 15°','1.20 MHz · 30°')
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


def manuscript_figure(verification_panel):
    rows=load('profiles.csv')
    peaks=load('peaks.csv')
    fig=plt.figure(figsize=(8.7,8.0),layout='constrained')
    gs=fig.add_gridspec(4,1,height_ratios=[1.15,.15,1.,1.])
    top=gs[0].subgridspec(1,2,width_ratios=[1,1.2])
    ax=fig.add_subplot(top[0]);verification_panel(ax)
    ax.set_title('A   Numerical verification · physical model',loc='left',fontsize=10)
    ax.legend(loc='center',bbox_to_anchor=(.48,.52),ncol=1,frameon=False,fontsize=7.2)
    b=fig.add_subplot(top[1])
    colors={'Oculus':'#91a5b1','WGPU':'#00658b','CUDA':'#ba5316'}
    for idx,source in enumerate(SOURCES):
        for ti,target in enumerate(('rod','wall')):
            val=[float(next(r['contrast_db'] for r in peaks if r['case']==c and r['target']==target and r['source']==source)) for c in CASES]
            pos=np.arange(3)*2.8 + ti + (idx-1)*.12
            b.plot(pos,val,marker=('_','o','x')[idx],color=colors[source],lw=0,ms=(9,4.8,5.3)[idx])
    b.set_xticks([.5,3.3,6.1],['HF 0°','LF 15°','LF 30°'])
    b.set_ylabel('Peak above tank background (dB)')
    b.set_xlim(-.5,7.1);b.grid(axis='y',alpha=.2)
    b.set_title('B   Rod (left) and wall (right) contrasts',loc='left',fontsize=10)
    legend(fig.add_subplot(gs[1]))
    for j,(bounds,label) in enumerate([((.45,.62),'Rod region'),((1.54,1.69),'Tank wall')]):
        level=[]
        for c in CASES:
            for s in SOURCES:
                x,y=series(rows,c,s)
                level.extend(y[(x>=bounds[0])&(x<=bounds[1])&np.isfinite(y)])
        ylim=(5*np.floor(min(level)/5),5*np.ceil(max(level)/5))
        rr=gs[j+2].subgridspec(1,3)
        for i,case in enumerate(CASES):
            ax=fig.add_subplot(rr[i])
            gate=next(row for row in peaks if row['case']==case and row['target']=='rod')
            band=(float(gate['gate_min_m']),float(gate['gate_max_m'])) if j==0 else None
            range_panel(ax,rows,case,bounds,band)
            ax.set_ylim(ylim)
            ax.set_title(f'{chr(67+3*j+i)}   {CONDITIONS[i]}',loc='left',fontsize=9.8)
            ax.set_xlabel('Slant range (m)')
            if i==0:
                ax.set_ylabel(f'{label} level (dB re 1 code)')
    return fig


def full_profiles():
    rows=load('profiles.csv')
    fig=plt.figure(figsize=(8.1,8.3),layout='constrained')
    gs=fig.add_gridspec(4,1,height_ratios=[.13,1,1,1])
    legend(fig.add_subplot(gs[0]))
    for i,case in enumerate(CASES):
        ax=fig.add_subplot(gs[i+1])
        range_panel(ax,rows,case,(.10,1.85),(.8,1.2))
        ax.set_title(CONDITIONS[i]+(' · HF calibration repeat' if i==0 else ' · fixed-parameter transfer'),loc='left',fontsize=10)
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
