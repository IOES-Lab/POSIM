"""Plot only the four main configurations. Data are real production replay peaks."""
import csv
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

folder=Path(__file__).resolve().parent
with (folder/'verified-peaks.csv').open() as f:
    data=list(csv.DictReader(f))
fig,axes=plt.subplots(1,3,figsize=(11.4,4.7),sharey=True)
colors={'rod':'#005D80','wall':'#B45219'}
names=('A','B','C','R')
for ax,case,header in zip(axes,('hf-0deg','lf-15deg','lf-30deg'),
                          ('HF 0° calibration','LF 15° calibration','LF 30° evaluation')):
    split='validation' if case=='lf-30deg' else 'calibration'
    if case=='hf-0deg': ax.axhspan(-3,3,color='#e4f0e7',zorder=0)
    ax.axhline(0,lw=1,color='#39434b')
    for target in colors:
        for backend,marker in [('WGPU','o'),('CUDA','x')]:
            rows={r['candidate']:float(r['error_db']) for r in data if
                  (r['case'],r['target'],r['split'],r['backend'])==(case,target,split,backend)}
            x=[i for i,key in enumerate(names) if key in rows]
            y=[rows[names[i]] for i in x]
            if backend=='WGPU':
                ax.plot(x,y,marker=marker,lw=1.4,color=colors[target],ms=5)
            else:
                ax.scatter(np.array(x)+.075,y,marker=marker,s=42,color=colors[target],zorder=5)
    ax.set_xticks(range(4),['Original','Equal','LF ×3','Refined'],rotation=18)
    ax.set_xlim(-.28,3.32);ax.set_ylim(-8.1,5.1)
    ax.set_title(header,fontsize=12,loc='left',fontweight='bold')
    ax.spines[['top','right']].set_visible(False)
    ax.grid(axis='y',alpha=.18)
axes[0].set_ylabel('Simulated minus measured peak level (dB)')
items=[Line2D([],[],color=col,label=name.capitalize(),lw=2) for name,col in colors.items()]
items+=[Line2D([],[],color='#36434d',marker=m,lw=0,label=name) for name,m in [('WGPU','o'),('CUDA','x')]]
fig.legend(handles=items,loc='upper left',bbox_to_anchor=(.07,.90),ncol=4,frameon=False)
fig.text(.08,.945,'Rod and wall calibration with source levels held fixed',weight='bold',size=17)
fig.text(.08,.035,'HF source 170.00 dB   ·   LF source 170.75 dB   ·   Shading shows the ±3 dB HF calibration limit.')
fig.subplots_adjust(top=.71,bottom=.2,left=.08,right=.985,wspace=.20)
fig.savefig(folder/'sensitivity.png',dpi=175)
fig.savefig(folder/'sensitivity.pdf')
