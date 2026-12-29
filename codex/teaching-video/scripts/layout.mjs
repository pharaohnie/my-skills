// Screen-space text safety checks. No renderer or npm dependency.
export class Layout {
  constructor(width,height,fps,frames,gap=6){
    if(![width,height,fps,frames].every(n=>Number.isFinite(n)&&n>0)||!Number.isInteger(frames)||!(Number.isFinite(gap)&&gap>=0))throw Error('invalid layout settings')
    Object.assign(this,{width,height,fps,frames,gap})
    this.index=-1; this.metrics=new Map();this.issues=new Map();this.counts={text:0,art:0}
  }
  begin(frame){
    if(frame!==this.index+1||frame>=this.frames)throw Error('missing or duplicate frame '+frame)
    this.index=frame;this.items=[]
  }
  issue(pair){
    let a=this.issues.get(pair)||[]
    if(a.length&&a.at(-1)[1]+1>=this.index)a.at(-1)[1]=this.index
    else a.push([this.index,this.index])
    this.issues.set(pair,a)
  }
  box(id,kind,x,y,w,h,m={a:1,b:0,c:0,d:1,e:0,f:0},allow=[]){
    if(!id||!['text','art'].includes(kind)||!this.items||![x,y,w,h].every(Number.isFinite)||w<=0||h<=0)throw Error('invalid box '+id)
    const {a,b,c,d,e,f}=m
    let X=a*(x+w/2)+c*(y+h/2)+e,Y=b*(x+w/2)+d*(y+h/2)+f
    let u=(Math.abs(a*w)+Math.abs(c*h))/2,v=(Math.abs(b*w)+Math.abs(d*h))/2
    if(![X,Y,u,v].every(Number.isFinite)||!u||!v)throw Error('invalid transform '+id)
    let p={id,kind,l:X-u,r:X+u,t:Y-v,b:Y+v,allow}
    if(kind==='text'&&(p.l<0||p.t<0||p.r>this.width||p.b>this.height))this.issue(id+' / viewport')
    for(const q of this.items){
      if(kind==='art'&&q.kind==='art')continue
      const g=this.gap
      if(p.r+g<=q.l||q.r+g<=p.l||p.b+g<=q.t||q.b+g<=p.t)continue
      if(kind!==q.kind&&(allow.includes(q.id)||q.allow.includes(id)))continue
      this.issue(q.id+' / '+id)
    }
    this.items.push(p);this.counts[kind]++
  }
  text(ctx,id,value,x,y,pad=1,allow=[]){
    const key=[ctx.font,ctx.textAlign,ctx.textBaseline,ctx.direction,ctx.letterSpacing,value].join('\n')
    let m=this.metrics.get(key)
    if(!m){m=ctx.measureText(value);this.metrics.set(key,m)}
    const {actualBoundingBoxLeft:l,actualBoundingBoxRight:r,actualBoundingBoxAscent:a,actualBoundingBoxDescent:d}=m
    this.box(id,'text',x-l-pad,y-a-pad,l+r+2*pad,a+d+2*pad,ctx.getTransform(),allow)
  }
  finish(){
    if(this.index+1!==this.frames||!this.counts.text||!this.counts.art)throw Error('incomplete frame or layer coverage')
    let conflicts=[]
    for(let [pair,spans] of this.issues)for(let [first,last] of spans)conflicts.push({pair,first,last,seconds:[first/this.fps,last/this.fps]})
    return {frames:this.frames,fps:this.fps,gap:this.gap,counts:this.counts,conflicts,ok:!conflicts.length}
  }
}
