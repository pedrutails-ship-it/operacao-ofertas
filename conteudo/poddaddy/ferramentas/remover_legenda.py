import cv2, numpy as np, sys, subprocess
src,dst=sys.argv[1],sys.argv[2]
cap=cv2.VideoCapture(src); fps=cap.get(5); W=int(cap.get(3)); H=int(cap.get(4))
RX0,RX1,RY0,RY1=10,560,865,995
# opcional: argv[3]=centro y da caixa (padrão 935). Ex.: 887 para caixa em ~854-920
CY=int(sys.argv[3]) if len(sys.argv)>3 else 935
RY0,RY1=CY-70,CY+60
CL0,CL1=CY-59,CY+51
def maxrun(row):
    # maior sequência contínua de True na linha
    r=np.concatenate(([0],row.astype(np.int8),[0]))
    dd=np.diff(r); st=np.where(dd==1)[0]; en=np.where(dd==-1)[0]
    return (en-st).max() if len(st) else 0
def box(fr):
    """Acha a caixa preta da legenda: linhas com uma faixa escura contínua >= 90px,
    agrupadas em bloco contínuo que passa pela faixa típica da legenda (y 900-975)."""
    g=cv2.cvtColor(fr[RY0:RY1,RX0:RX1],cv2.COLOR_BGR2GRAY)
    d=(g<22).astype(np.uint8)
    # fecha os buracos das letras brancas dentro da caixa
    d=cv2.morphologyEx(d,cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_RECT,(25,11))).astype(bool)
    good=np.array([maxrun(r)>=40 for r in d])
    if good.sum()<15: return None
    # bloco contínuo de linhas boas mais próximo do centro típico (y=935)
    idx=np.where(good)[0]; groups=np.split(idx,np.where(np.diff(idx)>2)[0]+1)
    c=CY-RY0
    grp=min(groups,key=lambda gr: 0 if gr[0]<=c<=gr[-1] else min(abs(gr[0]-c),abs(gr[-1]-c)))
    if len(grp)<15: return None
    y0,y1=grp[0],grp[-1]
    if y1-y0>80:   # fundo escuro grudado na caixa: limita à faixa da legenda
        y0,y1=max(y0,CL0-RY0),min(y1,CL1-RY0)
    h=y1-y0+1
    cols=np.where(d[y0:y1+1].sum(0)>=min(25,0.6*h))[0]
    if len(cols)<40: return None
    return (RX0+cols.min(),RY0+y0,RX0+cols.max(),RY0+y1)
p=subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","bgr24","-s",f"{W}x{H}","-r",str(fps),"-i","-",
  "-c:v","libx264","-crf","16","-preset","slow","-pix_fmt","yuv420p","-movflags","+faststart",dst],stdin=subprocess.PIPE)
last=None; miss=0; log=[]
while True:
    ok,fr=cap.read()
    if not ok: break
    b=box(fr)
    if b: last=b; miss=0
    else:
        miss+=1
        if miss>6: last=None
    if last:
        x0,y0,x1,y1=last; pad=5
        m=np.zeros((H,W),np.uint8); m[y0-pad:y1+pad+1,x0-pad:x1+pad+1]=255
        fr=cv2.inpaint(fr,m,4,cv2.INPAINT_NS)
        sub=fr[y0-pad-4:y1+pad+5,x0-pad-4:x1+pad+5]
        fr[y0-pad-4:y1+pad+5,x0-pad-4:x1+pad+5]=cv2.GaussianBlur(sub,(0,0),2)
    log.append(1 if last else 0)
    p.stdin.write(fr.tobytes())
p.stdin.close(); p.wait()
print("frames com legenda tratada:",sum(log),"/",len(log))
