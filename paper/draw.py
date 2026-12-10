"""Rebuild the six SoftwareX manuscript figures from the included data."""
import csv
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from matplotlib.patches import FancyBboxPatch
import numpy as np

root = Path(__file__).resolve().parent
out = root/'figures'
out.mkdir(exist_ok=True)
data = root/'data'
palette = ('#006585','#C55925','#5A538C')
ink = '#18323F'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.labelcolor':ink,'text.color':ink,
                     'axes.titlecolor':ink,'axes.titleweight':'bold','axes.spines.right':False,
                     'axes.spines.top':False,'pdf.fonttype':42,'svg.fonttype':'none'})
def save(fig,n):
    for ext in ('png','pdf'):
        fig.savefig(out/f'figure-{n}.{ext}',dpi=205,bbox_inches='tight',pad_inches=.08,
                    metadata=({'Creator':'POSIM paper figure renderer','CreationDate':None} if ext=='pdf' else {'Creator':'POSIM paper figure renderer'}))
    plt.close(fig)
def diagram():
    fig,ax=plt.subplots(figsize=(8,4.5))
    fig.subplots_adjust(.01,.01,.99,.99)
    ax.set(xlim=(0,10),ylim=(0,7)); ax.axis('off')
    return fig,ax
def box(ax,x,y,w,h,title,sub,accent=False):
    color = '#deeff1' if accent else '#f4f6f6'
    ax.add_patch(FancyBboxPatch((x-w/2,y-h/2),w,h,boxstyle='round,pad=0.02,rounding_size=.08',
                 linewidth=.85,facecolor=color,edgecolor='#74939E'))
    ax.text(x,y+.13,title,ha='center',va='center',weight='bold',fontsize=10)
    ax.text(x,y-.17,sub,ha='center',va='center',fontsize=8)
def arrow(ax,x,y,xx,yy):
    ax.annotate('',(xx,yy),(x,y),arrowprops={'arrowstyle':'-|>','color':'#476675','lw':1,'shrinkA':0,'shrinkB':0})
def pipeline():
    fig,ax=diagram()
    box(ax,5,6.51,5.3,.8,'Scene samples from Gazebo','Range, surface normal, reflectivity and ray geometry',True)
    box(ax,2.4,5.03,4.2,.86,'Default model','Ray amplitudes and speckle  ·  8 × 8')
    box(ax,2.4,3.75,4.2,.86,'Frequency synthesis','Travel-time phase and Hamming window  ·  64')
    box(ax,7.6,4.4,4.3,1.04,'Physical receive model','Integrate illuminated cells by frequency  ·  8 × 8')
    arrow(ax,4.04,6.09,2.58,5.49);arrow(ax,6.02,6.09,7.52,4.95)
    arrow(ax,2.4,4.58,2.4,4.21)
    box(ax,5,2.49,5.65,.84,'Receive-beam mixing','Real and imaginary matrix products  ·  16 × 16',True)
    arrow(ax,2.4,3.29,3.3,2.94);arrow(ax,7.6,3.84,6.68,2.94)
    box(ax,5,1.29,6.3,.82,'Exact-length Fourier transform','Radix-2 at power-of-two lengths ≤4,096  ·  Bluestein otherwise')
    arrow(ax,5,2.05,5,1.73);arrow(ax,5,.86,5,.48)
    ax.text(5,.22,'Readback and model-specific scaling → complex pressure by beam and range',ha='center',weight='bold',fontsize=9.4)
    save(fig,1)
def architecture():
    fig,ax=diagram()
    box(ax,5,6.46,6.8,.79,'Gazebo sonar sensor  ·  C++','Render thread captures geometry; compute thread consumes the newest frame',True)
    box(ax,5,5.15,8.1,.9,'ComputeBackend factory','Explicit selection or automatic probe in order: CUDA → WGPU → CPU')
    arrow(ax,5,6.04,5,5.64)
    for x,title,sub in [(1.65,'CUDA','NVIDIA  ·  default model'),(5,'WGPU adapter','C ABI to Rust'),(8.35,'Simplified CPU','C++ / OpenCV  ·  default model')]:
        box(ax,x,3.75,2.99,.89,title,sub,x==5)
        arrow(ax,x,4.68,x,4.23)
    box(ax,5,2.42,4.1,.86,'sonar_wgpu static library','CMake builds the Rust crate with Cargo')
    arrow(ax,5,3.28,5,2.88)
    box(ax,5,1.2,4.5,.87,'WGSL compute shaders','Metal, Vulkan or DirectX 12',True)
    arrow(ax,5,1.97,5,1.67)
    ax.text(5,.24,'Each backend returns the same beam × range pressure array to the sensor.',ha='center',fontsize=9.1)
    save(fig,2)
def edges(x):
    x=np.asarray(x,dtype=float)
    return np.r_[x[0]-(x[1]-x[0])/2,(x[1:]+x[:-1])/2,x[-1]+(x[-1]-x[-2])/2]
def fan(ax,angles,ranges,power,limits,cmap="inferno"):
    a,r=np.meshgrid(edges(angles),np.maximum(0,edges(ranges)),indexing='ij')
    level=10*np.log10(power,where=power>0,out=np.full(power.shape,-np.inf))
    pc=ax.pcolormesh(r*np.sin(a),r*np.cos(a),np.maximum(level,limits[0]),cmap=cmap,norm=Normalize(*limits),shading='flat',rasterized=True)
    ax.set(aspect='equal',xlabel='Cross-range (m)',ylabel='Forward range (m)')
    return pc
def tanks():
    z=np.load(data/'p900-mean-power.npz')
    fig,ax=plt.subplots(2,2,figsize=(7.6,5.8),layout='constrained')
    ax[0,0].imshow(plt.imread(data/'p900-camera.png'));ax[0,0].axis('off')
    ax[0,0].set_title('A   Gazebo tank')
    for a,k,title in [(ax[0,1],'cpu','B   Simplified CPU'),(ax[1,0],'vulkan','C   WGPU · Vulkan'),(ax[1,1],'cuda','D   CUDA')]:
        limits=(-35,30) if k=='cpu' else (35,100)
        pc=fan(a,z['receiver'],z['ranges'],z[k],limits,'cividis' if k=='cpu' else 'inferno')
        a.set_title(title)
        if k=='cpu':
            fig.colorbar(pc,ax=a,shrink=.9,label='CPU echo level (dB)',ticks=[-35,-20,0,15,30])
        if k=='cuda':
            fig.colorbar(pc,ax=list(ax[1]),shrink=.9,label='GPU echo level (dB)',ticks=[35,50,65,80,100])
    save(fig,3)
def verification_panel(ax):
    rows=list(csv.DictReader((data/'fp64.csv').open()))
    for i,(key,title) in enumerate([('Apple','Metal · M3 Max'),('RTX 3060','Vulkan · RTX 3060'),('Quadro','Vulkan · Quadro RTX 3000')]):
        subset=[r for r in rows if key in r['adapter']]
        assert len(subset)==2
        y=[float(next(r for r in subset if r['scene']==scene)['max_l2_frames_0_1'])*1e6 for scene in ('bed','bed-block')]
        ax.plot(np.arange(2)+(i-1)*.09,y,'o',color=palette[i],ms=7+i*.5,label=title)
    ax.set(xlim=(-.35,1.35),yscale='log',ylim=(.32,38),xticks=(0,1),xticklabels=('Sloping bed','Bed with block'),ylabel='Relative complex L2 error (×10⁻⁶)')
    ax.axhline(30,color='#666',ls='--',lw=1);ax.text(1.32,26,'Release limit',ha='right',va='top',fontsize=8)
    ax.legend(loc='center',bbox_to_anchor=(.5,.46),frameon=False,ncol=2,fontsize=8)
    ax.grid(axis='y',alpha=.2)
def fp64():
    from verification_figure import manuscript_figure
    fig = manuscript_figure(verification_panel)
    save(fig,4)
def latency():
    rows=list(csv.DictReader((data/'latency.csv').open()))
    fig,axs=plt.subplots(1,2,figsize=(8.5,3.6),layout='constrained',sharey=True)
    groups=[[('Metal','Apple','WGPU / Metal'),('CPU','Apple','Simplified CPU')],
            [('Vulkan','Quadro','WGPU / Vulkan · Windows'),('CUDA','Quadro','CUDA · WSL 2'),('CPU','i7-10850H','Simplified CPU · WSL 2')]]
    for j,(a,spec) in enumerate(zip(axs,groups)):
        for api,device,title in spec:
            t=sorted((r for r in rows if r['graphics_api']==api and device in r['adapter']),key=lambda r:int(r['configured_rays']))
            assert len(t)==4
            v=np.array([float(r['median_ms']) for r in t]); q=np.array([float(r['p95_ms']) for r in t])
            color=palette[{'CPU':1,'CUDA':2}.get(api,0)]
            a.vlines(np.arange(4),v,q,color=color,alpha=.7,linewidth=1.6)
            a.plot(np.arange(4),q,'_',ms=7,color=color)
            a.plot(np.arange(4),v,'o-',color=color,lw=1.4,ms=4,label=title)
        a.set_xticks(range(4),['30 / 3','100 / 10','300 / 30','600 / 60'])
        a.set(xlabel='Computed elevation rows (CPU / GPU)',yscale='log',ylim=(.8,100))
        a.grid(axis='y',which='both',alpha=.16);a.legend(frameon=False,fontsize=8,loc='upper left')
        a.set_title(('A   Apple M3 Max · macOS','B   Quadro RTX 3000 / Core i7-10850H')[j])
    axs[0].set_ylabel('Compute time per ping (ms)')
    save(fig,5)
def seabed():
    z=np.load(data/'bed-mean-power.npz')
    fig,ax=plt.subplots(1,2,figsize=(7.4,3.1),layout='constrained')
    for a,k,title in zip(ax,('bed','bed-block'),('A   Sloping bed','B   Same bed with block')):
        pc=fan(a,z['receiver'],z['ranges'],z[k],(0,61));a.set_title(title)
    fig.colorbar(pc,ax=ax,shrink=.85,label='Echo level (dB)')
    save(fig,6)
if __name__=='__main__':
    for draw in (pipeline,architecture,tanks,fp64,latency,seabed):
        draw()
