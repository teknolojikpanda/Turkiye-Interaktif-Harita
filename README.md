# Türkiye İnteraktif Harita

## Amaç

Bu depo, Türkiye’nin idari sınırlarını (il/ilçe gibi) geojson verileri üzerinden görselleştirerek etkileşimli bir harita üretmeyi amaçlar. Harita çıktısı tarayıcıda açılabilen statik bir HTML dosyasıdır.

## İçerik

- GeoJSON kaynakları: resources/ altında idari sınır verileri
- Harita çıktısı: turkiye_interaktif_harita.html
- Üretim betiği: geo.py

## Kullanım

1. Gerekli geojson dosyalarının resources/ altında bulunduğundan emin olun.
2. Harita çıktısını üretmek için geo.py betiğini çalıştırın.
3. Oluşan turkiye_interaktif_harita.html dosyasını tarayıcıda açın.

## Notlar

- Üretilen HTML dosyası git tarafından izlenmez.
- Veri kaynakları büyük olabilir; gerektiğinde sıkıştırarak kullanın.
