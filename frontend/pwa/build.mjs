import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {resolve} from 'node:path'
import {STATIC_PUBLIC,isBuildAsset} from './policy.mjs'
import {createWorkerSource} from './worker.mjs'

// Vite's Rollup output names contain content hashes. Recompute a combined
// version from the actual build bytes, static public files and worker logic.
export function metroflexPWA(){
  let root
  return {
    name:'metroflex-public-pwa',
    apply:'build',
    enforce:'post',
    configResolved(config){root=config.root},
    generateBundle(_options,bundle){
      const entries=Object.entries(bundle).filter(([name])=>isBuildAsset('/'+name)).sort(([a],[b])=>a.localeCompare(b))
      if(!entries.some(([name])=>name.endsWith('.js')))throw new Error('MetroFlex PWA: no JavaScript build asset found')
      const hash=createHash('sha256')
      const paths=[...STATIC_PUBLIC,...entries.map(([name])=>'/'+name)]
      for(const path of STATIC_PUBLIC){
        hash.update(path).update(readFileSync(resolve(root,'public',path.slice(1))))
      }
      for(const [name,asset] of entries)hash.update(name).update(asset.type==='chunk'?asset.code:asset.source)
      hash.update(createWorkerSource('VERSION',paths))
      const version=hash.digest('hex').slice(0,24)
      this.emitFile({type:'asset',fileName:'sw.js',source:createWorkerSource(version,paths)})
    }
  }
}
