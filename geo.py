#!/usr/bin/env python3
import folium
import geopandas as gpd
import pandas as pd
from folium.features import DivIcon
import os
import json

def detect_columns(gdf, level='district'):
    """
    Veri setindeki sütun isimlerine bakarak İl ve İlçe sütunlarını tespit eder.
    level: 'district' (hem il hem ilçe ara) veya 'province' (sadece il ara)
    """
    # Olası sütun isimleri (Humdata sütunları dahil, Türkçe karakterli olanlar öncelikli)
    prov_candidates = [
        'adm1_name1', 'adm1_name', 'ADM1_TR', 'ADM1_EN', 'admin1Name_tr', 'NAME_1', 
        'il_adi', 'admin1Name_en', 'province', 'Province', 'il', 'name', 'name1',
        'shapeGroup', 'ADM1_NAME'
    ]
    dist_candidates = [
        'adm2_name1', 'adm2_name', 'ADM2_TR', 'ADM2_EN', 'admin2Name_tr', 'NAME_2', 
        'ilce_adi', 'admin2Name_en', 'district', 'District', 'ilce', 'name', 'name1',
        'shapeName', 'ADM2_NAME'
    ]
    
    prov_col = next((col for col in prov_candidates if col in gdf.columns), None)
    
    if level == 'province':
        return prov_col, None
        
    dist_col = next((col for col in dist_candidates if col in gdf.columns), None)
    
    # Çakışma kontrolü
    if prov_col == dist_col and prov_col is not None:
         dist_col = next((col for col in dist_candidates if col in gdf.columns and col != prov_col), None)

    return prov_col, dist_col

def create_interactive_map(output_html="turkiye_interaktif_harita.html"):
    """
    tur_admin0.geojson (Ülke), tur_admin1.geojson (İller), tur_admin2.geojson (İlçeler),
    tur_adminlines.geojson (Çizgiler) ve tur_adminpoints.geojson (Merkezler)
    dosyalarını kullanarak interaktif teknik çizim haritası oluşturur.
    """
    
    # Dosya yolları
    file_adm0 = 'resources/tur_admin0.geojson'
    file_adm1 = 'resources/tur_admin1.geojson'
    file_adm2 = 'resources/tur_admin2.geojson'
    file_lines = 'resources/tur_adminlines.geojson'
    file_points = 'tur_adminpoints.geojson'
    
    # Veri setleri
    gdf_0 = None # Ülke Poligonu
    gdf_1 = None # İl Poligonları
    gdf_2 = None # İlçe Poligonları
    gdf_l = None # Sınır Çizgileri
    gdf_p = None # Merkez Noktaları
    
    use_hdx = False

    # 1. Dosya Kontrolü (Admin1 ve Admin2 zorunlu)
    if os.path.exists(file_adm1) and os.path.exists(file_adm2):
        print(f"Temel HDX dosyaları bulundu: {file_adm1}, {file_adm2}")
        use_hdx = True
    else:
        print("Uyarı: tur_admin1.geojson ve tur_admin2.geojson bulunamadı.")
        # Fallback: GADM dosyası
        fallback_file = 'resources/gadm41_TUR_2.json'
        if os.path.exists(fallback_file):
            print(f"Fallback olarak {fallback_file} kullanılıyor.")
            file_adm2 = fallback_file # Tek dosya modu
        else:
            print(f"HATA: Ne HDX dosyaları ne de {fallback_file} yerelde bulundu.")
            return

    # 2. Veri Okuma
    try:
        if use_hdx:
            print("İl verisi (Admin1) okunuyor...")
            gdf_1 = gpd.read_file(file_adm1)
            print("İlçe verisi (Admin2) okunuyor...")
            gdf_2 = gpd.read_file(file_adm2)
            
            # Opsiyonel Dosyalar
            if os.path.exists(file_adm0):
                print("Ülke sınırı (Admin0) okunuyor...")
                gdf_0 = gpd.read_file(file_adm0)
            
            if os.path.exists(file_lines):
                print("Sınır çizgileri (Lines) okunuyor...")
                gdf_l = gpd.read_file(file_lines)
                
            if os.path.exists(file_points):
                print("Merkez noktaları (Points) okunuyor...")
                gdf_p = gpd.read_file(file_points)
                
        else:
            print(f"Tek dosya okunuyor: {file_adm2}")
            gdf_2 = gpd.read_file(file_adm2)
    except Exception as e:
        print(f"HATA: Dosya okuma başarısız.\nDetay: {e}")
        return

    # --- HATA DÜZELTME: Timestamp Serileştirme ---
    def clean_timestamps(gdf):
        if gdf is None: return None
        for col in gdf.columns:
            if col != 'geometry':
                if pd.api.types.is_datetime64_any_dtype(gdf[col]):
                    gdf[col] = gdf[col].astype(str)
        return gdf

    print("Veri tipleri (Timestamp) temizleniyor...")
    gdf_0 = clean_timestamps(gdf_0)
    gdf_1 = clean_timestamps(gdf_1)
    gdf_2 = clean_timestamps(gdf_2)
    gdf_l = clean_timestamps(gdf_l)
    gdf_p = clean_timestamps(gdf_p)

    # 3. Sütun Tespiti ve Hazırlık
    if use_hdx:
        prov_col_1, _ = detect_columns(gdf_1, level='province')
        prov_col_2, dist_col = detect_columns(gdf_2, level='district')
        
        if not prov_col_1 or not prov_col_2 or not dist_col:
            print("HATA: Gerekli sütunlar tespit edilemedi.")
            print(f"Admin1 Sütunları: {gdf_1.columns}")
            print(f"Admin2 Sütunları: {gdf_2.columns}")
            return
            
        gdf_1 = gdf_1.dropna(subset=[prov_col_1])
        gdf_2 = gdf_2.dropna(subset=[prov_col_2, dist_col])
        
    else:
        prov_col, dist_col = detect_columns(gdf_2, level='district')
        if not prov_col or not dist_col:
            print("HATA: Sütunlar bulunamadı.")
            return
        print("İl sınırları hesaplanıyor (Dissolve)...")
        gdf_1 = gdf_2.dissolve(by=prov_col).reset_index()
        prov_col_1 = prov_col
        prov_col_2 = prov_col

    # --- 4. Veri Paketleri Hazırlığı (JSON) ---
    print("Veri paketleri ve sınırlar hazırlanıyor...")
    
    # Projeksiyon Kontrolü (WGS84)
    def ensure_crs(gdf):
        if gdf is not None and gdf.crs != "EPSG:4326":
            return gdf.to_crs("EPSG:4326")
        return gdf

    gdf_0 = ensure_crs(gdf_0)
    gdf_1 = ensure_crs(gdf_1)
    gdf_2 = ensure_crs(gdf_2)
    gdf_l = ensure_crs(gdf_l)
    gdf_p = ensure_crs(gdf_p)

    # A) İl Sınır Kutuları (Bounds)
    province_bounds = {}
    for _, row in gdf_1.iterrows():
        b = row.geometry.bounds
        p_name = row[prov_col_1]
        if p_name: 
            province_bounds[p_name] = [[b[1], b[0]], [b[3], b[2]]]
    
    # B) İlçe Listeleri
    province_districts = gdf_2.groupby(prov_col_2)[dist_col].apply(list).to_dict()
    for k in province_districts:
        province_districts[k].sort()

    province_list = sorted([p for p in gdf_1[prov_col_1].dropna().unique().tolist()])

    province_bounds_json = json.dumps(province_bounds)
    province_districts_json = json.dumps(province_districts)
    province_list_json = json.dumps(province_list)

    # --- 5. Harita Başlatma ---
    # Etkileşimler kısıtlı (sadece tıklama)
    m = folium.Map(
        location=[39.0, 35.0], 
        zoom_start=6, 
        tiles=None, 
        control_scale=True,
        zoom_control=False, scrollWheelZoom=False, doubleClickZoom=False,
        dragging=False, touchZoom=False, boxZoom=False, keyboard=False
    )
    
    total_bounds = gdf_1.total_bounds
    initial_bounds = [[total_bounds[1], total_bounds[0]], [total_bounds[3], total_bounds[2]]]
    initial_bounds_json = json.dumps(initial_bounds)
    m.fit_bounds(initial_bounds)

    # --- 6. Arayüz (UI) ---
    ui_html = """
    <style>
        .leaflet-container { background-color: #ffffff !important; }
        .leaflet-interactive { cursor: pointer; }
        #reset-btn {
            position: absolute; top: 20px; right: 20px; z-index: 1000;
            background-color: white; color: #2d3436; border: 2px solid #2d3436;
            padding: 8px 16px; border-radius: 4px; cursor: pointer;
            font-family: 'Helvetica Neue', Arial, sans-serif; font-weight: 600; font-size: 13px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1); display: none; text-transform: uppercase;
        }}
        #reset-btn:hover { background-color: #2d3436; color: white; }
        .info-panel {
            position: absolute; bottom: 30px; right: 20px; z-index: 1000;
            background-color: #ffffff; border: 1px solid #b2bec3; border-radius: 4px;
            width: 250px; max-height: 400px; display: none;
            box-shadow: 0 4px 12px rgba(0,0,0,0.08); font-family: 'Helvetica Neue', Arial, sans-serif;
            overflow: hidden; display: flex; flex-direction: column;
        }
        #info-panel-districts { right: 290px; }
        .info-header {
            background-color: #f1f2f6; color: #2d3436; padding: 10px 15px;
            display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #dfe6e9;
        }
        .panel-left { display: flex; align-items: center; gap: 8px; }
        .panel-toggle {
            background: #ffffff; border: 1px solid #dfe6e9; color: #2d3436;
            border-radius: 3px; cursor: pointer; font-size: 12px; line-height: 1;
            width: 20px; height: 20px; display: inline-flex; align-items: center; justify-content: center;
        }
        .panel-toggle:hover { background: #f1f2f6; }
        .info-panel.collapsed .info-body { display: none; }
        .panel-title { font-size: 14px; font-weight: 700; text-transform: uppercase; }
        .district-count { font-size: 11px; color: #636e72; background: #dfe6e9; padding: 2px 6px; border-radius: 3px; }
        .info-body { padding: 10px 15px; overflow-y: auto; max-height: 350px; }
        .district-tag {
            display: block; width: 100%; box-sizing: border-box; background: #ffffff;
            color: #636e72; padding: 6px 0; margin-bottom: 0; border-bottom: 1px solid #f1f2f6;
            font-size: 12px; text-align: left; transition: color 0.2s;
        }
        .district-tag:hover { color: #000000; background-color: #fafafa; padding-left: 5px; }
        .district-tag:last-child { border-bottom: none; }
        .list-item { cursor: pointer; }
        .province-label, .district-label { pointer-events: auto; cursor: pointer; }
        .province-list { max-height: none; overflow: visible; }
        .detail-list { max-height: none; overflow: visible; }
        .province-section { margin-bottom: 8px; }
        .province-header {
            font-size: 12px; font-weight: 700; color: #2d3436;
            margin-top: 6px; padding-top: 6px; border-top: 1px solid #f1f2f6;
        }
    </style>
    <button id="reset-btn">⟲ Tüm Türkiye</button>
    <div id="info-panel" class="info-panel" style="display:none;">
        <div id="info-header" class="info-header">
            <div class="panel-left">
                <button class="panel-toggle" data-target="info-panel">–</button>
                <span id="panel-title" class="panel-title"></span>
            </div>
            <span id="district-count" class="district-count">0</span>
        </div>
        <div id="info-body" class="info-body"></div>
    </div>
    <div id="info-panel-districts" class="info-panel" style="display:none;">
        <div id="info-header-districts" class="info-header">
            <div class="panel-left">
                <button class="panel-toggle" data-target="info-panel-districts">–</button>
                <span id="panel-title-districts" class="panel-title"></span>
            </div>
            <span id="district-count-districts" class="district-count">0</span>
        </div>
        <div id="info-body-districts" class="info-body"></div>
    </div>
    """
    m.get_root().html.add_child(folium.Element(ui_html))

    # --- 7. Katmanlar ---
    
    # 1. İl Dolgusu (Renksiz, Tıklanabilir)
    prov_fill_layer = folium.FeatureGroup(name="İl Dolgusu", control=False)
    
    # Renk fonksiyonunu kullanarak stil oluştur
    def style_fn(feature):
        return {
            'fillColor': 'transparent',
            'color': 'transparent',
            'weight': 0,
            'fillOpacity': 0.01
        }

    geo_json_prov_fill = folium.GeoJson(
        gdf_1,
        style_function=style_fn,
        tooltip=folium.GeoJsonTooltip(fields=[prov_col_1], aliases=['İl:'])
    )
    geo_json_prov_fill.add_to(prov_fill_layer)

    # 2. İlçe Dolgusu (Seçim İçin Görünmez)
    dist_fill_layer = folium.FeatureGroup(name="İlçe Dolgusu", show=False, control=False)
    geo_json_dist_fill = folium.GeoJson(
        gdf_2,
        style_function=lambda x: {
            'fillColor': 'transparent', 'color': 'transparent', 'weight': 0, 'fillOpacity': 0.01
        },
        tooltip=folium.GeoJsonTooltip(fields=[dist_col], aliases=['İlçe:'])
    )
    geo_json_dist_fill.add_to(dist_fill_layer)

    # 3. İlçe Sınırları (LineString)
    dist_line_layer = folium.FeatureGroup(name="İlçe Sınırları", show=False, control=False)
    
    folium.GeoJson(
        gdf_2,
        style_function=lambda x: {
            'fillColor': 'transparent', 'color': '#bdc3c7', 'weight': 0.5, 'fillOpacity': 0
        },
        interactive=False
    ).add_to(dist_line_layer)
    
    if gdf_l is not None:
        admin_level_col = next((col for col in ['admin_level', 'adm_level'] if col in gdf_l.columns), None)
        if admin_level_col:
            folium.GeoJson(
                gdf_l[gdf_l[admin_level_col] == 2],
                style_function=lambda x: {'color': '#636e72', 'weight': 0.8, 'opacity': 0.6},
                interactive=False
            ).add_to(dist_line_layer)
            
    dist_line_layer.add_to(m)

    # 4. İl Sınırları (Kalın Çerçeve)
    prov_border_layer = folium.FeatureGroup(name="İl Sınırları", control=False)
    geo_json_prov_border = folium.GeoJson(
        gdf_1,
        style_function=lambda x: {
            'fillColor': 'transparent', 'color': '#636e72', 'weight': 1.5, 'fillOpacity': 0
        },
        interactive=False
    )
    geo_json_prov_border.add_to(prov_border_layer)
    
    geo_json_prov_border_lines = None
    if gdf_l is not None:
        admin_level_col = next((col for col in ['admin_level', 'adm_level'] if col in gdf_l.columns), None)
        if admin_level_col:
            geo_json_prov_border_lines = folium.GeoJson(
                gdf_l[gdf_l[admin_level_col] == 1],
                style_function=lambda x: {'color': '#2d3436', 'weight': 1.8, 'opacity': 0.8},
                interactive=False
            )
            geo_json_prov_border_lines.add_to(prov_border_layer)
    
    prov_border_layer.add_to(m)

    # 5. Ülke Sınırı
    geo_json_country_border = None
    if gdf_0 is not None:
        country_border_layer = folium.FeatureGroup(name="Ülke Sınırı", control=False)
        geo_json_country_border = folium.GeoJson(
            gdf_0,
            style_function=lambda x: {
                'fillColor': 'transparent', 'color': '#2d3436', 'weight': 3.0, 'fillOpacity': 0
            },
            interactive=False
        )
        geo_json_country_border.add_to(country_border_layer)
        country_border_layer.add_to(m)

    # 6. Etiketler (Nokta Verisi Kullanılarak)
    labels_provinces = folium.FeatureGroup(name="İl İsimleri", show=True)
    labels_districts = folium.FeatureGroup(name="İlçe İsimleri", show=False)

    prov_data = gdf_1
    p_label_col = prov_col_1
    
    if gdf_p is not None:
        p_level_col = next((col for col in ['admin_level', 'adm_level'] if col in gdf_p.columns), None)
        if p_level_col:
            prov_points = gdf_p[gdf_p[p_level_col] == 1]
            if not prov_points.empty:
                prov_data = prov_points
                p_label_col, _ = detect_columns(prov_points, level='province')

    for idx, row in prov_data.iterrows():
        try:
            val = row[p_label_col]
            if not val: continue
            
            loc = row['geometry'] if row['geometry'].geom_type == 'Point' else row['geometry'].representative_point()
            
            label_html = f"""<div class="province-label" data-province="{val}" style="font-family: 'Arial', sans-serif; font-size: 11px; font-weight: 700; color: #2d3436; text-align: center; width: 100px; white-space: normal; pointer-events: auto; text-shadow: 2px 2px 0px #fff, -1px -1px 0 #fff, 1px -1px 0 #fff, -1px 1px 0 #fff, 1px 1px 0 #fff;">{val.upper()}</div>"""
            folium.Marker(
                [loc.y, loc.x],
                icon=DivIcon(icon_size=(100, 20), icon_anchor=(50, 10), html=label_html),
                tooltip=val
            ).add_to(labels_provinces)
        except Exception:
            continue

    dist_data = gdf_2
    d_label_col = dist_col
    
    if gdf_p is not None:
        p_level_col = next((col for col in ['admin_level', 'adm_level'] if col in gdf_p.columns), None)
        if p_level_col:
            dist_points = gdf_p[gdf_p[p_level_col] == 2]
            if not dist_points.empty:
                dist_data = dist_points
                _, d_label_col = detect_columns(dist_points, level='district')

    print("İlçe etiketleri oluşturuluyor...")
    for idx, row in dist_data.iterrows():
        try:
            val = row[d_label_col]
            if not val: continue
            
            loc = row['geometry'] if row['geometry'].geom_type == 'Point' else row['geometry'].representative_point()
            
            prov_val = row[prov_col_2] if prov_col_2 in row else None
            prov_attr = prov_val if prov_val else ''
            label_html = f"""<div class="district-label" data-province="{prov_attr}" data-district="{val}" style="font-family: 'Arial', sans-serif; font-size: 8px; font-weight: 700; color: #111111; text-align: center; width: 80px; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; pointer-events: auto;">{val}</div>"""
            folium.Marker(
                [loc.y, loc.x],
                icon=DivIcon(icon_size=(80, 20), icon_anchor=(40, 10), html=label_html),
                tooltip=val
            ).add_to(labels_districts)
        except Exception:
            continue

    # Katmanları sırayla ekle (En altta tıklanabilir il dolgusu olmalı)
    prov_fill_layer.add_to(m)
    dist_fill_layer.add_to(m)
    dist_line_layer.add_to(m)
    prov_border_layer.add_to(m)
    labels_provinces.add_to(m)
    labels_districts.add_to(m)

    # --- 8. JS Enjeksiyonu ---
    map_id = m.get_name()
    lbl_prov_id = labels_provinces.get_name()
    lbl_dist_id = labels_districts.get_name()
    line_dist_id = dist_line_layer.get_name()
    fill_dist_id = geo_json_dist_fill.get_name()
    fill_prov_id = geo_json_prov_fill.get_name()
    prov_border_id = geo_json_prov_border.get_name()
    prov_border_lines_id = geo_json_prov_border_lines.get_name() if geo_json_prov_border_lines is not None else 'null'
    country_border_id = geo_json_country_border.get_name() if geo_json_country_border is not None else 'null'
    
    js_prov_col = prov_col_1 
    js_dist_col = dist_col
    js_prov_col_dist = prov_col_2

    custom_js = f"""
    <script>
    document.addEventListener('DOMContentLoaded', function() {{
        var map = {map_id};
        var lblProv = {lbl_prov_id};
        var lblDist = {lbl_dist_id};
        var lineDist = {line_dist_id};
        var fillDist = {fill_dist_id};
        var fillProv = {fill_prov_id};
        var provBorder = {prov_border_id};
        var provBorderLines = {prov_border_lines_id};
        var countryBorder = {country_border_id};
        
        var provinceBounds = {province_bounds_json};
        var provinceDistricts = {province_districts_json};
        var provinceList = {province_list_json};
        var initialBounds = {initial_bounds_json};

        var resetBtn = document.getElementById('reset-btn');
        var infoPanel = document.getElementById('info-panel');
        var panelTitle = document.getElementById('panel-title');
        var panelBody = document.getElementById('info-body');
        var distCount = document.getElementById('district-count');

        var infoPanelDistricts = document.getElementById('info-panel-districts');
        var panelTitleDistricts = document.getElementById('panel-title-districts');
        var panelBodyDistricts = document.getElementById('info-body-districts');
        var distCountDistricts = document.getElementById('district-count-districts');

        var selectedDistricts = {{}};
        var selectedDistrictLayers = {{}};
        var districtLayerIndex = {{}};
        var selectedProvinceDetails = {{}};

        function setDistrictSelectedStyle(layer) {{
            layer.setStyle({{ fillColor: '#FF0000', color: '#FF0000', weight: 0.6, fillOpacity: 0.6 }});
        }}

        function setDistrictDefaultStyle(layer) {{
            layer.setStyle({{ fillColor: 'transparent', color: 'transparent', weight: 0, fillOpacity: 0.01 }});
        }}

        function shouldShowDistrictForProvince(il) {{
            var selected = Object.keys(selectedProvinceDetails).length > 0;
            if (!selected) return true;
            return !!selectedProvinceDetails[il];
        }}

        function updateDistrictVisibility() {{
            var hasSelections = Object.keys(selectedProvinceDetails).length > 0;

            function applyLineStyle(lineLayer) {{
                if (!lineLayer) return;
                // If this is a GeoJson layer, iterate its feature layers
                if (typeof lineLayer.eachLayer === 'function' && !lineLayer.feature) {{
                    lineLayer.eachLayer(function(inner) {{
                        if (!inner || !inner.feature || !inner.feature.properties) return;
                        var props = inner.feature.properties;
                        var il = props['{js_prov_col_dist}'];
                        var hasProvince = typeof il !== 'undefined' && il !== null && il !== '';
                        var show = hasProvince ? shouldShowDistrictForProvince(il) : !hasSelections;
                        if (!show) {{
                            inner.setStyle({{ color: 'transparent', weight: 0, opacity: 0 }});
                        }} else {{
                            inner.setStyle({{ color: '#bdc3c7', weight: 0.5, opacity: 1 }});
                        }}
                    }});
                }} else if (lineLayer.feature && lineLayer.feature.properties) {{
                    var props = lineLayer.feature.properties;
                    var il = props['{js_prov_col_dist}'];
                    var hasProvince = typeof il !== 'undefined' && il !== null && il !== '';
                    var show = hasProvince ? shouldShowDistrictForProvince(il) : !hasSelections;
                    if (!show) {{
                        lineLayer.setStyle({{ color: 'transparent', weight: 0, opacity: 0 }});
                    }} else {{
                        lineLayer.setStyle({{ color: '#bdc3c7', weight: 0.5, opacity: 1 }});
                    }}
                }}
            }}

            // District fill layers
            fillDist.eachLayer(function(layer) {{
                if (!layer.feature || !layer.feature.properties) return;
                var props = layer.feature.properties;
                var il = props['{js_prov_col_dist}'];
                var ilce = props['{js_dist_col}'];
                var key = il + '||' + ilce;
                var show = shouldShowDistrictForProvince(il);
                if (!show) {{
                    layer.setStyle({{ fillColor: 'transparent', color: 'transparent', weight: 0, fillOpacity: 0 }});
                }} else {{
                    if (selectedDistricts[key]) {{
                        setDistrictSelectedStyle(layer);
                    }} else {{
                        layer.setStyle({{ fillColor: 'transparent', color: 'transparent', weight: 0, fillOpacity: 0.01 }});
                    }}
                }}
            }});

            // District boundary layers
            lineDist.eachLayer(function(layer) {{
                applyLineStyle(layer);
            }});

            // Province boundary layers
            provBorder.eachLayer(function(layer) {{
                if (!layer.feature || !layer.feature.properties) return;
                var props = layer.feature.properties;
                var il = props['{js_prov_col}'];
                var show = shouldShowDistrictForProvince(il);
                if (!show) {{
                    layer.setStyle({{ color: 'transparent', weight: 0, opacity: 0 }});
                }} else {{
                    layer.setStyle({{ color: '#636e72', weight: 1.5, opacity: 1 }});
                }}
            }});

            if (provBorderLines && typeof provBorderLines.eachLayer === 'function') {{
                provBorderLines.eachLayer(function(layer) {{
                    var show = !hasSelections;
                    if (!show) {{
                        layer.setStyle({{ color: 'transparent', weight: 0, opacity: 0 }});
                    }} else {{
                        layer.setStyle({{ color: '#2d3436', weight: 1.8, opacity: 0.8 }});
                    }}
                }});
            }}

            if (countryBorder && typeof countryBorder.eachLayer === 'function') {{
                countryBorder.eachLayer(function(layer) {{
                    var show = !hasSelections;
                    if (!show) {{
                        layer.setStyle({{ color: 'transparent', weight: 0, opacity: 0 }});
                    }} else {{
                        layer.setStyle({{ color: '#2d3436', weight: 3.0, opacity: 1 }});
                    }}
                }});
            }}

            // District labels
            lblDist.eachLayer(function(layer) {{
                var el = layer.getElement();
                if (!el) return;
                var labelEl = el.querySelector('.district-label');
                if (!labelEl) return;
                var il = labelEl.dataset.province;
                var show = shouldShowDistrictForProvince(il);
                labelEl.style.display = show ? 'block' : 'none';
            }});

            // Toggle visibility of district panel
            if (!hasSelections) {{
                infoPanelDistricts.style.display = 'none';
            }}
        }}

        function renderProvinceList() {{
            panelTitle.innerText = 'İller';
            distCount.innerText = provinceList.length + ' İl';
            var htmlContent = '<div class="province-list">';
            provinceList.forEach(function(p) {{
                var checked = selectedProvinceDetails[p] ? 'checked' : '';
                htmlContent += '<div class="district-tag list-item province-item" data-province="' + p + '">' +
                    '<label><input type="checkbox" class="province-checkbox" data-province="' + p + '" ' + checked + '> ' + p + '</label>' +
                    '</div>';
            }});
            htmlContent += '</div>';
            panelBody.innerHTML = htmlContent;
            infoPanel.style.display = 'flex';
            updateDistrictVisibility();
        }}

        function renderMultiProvinceDetails() {{
            var provinces = Object.keys(selectedProvinceDetails).sort();
            if (provinces.length === 0) {{
                infoPanelDistricts.style.display = 'none';
                panelBodyDistricts.innerHTML = '';
                panelTitleDistricts.innerText = 'İlçeler';
                distCountDistricts.innerText = '0';
                updateDistrictVisibility();
                return;
            }}

            panelTitleDistricts.innerText = 'İlçeler';
            distCountDistricts.innerText = provinces.length + ' İl';
            var htmlContent = '<div class="detail-list">';
            provinces.forEach(function(p) {{
                htmlContent += '<div class="province-section">';
                htmlContent += '<div class="province-header">' + p.toUpperCase() + '</div>';
                var districts = provinceDistricts[p] || [];
                districts.forEach(function(d) {{
                    var key = p + '||' + d;
                    var checked = selectedDistricts[key] ? 'checked' : '';
                    htmlContent += '<div class="district-tag list-item district-item" data-province="' + p + '" data-district="' + d + '">' +
                        '<label><input type="checkbox" class="district-checkbox" data-province="' + p + '" data-district="' + d + '" ' + checked + '> ' + d + '</label>' +
                        '</div>';
                }});
                htmlContent += '</div>';
            }});
            htmlContent += '</div>';

            panelBodyDistricts.innerHTML = htmlContent;
            infoPanelDistricts.style.display = 'flex';
            updateDistrictVisibility();
        }}

        function clearSelections() {{
            Object.keys(selectedDistrictLayers).forEach(function(key) {{
                var layer = selectedDistrictLayers[key];
                if (layer) setDistrictDefaultStyle(layer);
            }});
            selectedDistricts = {{}};
            selectedDistrictLayers = {{}};
            selectedProvinceDetails = {{}};
            renderProvinceList();
            renderMultiProvinceDetails();
        }}

        function clearSelectionsForProvince(ilAdi) {{
            Object.keys(selectedDistrictLayers).forEach(function(key) {{
                if (key.startsWith(ilAdi + '||')) {{
                    var layer = selectedDistrictLayers[key];
                    if (layer) setDistrictDefaultStyle(layer);
                    delete selectedDistrictLayers[key];
                    delete selectedDistricts[key];
                }}
            }});
        }}

        function getCombinedBounds(provinces) {{
            var minLat = 90, minLng = 180, maxLat = -90, maxLng = -180;
            provinces.forEach(function(p) {{
                var b = provinceBounds[p];
                if (!b) return;
                minLat = Math.min(minLat, b[0][0]);
                minLng = Math.min(minLng, b[0][1]);
                maxLat = Math.max(maxLat, b[1][0]);
                maxLng = Math.max(maxLng, b[1][1]);
            }});
            return [[minLat, minLng], [maxLat, maxLng]];
        }}

        function enterProvinceMode(ilAdi, forceState) {{
            if (!ilAdi || !provinceBounds[ilAdi]) return;
            if (typeof forceState === 'boolean') {{
                if (forceState) {{
                    selectedProvinceDetails[ilAdi] = true;
                }} else {{
                    delete selectedProvinceDetails[ilAdi];
                    clearSelectionsForProvince(ilAdi);
                }}
            }} else {{
                if (selectedProvinceDetails[ilAdi]) {{
                    delete selectedProvinceDetails[ilAdi];
                    clearSelectionsForProvince(ilAdi);
                }} else {{
                    selectedProvinceDetails[ilAdi] = true;
                }}
            }}
            renderMultiProvinceDetails();
            var provinces = Object.keys(selectedProvinceDetails);
            if (provinces.length === 1) {{
                map.fitBounds(provinceBounds[provinces[0]], {{ padding: [50, 50], duration: 1.2, easeLinearity: 0.25 }});
            }} else if (provinces.length > 1) {{
                map.fitBounds(getCombinedBounds(provinces), {{ padding: [50, 50], duration: 1.2, easeLinearity: 0.25 }});
            }}
            updateDistrictVisibility();
        }}

        function toggleDistrictSelection(il, ilce, layer) {{
            if (!il || !ilce || !layer) return;
            var key = il + '||' + ilce;
            if (selectedDistricts[key]) {{
                delete selectedDistricts[key];
                delete selectedDistrictLayers[key];
                setDistrictDefaultStyle(layer);
            }} else {{
                selectedDistricts[key] = true;
                selectedDistrictLayers[key] = layer;
                setDistrictSelectedStyle(layer);
            }}
            if (!selectedProvinceDetails[il]) selectedProvinceDetails[il] = true;
            renderMultiProvinceDetails();
        }}

        resetBtn.addEventListener('click', function() {{ 
            map.fitBounds(initialBounds); 
            // Geri dönüldüğünde manuel olarak zoomend tetiklemeye gerek yok, map eventi halleder
            clearSelections();
            renderProvinceList();
        }});

        // Layer'a erişip tıklama eventini ekle
        fillProv.on('click', function(e) {{
            var propName = '{js_prov_col}';
            
            // Feature özelliklerine güvenli erişim
            if (e.layer && e.layer.feature && e.layer.feature.properties) {{
                var ilAdi = e.layer.feature.properties[propName];
                
                if (ilAdi && provinceBounds[ilAdi]) {{
                    console.log("İle odaklanılıyor: " + ilAdi);
                    enterProvinceMode(ilAdi);
                }}
            }}
        }});

        fillDist.on('click', function(e) {{
            if (!e.layer || !e.layer.feature || !e.layer.feature.properties) return;
            var props = e.layer.feature.properties;
            var il = props['{js_prov_col_dist}'];
            var ilce = props['{js_dist_col}'];
            if (!il || !ilce) return;
            if (!shouldShowDistrictForProvince(il)) return;
            toggleDistrictSelection(il, ilce, e.layer);
        }});

        // İl ve ilçe label click handlers
        lblProv.eachLayer(function(layer) {{
            layer.on('click', function() {{
                var el = layer.getElement();
                var labelEl = el ? el.querySelector('.province-label') : null;
                var ilAdi = labelEl ? labelEl.dataset.province : null;
                if (!ilAdi) {{
                    var tooltip = layer.getTooltip();
                    ilAdi = tooltip ? tooltip.getContent() : null;
                }}
                enterProvinceMode(ilAdi);
            }});
        }});

        // İlçe label click handlers
        lblDist.eachLayer(function(layer) {{
            layer.on('click', function() {{
                var el = layer.getElement();
                var labelEl = el ? el.querySelector('.district-label') : null;
                var il = labelEl ? labelEl.dataset.province : null;
                var ilce = labelEl ? labelEl.dataset.district : null;
                if (!ilce) {{
                    var tooltip = layer.getTooltip();
                    ilce = tooltip ? tooltip.getContent() : null;
                }}
                if (!il || !ilce) return;
                if (!shouldShowDistrictForProvince(il)) return;
                var key = il + '||' + ilce;
                var targetLayer = districtLayerIndex[key];
                if (!targetLayer) return;
                toggleDistrictSelection(il, ilce, targetLayer);
            }});
        }});

        // İlçe layer index oluştur
        fillDist.eachLayer(function(layer) {{
            if (!layer.feature || !layer.feature.properties) return;
            var props = layer.feature.properties;
            var il = props['{js_prov_col_dist}'];
            var ilce = props['{js_dist_col}'];
            if (!il || !ilce) return;
            var key = il + '||' + ilce;
            districtLayerIndex[key] = layer;
        }});

        // Panel içi il/ilçe listesi tıklama
        panelBody.addEventListener('click', function(evt) {{
            if (evt.target.closest('.province-checkbox')) return;
            var target = evt.target.closest('.province-item');
            if (target) {{
                var ilAdi = target.getAttribute('data-province');
                var cb = target.querySelector('.province-checkbox');
                if (cb) {{
                    cb.checked = !cb.checked;
                    enterProvinceMode(ilAdi, cb.checked);
                }} else {{
                    enterProvinceMode(ilAdi);
                }}
                return;
            }}

            var distTarget = evt.target.closest('.district-item');
            if (!distTarget) return;
            var il = distTarget.getAttribute('data-province');
            var ilce = distTarget.getAttribute('data-district');
            if (!il || !ilce) return;
            var key = il + '||' + ilce;
            var targetLayer = districtLayerIndex[key];
            if (!targetLayer) return;
            toggleDistrictSelection(il, ilce, targetLayer);
        }});

        panelBodyDistricts.addEventListener('click', function(evt) {{
            if (evt.target.closest('.district-checkbox')) return;
            var distTarget = evt.target.closest('.district-item');
            if (!distTarget) return;
            var il = distTarget.getAttribute('data-province');
            var ilce = distTarget.getAttribute('data-district');
            if (!il || !ilce) return;
            if (!shouldShowDistrictForProvince(il)) return;
            var key = il + '||' + ilce;
            var targetLayer = districtLayerIndex[key];
            if (!targetLayer) return;
            toggleDistrictSelection(il, ilce, targetLayer);
        }});

        panelBodyDistricts.addEventListener('change', function(evt) {{
            var cb = evt.target.closest('.district-checkbox');
            if (!cb) return;
            var il = cb.getAttribute('data-province');
            var ilce = cb.getAttribute('data-district');
            if (!il || !ilce) return;
            if (!shouldShowDistrictForProvince(il)) return;
            var key = il + '||' + ilce;
            var targetLayer = districtLayerIndex[key];
            if (!targetLayer) return;
            toggleDistrictSelection(il, ilce, targetLayer);
        }});

        panelBody.addEventListener('change', function(evt) {{
            var cb = evt.target.closest('.province-checkbox');
            if (!cb) return;
            var ilAdi = cb.getAttribute('data-province');
            enterProvinceMode(ilAdi, cb.checked);
        }});

        map.on('zoomend', function() {{
            var currentZoom = map.getZoom();
            var hasSelections = Object.keys(selectedProvinceDetails).length > 0;
            var showDistricts = currentZoom >= 9 || hasSelections;

            if (showDistricts) {{
                if (!map.hasLayer(lblDist)) map.addLayer(lblDist);
                if (!map.hasLayer(lineDist)) map.addLayer(lineDist);
                if (!map.hasLayer(fillDist)) map.addLayer(fillDist);
                if (map.hasLayer(lblProv)) map.removeLayer(lblProv);
                resetBtn.style.display = 'block';
            }} else {{
                if (map.hasLayer(lblDist)) map.removeLayer(lblDist);
                if (map.hasLayer(lineDist)) map.removeLayer(lineDist);
                if (map.hasLayer(fillDist)) map.removeLayer(fillDist);
                if (!map.hasLayer(lblProv)) map.addLayer(lblProv);
                resetBtn.style.display = 'none';
            }}

            renderProvinceList();
            renderMultiProvinceDetails();
            updateDistrictVisibility();
        }});
        document.addEventListener('click', function(evt) {{
            var btn = evt.target.closest('.panel-toggle');
            if (!btn) return;
            var targetId = btn.getAttribute('data-target');
            var panel = document.getElementById(targetId);
            if (!panel) return;
            panel.classList.toggle('collapsed');
            btn.textContent = panel.classList.contains('collapsed') ? '+' : '–';
        }});
        renderProvinceList();
        renderMultiProvinceDetails();
        map.fire('zoomend');
    }});
    </script>
    """
    m.get_root().html.add_child(folium.Element(custom_js))

    print(f"Harita kaydediliyor: {output_html}")
    m.save(output_html)
    print("İşlem başarıyla tamamlandı.")

if __name__ == "__main__":
    create_interactive_map()