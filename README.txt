Extract the entire ZIP into C:\Users\satan\Desktop\School5A\GIS\Assignment_1.3.
Open Study-area.qgz to inspect the fixed study centre and the A/B/C sections.
Close the template before building. With QGIS 3 installed and internet available,
double-click Build-on-Windows.cmd. Alternatively start a blank QGIS project,
open Plugins > Python Console and run:
import runpy; runpy.run_path(r"C:\Users\satan\Desktop\School5A\GIS\Assignment_1.3\build.py",run_name="__main__")

The build creates Gachuurt.qgz, Gachuurt.pdf and data/. Keep these together.
Buildings.value_m = distance to the newer observed edge (metres).
profiles.csv = DEM elevation at 30 m intervals. change.csv = change at the northernmost observed edge along each line; branched channels require visual inspection.
Data: Sentinel-2B L2A, tile 48UXU, August 26 2017 and 2026; OSM contributors;
Copernicus DEM GLO-30. Uses Sentinel scene classification water class 6.
Clouds and missing observations are excluded from candidate edges. DEM is a surface model.
