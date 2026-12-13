// Transfer decoded pixels without copying them back through JS arrays.
type Job={id:number;blob:Blob}
self.onmessage=async({data:{id,blob}}:MessageEvent<Job>)=>{
  try{
    const image=await createImageBitmap(blob)
    self.postMessage({id,image},{transfer:[image]})
  }catch{
    self.postMessage({id})
  }
}
export {}
