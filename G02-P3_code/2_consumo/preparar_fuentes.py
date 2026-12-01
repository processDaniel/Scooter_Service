"""Fuentes públicas cacheadas: OSM histórico Geofabrik y DEM Mapzen Skadi."""
from pathlib import Path
from datetime import datetime,timezone
import gzip,hashlib,json,tempfile
import requests
import osmium

BASE=Path(__file__).resolve().parent
BBOX=(41.77,12.41,41.98,12.56)
URL_OSM='https://download.geofabrik.de/europe/italy/centro/centro-210101.osm.pbf'
URL_DEM='https://s3.amazonaws.com/elevation-tiles-prod/skadi/N41/N41E012.hgt.gz'


def descargar(url,destino):
    if destino.is_file():return
    temporal=destino.with_suffix(destino.suffix+'.temporal')
    s=requests.Session();s.headers['User-Agent']='PIDS-Proyecto3/1.0 (academic Roma mobility energy study; cached data)'
    with s.get(url,stream=True,timeout=(20,90)) as r:
        r.raise_for_status();n=0;marca=0
        with temporal.open('wb') as f:
            for bloque in r.iter_content(2**20):
                f.write(bloque);n+=len(bloque)
                if n-marca>=50*2**20:print('Descargados',round(n/2**20),'MiB de',destino.name,flush=True);marca=n
    temporal.replace(destino)


def main():
    fuentes=BASE/'fuentes';fuentes.mkdir(exist_ok=True)
    ruta_meta=fuentes/'procedencia.json'
    meta=json.loads(ruta_meta.read_text()) if ruta_meta.exists() else {}
    dem=fuentes/'N41E012.hgt.gz';descargar(URL_DEM,dem)
    meta['dem']={'url':URL_DEM,'sha256':hashlib.sha256(dem.read_bytes()).hexdigest(),
                 'atribucion':'https://github.com/tilezen/joerd/blob/master/docs/attribution.md'}
    salida=fuentes/'red_roma_osm.json.gz'
    if not salida.exists():
        temporal=Path(tempfile.gettempdir())/'pids_consumo_fuentes'
        temporal.mkdir(exist_ok=True)
        pbf=temporal/'centro-210101.osm.pbf'
        descargar(URL_OSM,pbf)
        nodos={};vias=[]
        class Nodos(osmium.SimpleHandler):
            def node(self,n):
                if n.location.valid() and BBOX[0]<=n.location.lat<=BBOX[2] and BBOX[1]<=n.location.lon<=BBOX[3]:
                    nodos[n.id]=(n.location.lat,n.location.lon)
        class Vias(osmium.SimpleHandler):
            def way(self,w):
                if 'highway' not in w.tags:return
                ids=[n.ref for n in w.nodes]
                if not any(n in nodos for n in ids):return
                vias.append({'type':'way','id':w.id,'nodes':ids,'tags':dict(w.tags)})
        print('Extrayendo nodos de Roma del PBF histórico...',flush=True)
        Nodos().apply_file(str(pbf))
        print('Extrayendo calles...',len(nodos),'nodos en la zona',flush=True)
        Vias().apply_file(str(pbf))
        usados=set(n for w in vias for n in w['nodes'])
        elementos=[{'type':'node','id':n,'lat':c[0],'lon':c[1]} for n,c in nodos.items() if n in usados]+vias
        with osmium.io.Reader(str(pbf)) as lector:
            fecha=lector.header().get('osmosis_replication_timestamp')
        with gzip.open(salida,'wt',encoding='utf-8') as f:
            json.dump({'elements':elementos,'snapshot':fecha,'bbox':BBOX},f,separators=(',',':'),ensure_ascii=False)
        meta['osm']={'url':URL_OSM,'snapshot':fecha,'fecha_archivo':'2021-01-01',
            'bbox':BBOX,'nodos':sum(e['type']=='node' for e in elementos),'vias':len(vias),
            'sha256_pbf':hashlib.sha256(pbf.read_bytes()).hexdigest(),
            'sha256':hashlib.sha256(salida.read_bytes()).hexdigest(),
            'atribucion':'© OpenStreetMap contributors; extracto Geofabrik; ODbL 1.0; https://www.openstreetmap.org/copyright',
            'limitacion':'Snapshot anterior al piloto de febrero de 2021; no reconstruye cambios dentro de enero/febrero ni restricciones de giro'}
        print('Red histórica cacheada:',len(elementos),'elementos',flush=True)
    meta['fecha_acceso_utc']=datetime.now(timezone.utc).isoformat()
    ruta_meta.write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    attr=fuentes/'atribucion_dem.md'
    if not attr.exists():
        r=requests.get('https://raw.githubusercontent.com/tilezen/joerd/master/docs/attribution.md',timeout=30)
        r.raise_for_status();attr.write_text(r.text,encoding='utf-8')
    print('Fuentes preparadas.',flush=True)

if __name__=='__main__':main()
