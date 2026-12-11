"""Run in the QGIS Python console on Windows. Uses the current script directory."""
from pathlib import Path
import os, sys, json, csv, urllib.request, xml.etree.ElementTree as ET
from qgis.core import *
from qgis.PyQt.QtGui import QColor
from osgeo import gdal, ogr, osr
import numpy as np
ROOT=Path(__file__).resolve().parent
os.chdir(ROOT)
D=ROOT/'data'
D.mkdir(exist_ok=True)
gdal.UseExceptions()
p=QgsProject.instance()
crs=QgsCoordinateReferenceSystem('EPSG:32648')
geo=QgsCoordinateReferenceSystem('EPSG:4326')
tr=QgsCoordinateTransform(geo,crs,p)
c=tr.transform(QgsPointXY(107.15480278,47.92546111))
x,y=c.x(),c.y()
box=QgsRectangle(x-1600,y-1200,x+1600,y+1200)
bounds=[box.xMinimum(),box.yMinimum(),box.xMaximum(),box.yMaximum()]
def layer(name,typ,features):
    v=QgsVectorLayer(typ+'?crs=EPSG:32648',name,'memory')
    from qgis.PyQt.QtCore import QVariant
    v.dataProvider().addAttributes([QgsField('label',QVariant.String),QgsField('value_m',QVariant.Double)])
    v.updateFields()
    for label,val,geom in features:
        f=QgsFeature(v.fields());f.setAttributes([str(label),val]);f.setGeometry(geom);v.dataProvider().addFeatures([f])
    v.updateExtents()
    path=str(D/(name+'.gpkg'))
    opt=QgsVectorFileWriter.SaveVectorOptions()
    result=QgsVectorFileWriter.writeAsVectorFormatV3(v,path,p.transformContext(),opt)
    if result[0]:raise RuntimeError(result)
    l=QgsVectorLayer(path,name,'ogr');p.addMapLayer(l);return l
def line(points):return QgsGeometry.fromPolylineXY(points)
sections=[(key,None,line([QgsPointXY(x+dx,y+1200),QgsPointXY(x+dx,y-1200)])) for key,dx in zip('ABC',[-600,0,600])]
def raster(name,url,step=10):
    file=D/(name+'.tif')
    if not file.exists():
        tmp=str(file)+'.part.tif'
        ds=gdal.Warp(tmp,'/vsicurl/'+url,format='GTiff',dstSRS='EPSG:32648',outputBounds=bounds,xRes=step,yRes=step,dstNodata=-9999,outputType=gdal.GDT_Float32)
        ds.FlushCache();ds=None;os.replace(tmp,file)
    return str(file)
def real():
    rev=QgsCoordinateTransform(crs,geo,p).transformBoundingBox(box)
    bbox=','.join('%.7f'%v for v in [rev.xMinimum(),rev.yMinimum(),rev.xMaximum(),rev.yMaximum()])
    osm=D/'site.osm'
    if not osm.exists():
        def fetch(w,s,e,n,depth=0):
            from urllib.error import HTTPError
            coords=','.join(f'{v:.7f}' for v in (w,s,e,n))
            req=urllib.request.Request('https://api.openstreetmap.org/api/0.6/map?bbox='+coords,headers={'User-Agent':'Gachuurt-QGIS-coursework/1.0'})
            try:
                with urllib.request.urlopen(req,timeout=90) as r: yield ET.fromstring(r.read())
            except HTTPError as exc:
                if exc.code!=400 or depth>=3:raise
                mx,my=(w+e)/2,(s+n)/2
                for part in ((w,s,mx,my),(mx,s,e,my),(w,my,mx,n),(mx,my,e,n)):
                    yield from fetch(*part,depth+1)
        merged=ET.Element('osm');seen=set()
        for tile_root in fetch(*map(float,bbox.split(','))):
            for obj in tile_root:
                key=(obj.tag,obj.get('id'))
                if obj.tag in ('way','node') and key not in seen:merged.append(obj);seen.add(key)
        osm.write_bytes(ET.tostring(merged))
    root=ET.parse(osm); pts={n.get('id'):tr.transform(QgsPointXY(float(n.get('lon')),float(n.get('lat')))) for n in root.findall('node')}
    rivers=[];buildings=[]
    for w in root.findall('way'):
        t={z.get('k'):z.get('v') for z in w.findall('tag')}
        coords=[pts[n.get('ref')] for n in w.findall('nd') if n.get('ref') in pts]
        if len(coords)<2:continue
        if t.get('waterway')=='river' and any('туул' in s.lower() or 'tuul' in s.lower() for s in t.values()):rivers.append(line(coords))
        if t.get('building') not in (None,'no') and len(coords)>3 and coords[0]==coords[-1]:
            poly=QgsGeometry.fromPolygonXY([coords])
            if box.contains(poly.boundingBox()):buildings.append((w.get('id'),poly))
    if not rivers: raise RuntimeError('No mapped Tuul centreline found')
    center=QgsGeometry.unaryUnion(rivers)
    tile='Copernicus_DSM_COG_10_N47_00_E107_00_DEM'
    dem=raster('Elevation','https://copernicus-dem-30m.s3.amazonaws.com/'+tile+'/'+tile+'.tif',30)
    dl=QgsRasterLayer(dem,'Өндөршил · GLO-30');p.addMapLayer(dl)
    with open(D/'profiles.csv','w',newline='',encoding='utf-8-sig') as f:
        writer=csv.writer(f);writer.writerow(['section','distance_from_north_m','elevation_m'])
        for key,_,g in sections:
            for s in range(15,2400,30):
                val,ok=dl.dataProvider().sample(g.interpolate(s).asPoint(),1);writer.writerow([key,s,val if ok and val!=-9999 else ''])
    edges=[]
    for year in (2017,2026):
        date=f'{year}0826'
        base=f'https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/48/U/XU/{year}/8/S2B_48UXU_{date}_0_L2A/'
        paths=[raster(date+'_'+b,base+b+'.tif') for b in ('B03','B08','SCL')]
        rgb=str(D/(date+'_RGB.vrt'))
        red=raster(date+'_B04',base+'B04.tif');blue=raster(date+'_B02',base+'B02.tif')
        composite=gdal.BuildVRT(rgb,[red,paths[0],blue],separate=True);composite=None
        rl=QgsRasterLayer(rgb,str(year)+' · Sentinel-2')
        renderer=QgsMultiBandColorRenderer(rl.dataProvider(),1,2,3)
        for idx,setter in enumerate((renderer.setRedContrastEnhancement,renderer.setGreenContrastEnhancement,renderer.setBlueContrastEnhancement),1):
            enh=QgsContrastEnhancement(rl.dataProvider().dataType(idx));enh.setMinimumValue(0);enh.setMaximumValue(3200);enh.setContrastEnhancementAlgorithm(QgsContrastEnhancement.StretchToMinimumMaximum);setter(enh)
        rl.setRenderer(renderer);p.addMapLayer(rl)
        a=gdal.Open(paths[0]);green=a.ReadAsArray();nir=gdal.Open(paths[1]).ReadAsArray();scl=gdal.Open(paths[2]).ReadAsArray()
        valid=np.isin(scl,[2,4,5,6,7])&(green>0)&(nir>0)
        # Positive NDWI is equivalent to green > NIR on a common positive scale
        # and its sign is unchanged by a shared additive band offset.
        water=valid & ((green>nir) | (scl==6))
        from scipy.ndimage import label
        mem=gdal.GetDriverByName('MEM').Create('',a.RasterXSize,a.RasterYSize,1,gdal.GDT_Byte)
        mem.SetGeoTransform(a.GetGeoTransform());mem.SetProjection(a.GetProjection())
        river_ds=ogr.GetDriverByName('Memory').CreateDataSource('')
        spatial=osr.SpatialReference();spatial.ImportFromWkt(a.GetProjection())
        ref=river_ds.CreateLayer('river',spatial)
        feature=ogr.Feature(ref.GetLayerDefn())
        feature.SetGeometry(ogr.CreateGeometryFromWkb(bytes(center.asWkb())));ref.CreateFeature(feature)
        gdal.RasterizeLayer(mem,[1],ref,burn_values=[1],options=['ALL_TOUCHED=TRUE'])
        labels,_=label(water,structure=np.ones((3,3)))
        ids=np.unique(labels[(mem.ReadAsArray()>0)&water])
        channel=water & np.isin(labels,ids)
        print(date,'river pixels:',int(channel.sum()),flush=True)
        transform=a.GetGeoTransform()
        segments=[]
        for row,col in zip(*np.nonzero(channel)):
            for dr,dc,ends in [(0,1,((1,0),(1,1))),(1,0,((0,1),(1,1))),(0,-1,((0,0),(0,1))),(-1,0,((0,0),(1,0)))]:
                rr,cc=row+dr,col+dc
                if 0<=rr<water.shape[0] and 0<=cc<water.shape[1] and valid[rr,cc] and not water[rr,cc]:
                    segments.append([QgsPointXY(*gdal.ApplyGeoTransform(transform,float(col+i),float(row+j))) for i,j in ends])
        edge=QgsGeometry.fromMultiPolylineXY(segments)
        if edge.isEmpty():raise RuntimeError('No clear water edge in '+date)
        edges.append(edge);l=layer('Water_'+date,'MultiLineString',[(date,None,edge)]);l.renderer().symbol().setColor(QColor('#e94491' if year==2017 else '#00d7ea'))
    layer('Buildings','Polygon',[(i,round(g.distance(edges[-1]),1),g) for i,g in buildings])
    with open(D/'change.csv','w',newline='') as f:
        out=csv.writer(f);out.writerow(['section','north_edge_shift_m'])
        for key,_,g in sections:
            hits=[list(e.intersection(g).vertices()) for e in edges]
            out.writerow([key,round(max(v.y() for v in hits[1])-max(v.y() for v in hits[0]),1) if all(hits) else ''])
def build(template=False):
    p.clear();p.setCrs(crs)
    if not template:real()
    for name in ('Water_20170826','Water_20260826'):
        for item in p.mapLayersByName(name):
            node=p.layerTreeRoot().findLayer(item.id()); clone=node.clone();p.layerTreeRoot().insertChildNode(0,clone);p.layerTreeRoot().removeChildNode(node)
    layer('Sections','LineString',sections)
    layer('Study_center','Point',[('Гачуурт',None,QgsGeometry.fromPointXY(c))])
    p.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(box,crs))
    layout=QgsPrintLayout(p);layout.initializeDefaults();layout.setName('Гачуурт')
    m=QgsLayoutItemMap(layout);layout.addLayoutItem(m);m.attemptMove(QgsLayoutPoint(10,23));m.attemptResize(QgsLayoutSize(260,165));m.zoomToExtent(box)
    title=QgsLayoutItemLabel(layout);title.setText('Гачуурт · Туул гол | 2017 ба 2026 оны усны зах');layout.addLayoutItem(title);title.adjustSizeToText();title.attemptMove(QgsLayoutPoint(10,6))
    p.layoutManager().addLayout(layout)
    name='Study-area' if template else 'Gachuurt'
    if not p.write(str(ROOT/(name+'.qgz'))):raise RuntimeError('Project save failed')
    if not template:
        result=QgsLayoutExporter(layout).exportToPdf(str(ROOT/'Gachuurt.pdf'),QgsLayoutExporter.PdfExportSettings())
        if result:raise RuntimeError('PDF export failed')
    if not p.read(str(ROOT/(name+'.qgz'))) or not all(l.isValid() for l in p.mapLayers().values()):raise RuntimeError('Reopen check failed')
if __name__=='__main__':
    standalone=QgsApplication.instance() is None
    if standalone:
        app=QgsApplication([],False);app.initQgis()
    build('--template' in sys.argv)
