// Shared by the globe and Leaflet. Bump when validation changes so an older
// fresh HTTP cache entry cannot bypass the server's current image checks.
export function imageryTilePath(key:string,fallback=false){
  return `/api/atlas/tiles/${key}?v=registered-7${fallback?'&fallback=true':''}`
}
