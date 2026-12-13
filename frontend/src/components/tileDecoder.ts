/** One lazily started decoder per viewer. Sandboxed browsers can refuse
 * worker creation or ImageBitmap transfer. Fall back to native decoding. */
export function tileDecoder(){
  let worker:Worker|null=null,serial=0,disabled=false
  const waiting=new Map<number,(image?:ImageBitmap)=>void>()
  function stop(){
    disabled=true
    worker?.terminate()
    worker=null
    waiting.forEach(resolve=>resolve())
    waiting.clear()
  }
  async function decode(blob:Blob):Promise<ImageBitmap>{
    if(!disabled&&!worker){
      try{
        if(!import.meta.url)throw Error('No module URL')
        worker=new Worker(new URL('./tileDecoder.worker.ts',import.meta.url),{type:'module'})
        worker.onmessage=({data:{id,image}})=>{
          const resolve=waiting.get(id)
          waiting.delete(id)
          if(resolve)resolve(image)
          else image?.close()
        }
        worker.onerror=e=>{e.preventDefault();stop()}
        worker.onmessageerror=stop
      }catch{stop()}
    }
    if(worker){
      const image=await new Promise<ImageBitmap|undefined>(resolve=>{
        const id=++serial
        waiting.set(id,resolve)
        try{worker!.postMessage({id,blob})}catch{stop()}
      })
      if(image)return image
    }
    return createImageBitmap(blob)
  }
  return {decode,dispose:stop}
}
