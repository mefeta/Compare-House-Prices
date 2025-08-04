# 35 km Çevresel Fiyat Karşılaştırma Projesi

Bu belge, “35 km Çevresel Fiyat Karşılaştırma” web uygulaması için önerilen teknik tasarım ve örnek uygulamayı açıklar. Amaç, kullanıcının seçtiği bir parselin merkezinden 35 km yarıçap içinde kalan konut ilanlarını anlık olarak listelemek ve m² başına fiyat, bina yaşı ve ilan tarihi gibi verilerle birlikte özet istatistikler sunmaktır. Proje, yerel mevzuata (6698 sayılı KVKK) ve veri sağlayıcılarının lisans koşullarına uygun olarak tasarlanmalıdır.

## Amaç ve Kapsam

Proje, il/ilçe/mahalle/ada/parsel girdisi ile **TKGM MEGSİS WFS** servisinden parsel geometrisini ve merkez noktayı (centroid) alır. Bu centroid etrafında **35 km** yarıçapla mekânsal sorgu yaparak konut ilanlarını listeler. İlan verileri yalnızca sahibinden.com’un **kurumsal API’si** ve Endeksa gibi bölgesel analiz API’leri üzerinden (gereken izinler sağlandığında) alınmalı; genel site scraping yasaktır. Sonuçlar m² fiyatı, medyan/ortalama değerler, bina yaşı dağılımı gibi istatistiklerle birlikte harita üzerinde görselleştirilir.

## Temel Bileşenler

### TKGM MEGSİS WFS

GeoServer tabanlı WFS hizmetlerinde, **`cql_filter`** parametresi ile ECQL filtreleri gönderilerek nitelik ve mekânsal koşullara dayalı sorgular yapılabilir【889834947397644†L118-L133】. Gerçek uygulamada parsel numarası ve diğer öznitelikler bu filtre aracılığıyla iletilir; dönen GML/GeoJSON’dan poligon ve centroid hesaplanır.

### Mekânsal Sorgu – PostGIS / Elasticsearch

PostGIS, coğrafya tipleri için metre cinsinden mesafe hesaplayan **`ST_DWithin`** fonksiyonunu sağlar【698353534219085†L17-L25】. `ST_DWithin(geog, ST_SetSRID(ST_MakePoint(:lon, :lat),4326)::geography, 35000)` sorgusu, 35 km (35 000 m) yarıçap içinde kalan kayıtları döndürür. Elastik arama altyapısı tercih edilirse, `geo_distance` filtresi benzer işlevi sunar.

### Özet İstatistikler

Her ilan için m² başına fiyat `price_try / area_m2` olarak hesaplanır. Medyan, ortalama ve çeyrekler arası aralık (IQR) istatistikleri, aykırı değerleri temizlemek için kullanılabilir. İstatistiksel hesaplamalar veritabanı içinde (ör. `PERCENTILE_CONT`) veya uygulama katmanında yapılabilir.

### Harita Arayüzü

Ön yüz, **Next.js/React** ve **Mapbox GL JS** kullanılarak geliştirilebilir. Parsel poligonu ve 35 km yarıçaplı çember harita üzerinde çizilir; daire bir poligon olarak üretilebileceği gibi Mapbox’ın çizim modları da kullanılabilir. İlanlar marker ve liste olarak gösterilir; üst kısımda özet istatistikler yer alır. Kullanıcı fiyat, m², bina yaşı ve ilan tarihi gibi filtrelerle sonuçları daraltabilir.

## Önerilen Mimari

| Katman        | Teknoloji               | Açıklama                                               |
|---------------|-------------------------|--------------------------------------------------------|
| Ön Yüz        | Next.js (React), Mapbox GL JS | Harita gösterimi, kullanıcı arayüzü, filtreler.        |
| API Sunucusu  | Python (FastAPI) veya Node.js (Express/NestJS) | TKGM WFS’ten veri alma, PostGIS/Elasticsearch sorguları, özet istatistikler. |
| Veritabanı    | PostgreSQL + PostGIS    | İlanların saklanması ve mekânsal sorgular.             |
| Önbellek      | Redis                   | Sık kullanılan aramalar ve istatistikleri kısa süreli saklama. |
| Harici Servisler | TKGM MEGSİS WFS, sahibinden.com Kurumsal API, Endeksa | Parsel geometrisi, ilan ve bölgesel fiyat verileri. |

## Akış (Adım Adım)

1. **Parsel sorgusu:** Kullanıcı il/ilçe/mahalle/ada/parsel bilgilerini girer. API sunucusu TKGM MEGSİS WFS servisine `GetFeature` isteği yapar ve `cql_filter` parametresi ile bu öznitelikleri filtreler【889834947397644†L118-L133】. Gelen poligondan centroid hesaplanır.
2. **Mekânsal sorgu:** Centroid etrafında 35 km yarıçap belirlenir. PostGIS’te coğrafya tipindeki `geog` sütunu üzerinden `ST_DWithin` fonksiyonu ile ilanlar sorgulanır【698353534219085†L17-L25】. Alternatif olarak, Elasticsearch’ün `geo_distance` filtresi kullanılabilir.
3. **Veri birleştirme:** İlan verileri (fiyat, alan, bina yaşı, ilan tarihi) ile Endeksa’dan alınan bölgesel m² fiyatı ve trend verileri birleştirilir. M² fiyatı her ilan için hesaplanır.
4. **İstatistikler:** Sonuç kümesinden medyan/ortalama m² fiyatı ve IQR hesaplanır. Aykırı değerler IQR yöntemiyle temizlenerek daha sağlam medyan elde edilir.
5. **Arayüz:** Parsel poligonu ve 35 km çember Mapbox üzerinde çizilir. Liste ve özet istatistikler kullanıcıya sunulur. Kullanıcı filtreleri değiştikçe API yeniden çağrılır.

## API Sözleşmesi Örneği

| Uç nokta                     | Parametreler (query)                             | Yanıt (JSON) kısa açıklama                                               |
|-----------------------------|--------------------------------------------------|--------------------------------------------------------------------------|
| `GET /parcel`               | `il`, `ilce`, `mahalle`, `ada`, `parsel`         | Parsel poligonu ve centroid (`lat`, `lon`).                             |
| `GET /listings`             | `lat`, `lon`, `r` (metre), `min_m2`, `max_m2`, `max_age`, `sort` | 35 km içindeki ilan listesi ve özet istatistikler.                       |
| `GET /stats`                | `lat`, `lon`, `r`                                | Yalnızca özet istatistikler (medyan, ortalama, p25, p75, ilan sayısı).   |

**Not:** Gerçek uç noktalar için JWT tabanlı kimlik doğrulama, oran sınırlaması ve HTTPS kullanımı zorunludur. İzin gerektiren servisler (TKGM WFS, sahibinden.com API) için gerekli anahtarlar güvenli şekilde saklanmalıdır.

## Güvenlik ve KVKK Uyumluluğu

- 6698 sayılı KVKK gereği kişisel verilerin korunması için aydınlatma metni hazırlanmalı ve yalnızca gerekli veriler toplanmalıdır. Kişi isimleri, telefon numaraları gibi kişisel bilgiler alınmamalı; ilan verileri anonimleştirilmelidir.
- Sahibinden.com API’si sadece kurumsal mağazalara kendi ilanlarını aktarmaya yönelik olduğundan genel arama verileri kullanılmamalıdır. Kullanım sözleşmelerine ve kota sınırlamalarına uyulmalıdır.
- İzin verilmeyen scraping faaliyetlerinden kaçınılmalı; yalnızca resmi API kanalları kullanılmalıdır.
- Erişim anahtarları ve kişisel veriler şifrelenmiş olarak saklanmalı; yetkisiz erişime karşı önlem alınmalıdır.

## Demo Uygulaması

Bu repo içinde yer alan `app.py`, **FastAPI** ile yazılmış basit bir demo sunucusudur. Gerçek servis entegrasyonu yerine rastgele üretilen veriler kullanılır. Haversine formülü ile mesafe hesabı yapılarak 35 km yarıçap içindeki ilanlar filtrelenir. `report.md` dosyası bu demoyu açıklamak için yazılmıştır.

İlgili kod parçaları aşağıda örneklenmiştir:

```python
from fastapi import FastAPI

app = FastAPI()

@app.get("/listings")
async def get_listings(lat: float, lon: float, r: float = 35000):
    # Rastgele ilan verileri üret
    dataset = generate_dummy_listings(lat, lon)
    # Haversine ile filtrele
    filtered = [item for item in dataset if haversine(lon, lat, item["lon"], item["lat"]) < r]
    # m² fiyatı ve istatistik hesapla
    # ...
    return {"items": filtered, "stats": stats}
```

Bu yapı sayesinde mimariyi test etmek ve istemci tarafı (Next.js/Mapbox GL JS) geliştirmeye başlamak mümkündür. Daha sonra gerçek veri kaynaklarına bağlanarak dummy fonksiyonlar kolaylıkla değiştirilebilir.