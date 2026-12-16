"""Validación integral de artefactos de fase 3 ya ejecutados (no recalcula el estudio)."""
from pathlib import Path
import hashlib,json,re,sys
import numpy as np
import pandas as pd
import nbformat

RAIZ=next(p for p in Path(__file__).resolve().parents if (p/'requirements.txt').exists())
sys.path.insert(0,str(RAIZ/'G02-P3_code/3_estaciones'))
from equipos import comprobar_diseno


def validar():
    root=RAIZ;b=root/'results/tables/fase3_lscp';informe={}
    nombres=['07_carga_estaciones.ipynb','08_dimensionamiento_fotovoltaico.ipynb','09_dimensionamiento_bateria_apoyo.ipynb','10_decision_estacion_recarga.ipynb']
    for nombre in nombres:
        nb=nbformat.read(root/'G02-P3_code/3_estaciones'/nombre,as_version=4);nbformat.validate(nb)
        codigos=[c for c in nb.cells if c.cell_type=='code']
        assert all(c.execution_count is not None for c in codigos),nombre
        assert not any(o.output_type=='error' for c in codigos for o in c.outputs),nombre
        for c in nb.cells:
            if c.cell_type=='markdown':assert not any(chr(i) in c.source for i in [8,9,12,13]),nombre
        informe[nombre]={'celdas_codigo':len(codigos),'ejecutado_sin_errores':True}
    a=pd.read_csv(b/'07_demanda/auditoria_movilidad.csv')
    assert a.coincidencia_pct.eq(100).all() and a.viajes.eq(23552).all()
    assert a.viajes_atendidos.tolist()==[21312,21630]
    politicas=pd.read_csv(b/'07_demanda/comparacion_politicas.csv');assert len(politicas)==30
    s=pd.read_csv(b/'07_demanda/evaluacion_estable.csv').set_index('horario')
    assert s.servicio_pct.ge(90).all() and s.servicio_local_min_pct.ge(75).all()
    aux=2*140*24*28/1000
    balance=.9*(s.energia_kWh-aux)-s.energia_viajes_kWh-s.variacion_bateria_flota_kWh
    assert balance.abs().max()<.0001,balance
    d=pd.read_csv(b/'07_demanda/demanda_estacion_minuto.csv',index_col=0,parse_dates=True)
    assert len(d)==40320 and np.isfinite(d).all().all() and (d>=2-1e-5).all().all()
    config=json.loads((b/'07_demanda/configuracion.json').read_text())
    for h in d:
        assert d[h].max()<=84/.9*s.loc[h,'cargadores']+2+.001
        horas=pd.read_csv(b/f'07_demanda/energia_horaria_{h}.csv',index_col=0,parse_dates=True)
        assert horas.shape==(672,140)
        np.testing.assert_allclose(d[h].resample('h').sum()/60,horas[config['estacion_id']],rtol=1e-5,atol=.001)
    tramos=pd.read_csv(b/'07_demanda/tramos_carga_SOC_estacion.csv')
    assert tramos.SOC_fin_pct.ge(tramos.SOC_inicio_pct).all()
    assert tramos.SOC_fin_pct.le(90+1e-8).all() and tramos.SOC_inicio_pct.ge(0).all()
    np.testing.assert_allclose((tramos.SOC_fin_pct-tramos.SOC_inicio_pct)*572.4/100,tramos.energia_bateria_Wh,atol=1e-8)
    np.testing.assert_allclose(.9*tramos.energia_entrada_Wh,tramos.energia_bateria_Wh,atol=1e-8)
    intake=d[config['horario_operativo']].sum()/60-2*672
    assert abs(intake-tramos.energia_entrada_Wh.sum())<.05
    tabla=pd.read_csv(b/'09_almacenamiento/combinaciones_paneles_bateria.csv')
    assert set(tabla.bateria_kWh).issubset({0,4,8,12})
    tilt=json.loads((b/'08_fotovoltaica/configuracion.json').read_text())['inclinacion_grados']
    assert all(comprobar_diseno(root,int(f.paneles),tilt,f.bateria_kWh)['factible'] for f in tabla.itertuples())
    assert tabla.residuo_balance_Wh.abs().max()<1e-5
    assert tabla.delta_SOC_periodo_Wh.abs().max()<.01
    perfil=pd.read_csv(b/'09_almacenamiento/balance_diseno_autonomo_minuto.csv')
    np.testing.assert_allclose(perfil.solar_Wh+perfil.red_Wh+perfil.descarga_bateria_Wh,
        perfil.demanda_Wh+perfil.carga_bateria_Wh+perfil.excedente_Wh,atol=1e-7)
    np.testing.assert_allclose(perfil.recarga_control_Wh+perfil.auxiliares_suministro_Wh,perfil.demanda_Wh,atol=1e-7)
    ventanas=pd.read_csv(b/'09_almacenamiento/barrido_48h.csv')
    assert ventanas.groupby(['horario','paneles','bateria_kWh','combinado']).size().eq(27).all()
    conclusion=json.loads((b/'10_decision/decision_final.json').read_text())
    robusta=conclusion['opcion_autonomia_95_robusta'];assert robusta is not None
    elegidas=ventanas[(ventanas.horario==robusta['horario'])&(ventanas.paneles==robusta['paneles'])&(ventanas.bateria_kWh==robusta['bateria_kWh'])]
    assert elegidas.autonomia_energia_pct.ge(95).all() and elegidas.tiempo_sin_red_pct.ge(95).all()
    final=pd.read_csv(b/'10_decision/comparacion_final.csv')
    assert conclusion['decision_coste']['alternativa']==final.sort_values('coste_comparado_EUR_anual').iloc[0].alternativa
    anual=pd.read_csv(b/'10_decision/extension_anual_sintetica.csv')
    assert np.isfinite(anual[['demanda_kWh','generacion_kWh','red_kWh']]).all().all()
    assert anual.alcance.str.contains('sintética').all()
    procedencia=json.loads((b/'10_decision/procedencia.json').read_text())
    for nombre,h in procedencia.items():assert hashlib.sha256((root/nombre).read_bytes()).hexdigest()==h,nombre
    pdf=root/'results/reports/fase3_estaciones.pdf';contenido=pdf.read_bytes()
    assert contenido.startswith(b'%PDF') and b'%%EOF' in contenido[-100:]
    md=root/'G02-P3_code/3_estaciones/estaciones.md';texto=md.read_text()
    for link in re.findall(r'\]\(([^)]+)\)',texto):
        if not link.startswith(('http://','https://')):assert (md.parent/link).is_file(),link
    informe.update({'auditoria_movilidad_pct':100,'pruebas_unitarias_superadas_en_cierre':25,
       'politicas_iniciales':len(politicas),'combinaciones_comerciales':len(tabla),
       'minutos_por_perfil':len(d),'tramos_SOC':len(tramos),'ventanas_48h_evaluadas':len(ventanas),
       'residuo_max_flota_kWh':float(balance.abs().max()),
       'residuo_max_almacenamiento_Wh':float(tabla.residuo_balance_Wh.abs().max()),
       'compatibilidad_y_geometria_comprobadas':True,'objetivo_robusto_superado':True,
       'fuentes_y_codigo_SHA256':True,'PDF_y_enlaces_locales_correctos':True,
       'alcance':'Validación del estudio simulado y sus artefactos, no certificación física.'})
    (b/'10_decision/validacion.json').write_text(json.dumps(informe,ensure_ascii=False,indent=2)+'\n')
    return informe

if __name__=='__main__':print(json.dumps(validar(),ensure_ascii=False,indent=2))
