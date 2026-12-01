"""Figuras científicas y mapas HTML sin claves: alturas, rutas y recarga."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource, LinearSegmentedColormap, Normalize
import folium
import branca.colormap as bcm

COLORES=['#315b87','#42a180','#d6db86','#b97842']
CMAP=LinearSegmentedColormap.from_list('relieve_roma',COLORES)


def guardar_mapa(m,ruta):
    m.save(ruta)
    t=ruta.read_text(encoding='utf-8')
    ruta.write_text('\n'.join(l.rstrip() for l in t.splitlines())+'\n',encoding='utf-8')


def mapa_base(centro):
    m=folium.Map(location=centro,zoom_start=13,tiles=None,control_scale=True,height='100%')
    folium.TileLayer('OpenStreetMap',name='Calles',show=True).add_to(m)
    return m


def generar_figuras_mapas(todos,validos,estaciones,dem,muestras,p,base):
    figdir,mdir=base/'figuras',base/'mapas'
    plt.rcParams.update({'figure.dpi':110,'axes.spines.top':False,'axes.spines.right':False,'axes.titlesize':11})
    z,bounds=dem.recorte(p['bbox'])
    np.savez_compressed(base/'resultados/dem_roma_recorte.npz',alturas_m=z.astype('float32'),bounds=np.asarray(bounds))
    sur,oeste,norte,este=bounds
    vmin,vmax=float(np.nanmin(z)),float(np.nanmax(z))
    norm=Normalize(vmin,vmax)
    lat=np.linspace(norte,sur,z.shape[0]);lon=np.linspace(oeste,este,z.shape[1])
    fig,ax=plt.subplots(figsize=(8,9))
    sombreado=LightSource(azdeg=315,altdeg=45).shade(z,cmap=CMAP,norm=norm,
        dx=dem.paso_grados*111195*np.cos(np.radians(41.875)),dy=dem.paso_grados*111195,blend_mode='soft')
    ax.imshow(sombreado,extent=[oeste,este,sur,norte],origin='upper',aspect=1/np.cos(np.radians(41.875)))
    curvas=ax.contour(lon,lat,z,levels=np.arange(0,180,20),colors='#334433',linewidths=.35,alpha=.5)
    ax.clabel(curvas,fmt='%d m',fontsize=6)
    ax.scatter(estaciones.estacion_lon,estaciones.estacion_lat,s=6,c='#111111',alpha=.5,label='Estaciones propuestas')
    fig.colorbar(plt.cm.ScalarMappable(norm=norm,cmap=CMAP),ax=ax,label='Altitud del terreno DEM (m)',shrink=.7)
    ax.set(title='Relieve de Roma · Mapzen Terrain Tiles, malla 1 segundo de arco',xlabel='Longitud (°)',ylabel='Latitud (°)')
    ax.legend(loc='lower left',fontsize=8)
    fig.text(.1,.02,'Fuentes: Mapzen / Tilezen (atribución en fuentes/); © OpenStreetMap contributors.',fontsize=7)
    fig.savefig(figdir/'relieve_roma.png',dpi=180,bbox_inches='tight');plt.close(fig)
    m=mapa_base([41.89,12.49])
    folium.raster_layers.ImageOverlay(CMAP(norm(z)),bounds=[[sur,oeste],[norte,este]],
        name='Alturas del terreno · DEM',opacity=.60,mercator_project=True,
        attr='Mapzen / Tilezen Terrain Tiles; fuentes originales en atribucion_dem.md').add_to(m)
    color=bcm.LinearColormap(COLORES,vmin=vmin,vmax=vmax,caption='Altitud del terreno (m) · DEM Mapzen')
    color.add_to(m)
    fg=folium.FeatureGroup(name=f'Rutas estimadas destacadas ({len(muestras)})',show=False)
    indice=todos.set_index('viaje_id')
    for id_,r in muestras.items():
        e=indice.loc[id_]
        texto=(f'Viaje {id_} · ruta hipotética por calles<br>'
               f'Distancia registrada: {e.dis:.0f} m<br>Ruta estimada: {r["distancia_ruta_conectores_m"]:.0f} m<br>'
               f'Ascenso/descenso DEM: {r["ascenso_ruta_m"]:.1f}/{r["descenso_ruta_m"]:.1f} m<br>'
               f'Energía escenario central: {e.energia_bateria_Wh:.2f} Wh')
        folium.PolyLine(r['coordenadas_latlon'],color='#263fa4',weight=3,opacity=.7,
                       tooltip=f'Viaje {id_} · {e.energia_bateria_Wh:.1f} Wh estimados',popup=folium.Popup(texto,max_width=350)).add_to(fg)
    fg.add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)
    m.fit_bounds([[sur,oeste],[norte,este]])
    guardar_mapa(m,mdir/'mapa_alturas_y_rutas.html')
    plano=validos[validos.estimacion_disponible].copy()
    fig,axs=plt.subplots(1,3,figsize=(14,4))
    muestra=plano.sample(n=min(5000,len(plano)),random_state=26)
    for ax,xc,yc,titulo in [
        (axs[0],'distancia_recta_m','dis','Registrada frente a línea recta'),
        (axs[1],'distancia_ruta_conectores_m','dis','Registrada frente a ruta estimada')]:
        ax.scatter(muestra[xc]/1000,muestra[yc]/1000,s=4,alpha=.22)
        lim=max(muestra[xc].quantile(.99),muestra[yc].quantile(.99))/1000
        ax.plot([0,lim],[0,lim],'--',color='#d95d39',linewidth=1)
        ax.set(xlabel=xc+' (km)',ylabel='Distancia registrada (km)',title=titulo,xlim=(0,lim),ylim=(0,lim))
    axs[2].hist(plano.ratio_distancia_registrada_ruta.clip(upper=3),bins=55,color='#2878b5')
    axs[2].axvline(1,color='#d95d39',linestyle='--')
    axs[2].set(xlabel='Registrada / ruta estimada (última barra ≥3)',ylabel='Viajes',title='Coherencia de la ruta candidata')
    plt.tight_layout();fig.savefig(figdir/'comparacion_distancias.png',dpi=170,bbox_inches='tight');plt.close(fig)
    fig,axs=plt.subplots(1,3,figsize=(14,4))
    axs[0].hist(plano.consumo_Wh_km.clip(upper=plano.consumo_Wh_km.quantile(.995)),bins=50,color='#2878b5')
    axs[0].set(xlabel='Wh/km (extremo superior agrupado)',ylabel='Viajes',title='Intensidad del escenario central')
    axs[1].scatter(muestra.ascenso_ruta_m,muestra.consumo_Wh_km,s=5,alpha=.25)
    axs[1].set(xlabel='Ascenso del perfil vial proxy (m)',ylabel='Wh/km',title='Relieve y consumo estimado')
    componentes=plano[['energia_traccion_bateria_Wh','energia_aceleraciones_bateria_Wh','energia_auxiliares_bateria_Wh']].sum()/1000
    axs[2].bar(['Tracción','Arranques','Auxiliares'],componentes,color=['#2878b5','#dc6b38','#258672'])
    axs[2].set(ylabel='kWh de batería',title='Descomposición del escenario central')
    plt.tight_layout();fig.savefig(figdir/'consumo_y_componentes.png',dpi=170,bbox_inches='tight');plt.close(fig)
    diario=pd.read_csv(base/'resultados/consumo_diario.csv')
    fechas=pd.to_datetime(diario.fecha)
    fig,ax=plt.subplots(figsize=(11,4))
    ax.fill_between(fechas,diario.energia_baja_Wh/1000,diario.energia_alta_Wh/1000,color='#c8dfef',label='Escenarios bajo–alto, no intervalo estadístico')
    ax.plot(fechas,diario.energia_bateria_Wh/1000,color='#2878b5',label='Central')
    ax.set(ylabel='kWh de batería',title='Consumo diario modelado de los viajes validados')
    ax.legend(fontsize=8);fig.autofmt_xdate();fig.savefig(figdir/'consumo_diario_escenarios.png',dpi=170,bbox_inches='tight');plt.close(fig)
    pat=pd.read_csv(base/'resultados/consumo_patinetes.csv').nlargest(15,'energia_bateria_Wh').sort_values('energia_bateria_Wh')
    fig,ax=plt.subplots(figsize=(8,5))
    ax.barh(pat.idS,pat.energia_bateria_Wh/1000,color='#2878b5')
    ax.set(xlabel='kWh de batería en el periodo',title='Patinetes con mayor consumo modelado')
    fig.savefig(figdir/'consumo_por_patinete.png',dpi=170,bbox_inches='tight');plt.close(fig)
    sens=pd.read_csv(base/'resultados/sensibilidad_univariante.csv').sort_values('diferencia_respecto_base_pct')
    fig,ax=plt.subplots(figsize=(9,4.5))
    ax.barh(sens.escenario,sens.diferencia_respecto_base_pct,color=np.where(sens.diferencia_respecto_base_pct>=0,'#dc6b38','#2878b5'))
    ax.set(xlabel='Cambio de energía respecto al escenario central (%)',title='Sensibilidad de parámetros · muestra fija de 1.000 viajes')
    fig.savefig(figdir/'sensibilidad_parametros.png',dpi=170,bbox_inches='tight');plt.close(fig)
    me=mapa_base([41.89,12.49])
    maximo=estaciones.energia_recarga_media_dia_Wh.max()
    for e in estaciones.itertuples():
        disponible=pd.notna(e.energia_recarga_Wh)
        wh=float(e.energia_recarga_media_dia_Wh) if disponible else 0.
        texto=(f'<b>{e.estacion_id}</b><br>Demanda modelada de reposición, no potencia de carga<br>'
               f'{e.energia_recarga_Wh/1000:.3f} kWh en el periodo<br>{wh:.1f} Wh/día de media<br>'
               f'Cobertura de perfiles: {e.cobertura_modelo_pct:.1f} %') if disponible else f'{e.estacion_id}: sin estimación o sin llegadas'
        folium.CircleMarker([e.estacion_lat,e.estacion_lon],radius=4+12*np.sqrt(wh/maximo) if maximo>0 else 4,
            color='white',weight=1,fill=True,fill_color='#2878b5',fill_opacity=.85,
            tooltip=f'{e.estacion_id} · {wh:.1f} Wh/día',popup=folium.Popup(texto,max_width=350)).add_to(me)
    guardar_mapa(me,mdir/'mapa_consumo_estaciones.html')
    if muestras:
        id_=min(muestras);r=muestras[id_]
        fig,ax=plt.subplots(figsize=(11,3.8))
        ax.plot(np.asarray(r['x_m'])/1000,r['z_bruta_m'],color='#b9b9b9',linewidth=.8,label='DEM sin suavizar')
        ax.plot(np.asarray(r['x_m'])/1000,r['z_m'],color='#2878b5',label='Perfil suavizado')
        ax.set(xlabel='Distancia sobre la ruta vial candidata (km)',ylabel='Altitud DEM (m)',title=f'Perfil altimétrico del viaje {id_} · ruta hipotética')
        ax.legend();fig.savefig(figdir/'perfil_altimetrico_ejemplo.png',dpi=170,bbox_inches='tight');plt.close(fig)
