"""Beta 3: verify a short backward-propagated bridge between two trusted endpoints."""
import contextlib,tempfile
from pathlib import Path
import tracking140 as tr

def mask_iou(a,b):
    _,np=tr.libraries()
    if a is None or b is None or a.shape!=b.shape:return 0.
    return float(np.count_nonzero(a&b))/max(1,int(np.count_nonzero(a|b)))

def verify_bridge(images,masks,old_mask,prompt,sensitivity):
    """Images are in reverse chronological order. Reject any cut, bad mask or identity break."""
    from sam140 import describe,overlap,scene_change
    from identity_beta2 import Guard
    if len(images)!=len(masks) or len(images)<3:return None
    h,w=images[0].shape[:2];guard=Guard(w,h,sensitivity);boxes=[]
    for i,(image,mask) in enumerate(zip(images,masks)):
        if i and scene_change(images[i-1],image):return None
        box,reason=guard.accept(image,mask,manual=i==0)
        if box is None:return None
        if i==0 and overlap(box,prompt)<.25:return None
        boxes.append(box)
    # The reverse pass must agree with the old accepted mask, not just its rough location.
    if mask_iou(masks[-1],old_mask)<.55:return None
    return list(reversed(boxes[1:-1]))

def recover(predictor,torch,device,images,old_mask,prompt,sensitivity,cancel):
    from sam140 import mask_array
    cv,np=tr.libraries()
    if len(images)<3 or len(images)>17:return None
    h,w=images[0].shape[:2]
    with tempfile.TemporaryDirectory(prefix='wehat-reverse-') as folder:
        for i,image in enumerate(images):
            if cancel.is_set():raise tr.Cancelled()
            if not cv.imwrite(str(Path(folder)/f'{i:05d}.jpg'),cv.cvtColor(image,cv.COLOR_RGB2BGR),[cv.IMWRITE_JPEG_QUALITY,96]):raise OSError('Could not write reverse analysis frame.')
        autocast=torch.autocast('cuda',dtype=torch.bfloat16) if device=='cuda' and torch.cuda.is_bf16_supported() else contextlib.nullcontext()
        state=None
        try:
            with torch.inference_mode(),autocast:
                state=predictor.init_state(video_path=folder,offload_video_to_cpu=True,offload_state_to_cpu=True,async_loading_frames=False)
                x,y,bw,bh=prompt
                predictor.add_new_points_or_box(state,frame_idx=0,obj_id=1,box=np.array([x,y,x+bw,y+bh],dtype=np.float32))
                masks=[]
                for idx,ids,logits in predictor.propagate_in_video(state,start_frame_idx=0):
                    if cancel.is_set():raise tr.Cancelled()
                    if idx!=len(masks) or idx>=len(images) or list(ids)!=[1]:return None
                    masks.append(mask_array(logits[0],(h,w)))
                return verify_bridge(images,masks,old_mask,prompt,sensitivity)
        finally:
            if state is not None:predictor.reset_state(state)
