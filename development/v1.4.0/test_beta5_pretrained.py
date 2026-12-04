"""Exercise the actual pinned SAM checkpoint through both Beta 5 conditioning paths."""
import pathlib,sys,tempfile,threading,json
root=pathlib.Path(sys.argv[1]).resolve();sys.path.insert(0,str(root))
import cv2 as cv,numpy as np
import tracking140 as tr,sam140 as sam,recovery_beta5 as r
cv.setNumThreads(2);W,H=320,180
images=[]
for i in range(5):
    image=np.full((H,W,3),(30,70,95),np.uint8);x=130+2*i;y=65
    cv.rectangle(image,(x,y),(x+31,y+48),(220,52,30),-1)
    cv.circle(image,(x+16,y+11),9,(250,220,165),-1)
    cv.line(image,(x+5,y+30),(x+26,y+43),(60,35,25),3)
    images.append(image)
with tempfile.TemporaryDirectory() as td:
    clip=pathlib.Path(td)/'source.mp4';clip.write_bytes(b'fixture')
    opt=dict(tr.DEFAULT,mode=sam.MODE,model=str(pathlib.Path(sys.argv[2]).resolve()),gpu=False)
    spec=tr.spec(clip,0,.5,W,H,opt,[130/W,65/H,162/W,114/H])
    predictor,torch,device=sam.runtime(spec);cancel=threading.Event()
    with r.frame_folder(images,cancel) as folder:
        masks=r.propagate(predictor,torch,device,images,folder,cancel,box=(130,65,32,49))
    assert len(masks)==5 and all(sam.describe(im,m) is not None for im,m in zip(images,masks))
    reverse=list(reversed(images))
    with r.frame_folder(reverse,cancel) as folder:
        back=r.propagate(predictor,torch,device,reverse,folder,cancel,mask=masks[-1])
    assert len(back)==5 and all(sam.describe(im,m) is not None for im,m in zip(reverse,back))
    agreement=r.mask_iou(back[-1],masks[0]);assert agreement>=.55,agreement
    print(json.dumps({'actual_pretrained_beta5_forward_reverse':True,'device':device,'frames_each':5,'endpoint_mask_iou':round(agreement,3)}))
