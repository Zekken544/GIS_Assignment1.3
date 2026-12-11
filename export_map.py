import csv, sys
from pathlib import Path
from qgis.core import *
from qgis.PyQt.QtCore import Qt,QSize,QRectF,QPointF
from qgis.PyQt.QtGui import QColor,QFont,QPen,QPdfWriter,QPainter,QPageSize

root=Path(sys.argv[1]).resolve()
app=QgsApplication([],False);app.initQgis()
p=QgsProject.instance()
if not p.read(str(root/'Gachuurt.qgz')): raise RuntimeError('Cannot open Gachuurt.qgz')
def layer(name):
    result=p.mapLayersByName(name)
    if not result or not result[0].isValid():raise RuntimeError('Missing layer: '+name)
    return result[0]
sec=layer('Sections'); buildings=layer('Buildings')
bounds=QgsRectangle(sec.extent())
bounds.setXMinimum(bounds.center().x()-1600)
bounds.setXMaximum(bounds.xMinimum()+3200)
# Section endpoints define the north and south limits.
def style(l,color,width):
    s=l.renderer().symbol()
    if l.geometryType()==QgsWkbTypes.PolygonGeometry:
        s.setColor(QColor(0,0,0,0));s.symbolLayer(0).setStrokeColor(QColor(color));s.symbolLayer(0).setStrokeWidth(width)
    else:s.setColor(QColor(color));s.setWidth(width)
style(buildings,'#ffc080',.15);style(sec,'#f6f4db',.15)
images=[]
for year,color in [('2017','#ff7cab'),('2026','#3ff5ff')]:
    w=layer('Water_'+year+'0826');style(w,color,.42)
    settings=QgsMapSettings();settings.setLayers([w,sec,buildings,layer(year+' · Sentinel-2')]);settings.setDestinationCrs(sec.crs());settings.setExtent(bounds);settings.setOutputSize(QSize(1200,900));settings.setOutputDpi(160)
    job=QgsMapRendererSequentialJob(settings);job.start();job.waitForFinished();images.append(job.renderedImage())
with (root/'data/profiles.csv').open(encoding='utf-8-sig') as f: rows=list(csv.DictReader(f))
pdf=QPdfWriter(str(root/'Gachuurt-comparison.pdf'));pdf.setPageSize(QPageSize(QPageSize.A4));pdf.setResolution(150)
q=QPainter(pdf);q.scale(pdf.width()/1000,pdf.width()/1000)
def label(x,y,s,size=17,color='#193e41'):
    f=QFont('Arial');f.setPixelSize(size);q.setFont(f);q.setPen(QColor(color));q.drawText(QPointF(x,y),s)
label(20,40,'Гачуурт · Туул голын усны зах',34)
label(20,75,'47.92546° N, 107.15480° E   |   Зургийн дээд тал — хойд зүг   |   WGS 84 / UTM 48N')
for i,(year,img) in enumerate(zip(['2017','2026'],images)):
    x=20+i*488;label(x,129,year+' оны 8 сарын 26',24)
    q.drawImage(QRectF(x,145,472,354),img)
    for j,a in enumerate('ABC'):label(x+472*(.3125+.1875*j)-5,522,a)
    q.setPen(QPen(QColor('#193e41'),3));q.drawLine(QPointF(x,548),QPointF(x+472*500/3200,548));label(x+80,554,'500 м',15)
for i,(name,color) in enumerate([('2017 · усны зах','#ff7cab'),('2026 · усны зах','#00aebe'),('Барилга','#eea765'),('A–C · зүсэлт','#85876b')]):
    x=20+i*244;q.fillRect(QRectF(x,600,29,5),QColor(color));label(x+38,610,name)
label(20,680,'Газрын гадаргын өндөршил',29)
label(20,715,'Гурван зүсэлтийг хойд үзүүрээс өмнө зүгт 2.4 км дагуу харуулав.')
colors=['#12726d','#a95231','#58559c']
series=[[(float(r['distance_from_north_m']),float(r['elevation_m'])) for r in rows if r['section']==key and r['elevation_m']] for key in 'ABC']
vals=[v for s in series for _,v in s]
if vals:
    low=min(vals);high=max(vals)
    for i,s in enumerate(series):
        left=20+326*i;label(left,775,'Зүсэлт '+'ABC'[i],22,colors[i])
        q.setPen(QPen(QColor(colors[i]),2.8))
        points=[QPointF(left+280*d/2400,995-180*(v-low)/(high-low or 1)) for d,v in s]
        for j in range(1,len(points)):
            if s[j][0]-s[j-1][0]<=31:q.drawLine(points[j-1],points[j])
        if s:label(left,1034,'%.1f–%.1f м'%(min(v for _,v in s),max(v for _,v in s)))
    label(20,1085,'Ижил босоо хуваарь: %.1f–%.1f м. Хэвтээ тэнхлэг: 0–2.4 км.'%(low,high))
label(20,1170,'Эх сурвалж',23)
label(20,1205,'Sentinel-2B L2A · © OpenStreetMap contributors · Copernicus DEM GLO-30')
label(20,1250,'Өнгөт шугам нь дүрсэнд илэрсэн усны захын хэсгүүдийг харуулна.')
label(20,1280,'Хэсэгчилсэн илрүүлэлт болон усны түвшний ялгаа харьцуулалтад нөлөөлнө.')
q.end()
print(root/'Gachuurt-comparison.pdf')
