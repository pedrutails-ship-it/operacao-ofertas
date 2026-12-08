import cv2, numpy as np, sys, subprocess
src,dst=sys.argv[1],sys.argv[2]
cap=cv2.VideoCapture(src); fps=cap.get(5); W=int(cap.get(3)); H=int(cap.get(4))
RX0,RX1,RY0,RY1=30,410,870,995
def box(fr):
    g=cv2.cvtColor(fr[RY0:RY1,RX0:RX1],cv2.COLOR_BGR2GRAY)
    d=(g<22)
    rows=np.where(d.mean(1)>0.55)[0]
    if len(rows)<15: return None
    y0,y1=rows.min(),rows.max()
    cols=np.where(d[y0:y1+1].mean(0)>0.55)[0]
    if len(cols)<100: return None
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
