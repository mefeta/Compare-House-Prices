# 35 km Çevresel Fiyat Karşılaştırma (Demo)

Bu depo, 35 km yarıçap içinde konut ilanlarını listeleyen ve özet istatistikler üreten bir web hizmetinin **örnek bir uygulamasını** içerir. 

Projenin tam hedefleri şunlardır:

- **Parsel verisi:** Kullanıcı il/ilçe/mahalle/ada/parsel girdisi sağlar, sistem TKGM MEGSİS WFS servisi üzerinden ilgili poligon ve merkez noktayı alır. Bu örnekte gerçek WFS hizmetine erişim olmadan basit bir test poligonu ve centroid dönülmektedir.
- **Mekânsal sorgu:** Merkez noktadan 35 km yarıçap içindeki konut ilanları filtrelenir. PostGIS ortamı yerine Python’da rastgele üretilmiş veriler üzerinde Haversine formülü kullanılır.
- **Özet istatistikler:** İlanlara ait m² başına fiyat hesaplanır, ortalama/medyan ve çeyrekler arası aralık gibi metrikler döndürülür.
- **API:** `FastAPI` ile yazılmış basit bir REST API sunulur. `/parcel`, `/listings` ve `/stats` uç noktaları vardır.

Bu demo tam bir üretim sistemi değildir; dış servisler (TKGM WFS, sahibinden.com kurumsal API, Endeksa) yerini dummy fonksiyonlar almıştır. Ancak akış ve veri modeli gerçek projenin iskeletini yansıtır.

## Çalıştırma

Kurulumu için Python 3.10+ ve bazı kütüphaneler gereklidir. Gerekli paketler proje dizininde bulunan `requirements.txt` içinde listelenmiştir.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --reload
```

Sunucu ayağa kalktıktan sonra aşağıdaki örnek istekleri yapabilirsiniz:

```bash
# Parsel centroidi ve poligonunu al (dummy veri döner)
curl 'http://localhost:8000/parcel?il=MUGLA&ilce=ORTACA&mahalle=DALYAN&ada=0&parsel=3987'

# 35 km yarıçapındaki ilanları listele
# Ek parametreler: min_m2, max_m2, max_age, property_type (apartment, house, villa),
# currency (TRY, USD, EUR), remove_outliers (true/false)
curl 'http://localhost:8000/listings?lat=36.8347&lon=28.6526&r=35000&currency=USD&remove_outliers=true&property_type=apartment'

# Yalnızca özet istatistikler almak için benzer parametreleri kullanabilirsiniz:
curl 'http://localhost:8000/stats?lat=36.8347&lon=28.6526&r=35000&currency=EUR&remove_outliers=true'
```

## Lisans ve uyumluluk

Bu demo, 6698 sayılı Kişisel Verilerin Korunması Kanunu (KVKK) ve ilgili düzenlemelere uyum açısından sadece örnek verilere sahiptir. Gerçek sistemler için TKGM, sahibinden.com ve Endeksa API’leri üzerinden sağlanan verilerin kullanım şartlarına uyulmalıdır; veri minimizasyonu, aydınlatma metinleri ve anonimleştirme politikaları uygulanmalıdır.