import * as THREE from 'three'
import { assetUrl } from '../api'
import { detailGrid, longitudeNear, globeOpticalSource, tileSpacing } from './imageryLod'
import type { AtlasCatalog } from '../types'
import { planetView } from './planetView'
import { tileDecoder } from './tileDecoder'
import { imageryTilePath } from './imageryTiles'

type DetailState={catalog:AtlasCatalog|null|undefined;topography:boolean;remoteDetail?:boolean;localMaxLevel?:number;overviewLevel?:number}
class TileUnavailable extends Error{
  constructor(readonly retryable:boolean){super('Tile unavailable')}
}
export type DetailStatus={source:string;sourceId:string;displayedSource:string;zoom:number;ready:number;total:number;fallback:number;preview:boolean;spacing:number;limited:boolean;offline:boolean}

/** One bounded composed texture projected into the connected planet's UVs.
 * Local overview automatically gives way to CTX/HiRISE on close zoom.
 */
export function globeImagery(material:THREE.MeshStandardMaterial,camera:THREE.PerspectiveCamera,
  renderer:THREE.WebGLRenderer,getState:()=>DetailState,render:()=>void,
  status:(s:DetailStatus|null)=>void){
  const uniforms={
    detailMap:{value:null as THREE.Texture|null},detailBounds:{value:new THREE.Vector4()},
    detailEnabled:{value:0},
    previousMap:{value:null as THREE.Texture|null},previousBounds:{value:new THREE.Vector4()},
    previousEnabled:{value:0},detailBlend:{value:1},
  }
  material.onBeforeCompile=shader=>{
    Object.assign(shader.uniforms,uniforms)
    shader.fragmentShader=`uniform sampler2D detailMap;
      uniform vec4 detailBounds;
      uniform float detailEnabled;
      uniform sampler2D previousMap;
      uniform vec4 previousBounds;
      uniform float previousEnabled;
      uniform float detailBlend;
      vec4 marsImage(sampler2D image, vec4 bounds, vec2 uv) {
        float dx = mod(uv.x - bounds.x + 1.0, 1.0);
        vec2 localUv = vec2(dx / bounds.z, (uv.y - bounds.y) / bounds.w);
        if (localUv.x < 0.0 || localUv.x > 1.0 || localUv.y < 0.0 || localUv.y > 1.0)
          return vec4(0.0);
        vec4 color = texture2D(image, localUv);
        vec2 edge = min(localUv, 1.0 - localUv);
        color.a *= smoothstep(0.0, 0.008, min(edge.x, edge.y));
        return color;
      }
    `+shader.fragmentShader
    shader.fragmentShader=shader.fragmentShader.replace('#include <map_fragment>',`#include <map_fragment>
      #ifdef USE_MAP
      if (detailEnabled > 0.5) {
        if (previousEnabled > 0.5) {
          vec4 previous = marsImage(previousMap, previousBounds, vMapUv);
          diffuseColor.rgb = mix(diffuseColor.rgb, previous.rgb, previous.a);
        }
        vec4 detail = marsImage(detailMap, detailBounds, vMapUv);
        diffuseColor.rgb = mix(diffuseColor.rgb, detail.rgb, detail.a * detailBlend);
      }
      #endif`)
  }
  material.customProgramCacheKey=()=>'mars-auto-photo-atlas-v4'
  material.needsUpdate=true
  let disposed=false,generation=0,key='',frame=0,current:THREE.CanvasTexture|null=null
  let timer=0
  let cancelRetry:(()=>void)|undefined
  function waitForRetry(delay:number){
    return new Promise<void>(resolve=>{
      const timeout=window.setTimeout(resolve,delay)
      cancelRetry=()=>{clearTimeout(timeout);resolve()}
    })
  }
  let transitionFrame=0,previous:THREE.CanvasTexture|null=null
  const reducedMotion=window.matchMedia('(prefers-reduced-motion: reduce)')
  function finishTransition(){
    cancelAnimationFrame(transitionFrame);transitionFrame=0
    uniforms.detailBlend.value=1;uniforms.previousEnabled.value=0
    uniforms.previousMap.value=null;previous?.dispose();previous=null
  }
  function transition(){
    if(reducedMotion.matches){finishTransition();return}
    const start=performance.now()
    function step(now:number){
      if(disposed)return
      const t=Math.min(1,(now-start)/280)
      uniforms.detailBlend.value=t*t*(3-2*t)
      if(t<1)transitionFrame=requestAnimationFrame(step)
      else finishTransition()
      render()
    }
    transitionFrame=requestAnimationFrame(step)
  }
  type Grid=NonNullable<ReturnType<typeof detailGrid>>
  let active:{key:string;grid:Grid;source:string;zoom:number;topography:boolean}|null=null
  // A camera move cancels composition, not useful downloads shared by views.
  const abort=new AbortController()
  const decoder=tileDecoder()
  let imageBytes=0
  const images=new Map<string,ImageBitmap>()
  const pending=new Map<string,Promise<ImageBitmap>>()
  const controllers=new Map<string,AbortController>()
  async function loadImage(cacheKey:string,id:number):Promise<ImageBitmap>{
    if(disposed||id!==generation)throw Error('Obsolete view')
    const cached=images.get(cacheKey)
    if(cached){images.delete(cacheKey);images.set(cacheKey,cached);return cached}
    const existing=pending.get(cacheKey)
    if(existing)return existing
    if(pending.size>=6){
      await Promise.race([...pending.values()].map(request=>request.catch(()=>null)))
      return loadImage(cacheKey,id)
    }
    const controller=new AbortController()
    const timeout=window.setTimeout(()=>controller.abort(),15000)
    controllers.set(cacheKey,controller)
    const request=(async()=>{
      const path=cacheKey.startsWith('viking-local/')
        ?'/api/globe/imagery/'+cacheKey.slice('viking-local/'.length)
        :imageryTilePath(cacheKey)
      // A previously accepted wrong upstream image may still be HTTP-fresh.
      // Revalidate remote entries; the bounded ImageBitmap/server caches remain.
      const response=await fetch(assetUrl(path),{signal:controller.signal,
        cache:cacheKey.startsWith('viking-local/')?'default':'no-cache'})
      if(!response.ok)throw new TileUnavailable(response.status===429||response.status===503||response.status===504)
      const image=await decoder.decode(await response.blob())
      if(disposed){image.close();throw Error('Viewer disposed')}
      images.set(cacheKey,image)
      imageBytes+=image.width*image.height*4
      while(images.size>192||imageBytes>96*1024*1024){
        const [oldest,bitmap]=images.entries().next().value!
        imageBytes-=bitmap.width*bitmap.height*4
        bitmap.close();images.delete(oldest)
      }
      return image
    })()
    pending.set(cacheKey,request)
    try{return await request}finally{clearTimeout(timeout);pending.delete(cacheKey);controllers.delete(cacheKey)}
  }
  async function update(){
    if(disposed)return
    const state=getState(),region=planetView(camera)
    if(!region||state.topography||(!state.catalog&&state.localMaxLevel===undefined)){
      cancelRetry?.();generation++;key='';active=null;finishTransition()
      uniforms.detailEnabled.value=0;status(null);render();return
    }
    const wanted=Math.max(0,Math.ceil(Math.log2(renderer.domElement.width*360/(Math.max(.000001,region.east-region.west)*512))))
    const local=state.localMaxLevel===undefined?null:{id:'viking-local',title:'Viking · local mosaic',
      matrices:Array.from({length:(state.localMaxLevel??5)+1},(_,i)=>String(i)),
      max_useful_zoom:state.localMaxLevel??5,note:'Official colorized browse, not true-color',source:'NASA Ames / USGS'}
    const autoHD=state.remoteDetail!==false
    const source=globeOpticalSource(state.catalog?.tiles??[],wanted,region.lon,region.lat,local,autoHD)
    if(!source){cancelRetry?.();generation++;key='';active=null;finishTransition();uniforms.detailEnabled.value=0;status(null);render();return}
    // The base texture already covers this entire level. Rebuilding it
    // tile-by-tile wastes downloads, canvas copies and GPU uploads.
    if(source.id==='viking-local'&&wanted<=(state.overviewLevel??-1)){
      const overviewKey='overview:'+state.overviewLevel
      if(key===overviewKey)return
      cancelRetry?.();generation++;key=overviewKey;active=null
      controllers.forEach(controller=>controller.abort())
      finishTransition();current?.dispose();current=null
      uniforms.detailEnabled.value=0;uniforms.detailMap.value=null
      status({source:source.title,sourceId:source.id,displayedSource:source.id,zoom:state.overviewLevel!,
        ready:1,total:1,fallback:0,preview:false,offline:false,limited:false,spacing:tileSpacing(state.overviewLevel!,region.lat)})
      render();return
    }
    const sourceMax=source.max_useful_zoom??source.matrices.length-1
    let zoom=Math.min(wanted,sourceMax)
    let grid=detailGrid(region.lon,region.south,region.north,region.west,region.east,zoom)
    while(!grid&&zoom>0){zoom--;grid=detailGrid(region.lon,region.south,region.north,region.west,region.east,zoom)}
    if(!grid)return
    // Keep a stable atlas while the viewport remains inside its prefetched rim.
    // Rebuilding on every tile-boundary crossing caused partial atlases to
    // repeatedly replace each other, discarding their only remaining fallback.
    // A displayed atlas may differ from the one currently loading. Returning
    // to its bounds must supersede the pending view before it can publish.
    if(active&&active.key===key&&active.source===source.id&&active.zoom===zoom&&active.topography===state.topography){
      const west=longitudeNear(active.grid.west+active.grid.longitudeSpan/2,region.lon)-active.grid.longitudeSpan/2
      const inset=180/2**zoom*.25
      if(region.west>=west+inset&&region.east<=west+active.grid.longitudeSpan-inset
        &&region.south>=active.grid.south+inset&&region.north<=active.grid.south+active.grid.latitudeSpan-inset)return
    }
    const step=180/2**zoom
    grid=detailGrid(region.lon,Math.max(-90,region.south-step),Math.min(90,region.north+step),
      region.west-step,region.east+step,zoom)??grid
    const nextKey=[source.id,zoom,grid.west,grid.south,grid.width,grid.height].join(':')
    if(nextKey===key)return
    cancelRetry?.();key=nextKey
    const signal=abort.signal,id=++generation
    const required=new Set(grid.tiles.map(tile=>`${source.id}/${zoom}/${tile.y}/${tile.x}`))
    const previewZoom=Math.max(0,zoom-3)
    const previewGrid=previewZoom<zoom
      ?detailGrid(region.lon,region.south,region.north,region.west,region.east,previewZoom):null
    previewGrid?.tiles.forEach(tile=>required.add(`${source.id}/${previewZoom}/${tile.y}/${tile.x}`))
    // Only obsolete offscreen downloads are cancelled. Overlap stays in flight.
    // Otherwise six slow requests from a distant view can block the new centre.
    controllers.forEach((controller,tile)=>{if(!required.has(tile))controller.abort()})
    // Preserve all 512 samples at CTX's native limit without allocating a
    // giant texture for distant previews or exceeding the GPU texture limit.
    const nativeSize='native_tile_size' in source?source.native_tile_size??256:256
    const size=zoom===sourceMax&&Math.max(grid.width,grid.height)*nativeSize<=renderer.capabilities.maxTextureSize
      &&grid.width*grid.height*nativeSize**2<=16_777_216?nativeSize:256
    const canvas=document.createElement('canvas');canvas.width=grid.width*size;canvas.height=grid.height*size
    const ctx=canvas.getContext('2d')!
    let inherited=false
    // Rebuild ONLY from original georeferenced images, never from a resampled
    // composite. Repeated pan/zoom must not propagate stale or distorted pixels.
    const sourceOrder=source.id==='viking-local'?['viking-local']:['viking-local','viking-hd','ctx-global','ctx-jezero','hirise-jezero']
    const cached=[...images.entries()].map(([key,image])=>{
      const [source,z,y,x]=key.split('/')
      return {cacheKey:key,source,zoom:Number(z),y:Number(y),x:Number(x),image}
    }).filter(t=>sourceOrder.includes(t.source))
      .sort((a,b)=>a.zoom-b.zoom||sourceOrder.indexOf(a.source)-sourceOrder.indexOf(b.source))
    function drawCached(tile:typeof cached[number]){
      if(images.get(tile.cacheKey)!==tile.image)return
      const span=180/2**tile.zoom
      const west=longitudeNear(-180+(tile.x+.5)*span,grid!.west+grid!.longitudeSpan/2)-span/2
      for(const shift of [-360,0,360]){
        const x=(west+shift-grid!.west)/grid!.longitudeSpan*canvas.width
        const y=(grid!.south+grid!.latitudeSpan-(90-tile.y*span))/grid!.latitudeSpan*canvas.height
        const width=span/grid!.longitudeSpan*canvas.width
        const height=span/grid!.latitudeSpan*canvas.height
        if(x<canvas.width&&x+width>0&&y<canvas.height&&y+height>0){
          ctx.drawImage(tile.image,x,y,width,height)
          inherited=true
        }
      }
    }
    cached.forEach(drawCached)
    const nativePaints:(()=>void)[]=[]
    function paintNative(image:ImageBitmap,cacheKey:string,dx:number,dy:number){
      const paint=()=>{if(images.get(cacheKey)===image)ctx.drawImage(image,dx*size,dy*size,size,size)}
      nativePaints.push(paint);paint()
    }
    const texture=new THREE.CanvasTexture(canvas);texture.colorSpace=THREE.SRGBColorSpace
    // No mip-chain regeneration for each incremental atlas paint.
    texture.generateMipmaps=false
    texture.minFilter=THREE.LinearFilter
    let completed=0,ready=0,fallback=0,published=false,preview=false
    let previewRemaining=previewGrid?.tiles.length??0,previewReady=0
    const photographic=/^(ctx|hirise)-/.test(source.id)
    const changingToPhotos=photographic&&!/^(ctx|hirise)-/.test(active?.source??'')
    const baseStatus={source:source.title,sourceId:source.id,zoom,total:grid.tiles.length,spacing:tileSpacing(zoom,region.lat)*256/size,limited:wanted>zoom+Math.log2(size/256)}
    status({...baseStatus,displayedSource:active?.source??'viking',ready:0,fallback:0,preview:false,offline:false})
    let paintFrame=0
    function publish(){
      if(!paintFrame&&!disposed&&id===generation)paintFrame=requestAnimationFrame(()=>{
        paintFrame=0;flush()
      })
    }
    const flush=()=>{
      if(disposed||id!==generation)return
      if(!published&&(ready||inherited)){
        // The first brown→photo transition waits for a coherent overview,
        // instead of showing a growing checkerboard of isolated grey squares.
        const photoOverview=!!previewGrid&&previewRemaining===0&&previewReady===previewGrid.tiles.length
        if(changingToPhotos&&!photoOverview&&ready<Math.ceil(grid!.tiles.length*.85)
          &&completed<grid!.tiles.length)return
        finishTransition()
        previous=current
        uniforms.previousMap.value=previous
        uniforms.previousBounds.value.copy(uniforms.detailBounds.value)
        uniforms.previousEnabled.value=previous?1:0
        current=texture;published=true
        active={key:nextKey,grid,source:source.id,zoom,topography:state.topography}
        uniforms.detailMap.value=texture
        uniforms.detailBounds.value.set(((grid.west+180)/360%1+1)%1,(grid.south+90)/180,grid.longitudeSpan/360,grid.latitudeSpan/180)
        uniforms.detailEnabled.value=1
        uniforms.detailBlend.value=reducedMotion.matches?1:0
        transition()
      }
      if(published)texture.needsUpdate=true
      status({...baseStatus,displayedSource:active?.source??'viking',ready,fallback,preview,offline:completed===grid.tiles.length&&ready<completed})
      render()
    }
    const work=[...grid.tiles].sort((a,b)=>{
      const cx=(longitudeNear(region.lon,grid.west+grid.longitudeSpan/2)-grid.west)/grid.longitudeSpan*grid.width
      const cy=(grid.south+grid.latitudeSpan-region.lat)/grid.latitudeSpan*grid.height
      return Math.hypot(a.dx+.5-cx,a.dy+.5-cy)-Math.hypot(b.dx+.5-cx,b.dy+.5-cy)
    })
    // Cached visible tiles must not wait behind six slow uncached requests.
    const missing=work.filter(tile=>{
      const cacheKey=`${source.id}/${zoom}/${tile.y}/${tile.x}`
      const image=images.get(cacheKey)
      if(!image)return true
      paintNative(image,cacheKey,tile.dx,tile.dy);completed++;ready++
      return false
    })
    work.splice(0,work.length,...missing)
    // Publish inherited pixels immediately, even if no new request has finished.
    // `ready` still counts only native tiles, not resampled fallback imagery.
    if(inherited||ready)publish()
    const previews=[...(previewGrid?.tiles??[])]
    async function previewWorker(){
      while(previews.length&&id===generation&&!disposed){
        const tile=previews.shift()!
        try{
          const image=await loadImage(`${source!.id}/${previewZoom}/${tile.y}/${tile.x}`,id)
          if(id!==generation||disposed)return
          const span=180/2**previewZoom
          const west=longitudeNear(-180+(tile.x+.5)*span,grid!.west+grid!.longitudeSpan/2)-span/2
          const x=(west-grid!.west)/grid!.longitudeSpan*canvas.width
          const y=(grid!.south+grid!.latitudeSpan-(90-tile.y*span))/grid!.latitudeSpan*canvas.height
          // A CTX overview belongs ABOVE the coloured Viking fallback, not
          // behind its opaque pixels. Restore only finer original photos and
          // native pixels afterwards, so previews cannot blur loaded detail.
          ctx.drawImage(image,x,y,span/grid!.longitudeSpan*canvas.width,span/grid!.latitudeSpan*canvas.height)
          cached.filter(tile=>/^(ctx|hirise)-/.test(tile.source)&&tile.zoom>previewZoom).forEach(drawCached)
          nativePaints.forEach(paint=>paint())
          inherited=true;preview=true;previewReady++
        }catch{/* The complete local Viking overview is always underneath. */}
        finally{previewRemaining--;publish()}
      }
    }
    const deferred:{tile:typeof work[number];hasParent:boolean}[]=[]
    async function worker(){
      while(work.length&&!signal.aborted&&!disposed&&id===generation){
        const tile=work.shift()!,cacheKey=`${source!.id}/${zoom}/${tile.y}/${tile.x}`
        try{
          // Reuse downloads still in flight after small drags or zoom changes.
          // Old generations finish at most their current six tiles.
          let image:ImageBitmap|undefined
          for(let attempt=0;attempt<2;attempt++){
            try{image=await loadImage(cacheKey,id);break}
            catch(error){
              if(attempt||id!==generation||disposed||(error instanceof TileUnavailable&&!error.retryable))throw error
              await new Promise(resolve=>window.setTimeout(resolve,250))
            }
          }
          if(id!==generation)break
          if(!image)throw Error('Tile unavailable')
          paintNative(image,cacheKey,tile.dx,tile.dy);ready++
        }catch(e){
          if(signal.aborted||disposed||id!==generation)break
          // A genuinely broken upstream tile must not become a blank rectangle
          // or a stretched neighbouring tile. Crop its own coarser ancestor.
          let hasParent=false
          for(let level=zoom-1;level>=Math.max(0,zoom-3);level--){
            const scale=2**(zoom-level)
            try{
              const parentKey=`${source!.id}/${level}/${Math.floor(tile.y/scale)}/${Math.floor(tile.x/scale)}`
              const image=await loadImage(parentKey,id)
              if(id!==generation||disposed)break
              const width=image.width/scale,height=image.height/scale
              const paint=()=>{
                if(images.get(parentKey)===image)ctx.drawImage(image,(tile.x%scale)*width,(tile.y%scale)*height,width,height,
                  tile.dx*size,tile.dy*size,size,size)
              }
              nativePaints.push(paint);paint()
              inherited=true;hasParent=true;fallback++;break
            }catch{/* Try the next genuine ancestor, never a neighbouring tile. */}
          }
          if(!(e instanceof TileUnavailable)||e.retryable)deferred.push({tile,hasParent})
        }
        completed++
        if(completed===1||completed%4===0||completed===grid!.tiles.length)publish()
      }
    }
    // Two short coarse requests get reserved slots instead of waiting behind
    // six slow native requests. Publish preview first, refine progressively.
    await Promise.all([previewWorker(),previewWorker(),...Array.from({length:4},()=>worker())])
    if(paintFrame){cancelAnimationFrame(paintFrame);paintFrame=0}
    if(id===generation&&!disposed&&!signal.aborted)flush()
    // Keep the displayed parent in place until a native tile decodes.
    // Never let delayed retries from an obsolete camera view publish.
    for(const delay of [1500,5000,15000]){
      if(!deferred.length||disposed||id!==generation)break
      await waitForRetry(delay)
      if(disposed||id!==generation)break
      const batch=deferred.splice(0)
      async function retry(){
        while(batch.length&&!disposed&&id===generation){
          const entry=batch.shift()!,{tile}=entry
          const cacheKey=`${source!.id}/${zoom}/${tile.y}/${tile.x}`
          try{
            const image=await loadImage(cacheKey,id)
            if(disposed||id!==generation)return
            paintNative(image,cacheKey,tile.dx,tile.dy)
            if(entry.hasParent)fallback--
            ready++;publish()
          }catch(error){
            if(!(error instanceof TileUnavailable)||error.retryable)deferred.push(entry)
          }
        }
      }
      await Promise.all([retry(),retry()])
    }
    if(paintFrame){cancelAnimationFrame(paintFrame);paintFrame=0;flush()}
    if(!published)texture.dispose()
    if(id===generation&&!disposed&&ready===grid.tiles.length){
      const nextZoom=zoom+1
      const nextSource=globeOpticalSource(state.catalog?.tiles??[],nextZoom,region.lon,region.lat,local,autoHD)
      if(nextSource&&nextZoom<nextSource.matrices.length&&nextZoom<=(nextSource.max_useful_zoom??Infinity)){
        const span=180/2**nextZoom
        const nextGrid=detailGrid(region.lon,Math.max(-90,region.lat-span),Math.min(90,region.lat+span),
          region.lon-span,region.lon+span,nextZoom)
        const ahead=[...(nextGrid?.tiles??[])].slice(0,12)
        async function prefetch(){
          while(ahead.length&&id===generation&&!disposed){
            const tile=ahead.shift()!
            try{await loadImage(`${nextSource!.id}/${nextZoom}/${tile.y}/${tile.x}`,id)}
            catch{/* Opportunistic only; never delay or replace visible imagery. */}
          }
        }
        void Promise.all([prefetch(),prefetch()])
      }
    }
  }
  return {
    schedule:()=>{
      if(disposed)return
      // Throttle rather than debounce: continuous dragging must not starve LOD.
      if(timer)return
      timer=window.setTimeout(()=>{timer=0;frame=requestAnimationFrame(()=>void update())},60)
    },
    dispose:()=>{
      disposed=true;cancelRetry?.();generation++;cancelAnimationFrame(frame);clearTimeout(timer);abort?.abort()
      finishTransition()
      controllers.forEach(controller=>controller.abort());active=null
      decoder.dispose();current?.dispose();images.forEach(image=>image.close());images.clear()
      uniforms.detailEnabled.value=0
    },
  }
}
