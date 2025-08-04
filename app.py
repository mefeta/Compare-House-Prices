"""
Basit FastAPI uygulaması
========================

Bu uygulama, 35 km yarıçap içindeki ilanların listesini döndüren bir demo API’sidir.  
Gerçek uygulamada TKGM WFS servisinden parsel geometrisi ve centroid alınacak,
Sahibinden.com kurumsal API’den güncel ilan verileri ve Endeksa’dan bölgesel
istatistikler çekilecektir. Bu örnekte veriler rastgele üretilir ve Haversine
formülü ile mesafe hesabı yapılır.

Referanslar:

- GeoServer WFS isteklerinde **cql_filter** parametresi kullanılarak ECQL
  filtreleri yazılabilir; bu yöntem sayesinde özellikler, nitelik veya mekânsal
  koşullara göre sorgulanabilir【889834947397644†L118-L133】.
- PostGIS’in `ST_DWithin` fonksiyonu, coğrafya türü (geography) ile metre
  cinsinden mesafe hesaplar ve iki geometrinin verilen mesafeden kısa olup
  olmadığını test eder【698353534219085†L17-L25】.

"""

from fastapi import FastAPI, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import math
import random
import statistics
import datetime
import os

app = FastAPI(title="35 km Çevresel Fiyat Karşılaştırma Demo")


def haversine(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """
    İki enlem/boylam noktası arasındaki yaklaşık mesafeyi metre cinsinden hesaplar.
    Dünya yarıçapı 6371 km varsayılmıştır.

    Args:
        lon1, lat1: İlk noktanın boylam ve enlemi (derece).
        lon2, lat2: İkinci noktanın boylam ve enlemi (derece).

    Returns:
        Mesafe (metre cinsinden).
    """
    R = 6371000  # Dünya yarıçapı (metre)
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


def generate_dummy_listings(center_lat: float, center_lon: float, count: int = 200) -> List[Dict[str, Any]]:
    """
    Merkez nokta etrafında rastgele ilan verileri üretir.

    Her ilan aşağıdaki alanlara sahiptir:
    - id: benzersiz kimlik
    - price_try: satış fiyatı (TL)
    - area_m2: brüt/net alan (m²)
    - building_age: bina yaşı
    - lat, lon: koordinatlar
    - posted_at: ilan tarihi
    - url: detay sayfası (dummy)

    Args:
        center_lat, center_lon: Merkez noktanın koordinatları.
        count: Üretilecek ilan sayısı.

    Returns:
        Liste halinde ilan sözlükleri.
    """
    listings = []
    for i in range(count):
        # Rastgele yön ve mesafe (maks. 40 km) belirle
        distance_km = random.uniform(0, 40)  # 0–40 km
        bearing = random.uniform(0, 360)
        # Haversine ters formülü ile noktaya kaydırma (yaklaşık)
        # Bu yöntem küresel trigonometriden türetilmiştir
        R = 6371  # km
        d_over_r = distance_km / R
        bearing_rad = math.radians(bearing)
        lat1 = math.radians(center_lat)
        lon1 = math.radians(center_lon)
        lat2 = math.asin(
            math.sin(lat1) * math.cos(d_over_r)
            + math.cos(lat1) * math.sin(d_over_r) * math.cos(bearing_rad)
        )
        lon2 = lon1 + math.atan2(
            math.sin(bearing_rad) * math.sin(d_over_r) * math.cos(lat1),
            math.cos(d_over_r) - math.sin(lat1) * math.sin(lat2),
        )
        lat2_deg = math.degrees(lat2)
        lon2_deg = math.degrees(lon2)

        area = random.uniform(50, 250)  # m²
        price_per_m2 = random.uniform(5000, 25000)  # TL/m² aralığı
        price = area * price_per_m2
        age = random.randint(0, 40)
        date_offset = random.randint(0, 365)
        posted_at = datetime.date.today() - datetime.timedelta(days=date_offset)

        listings.append(
            {
                "id": i + 1,
                "price_try": round(price, 2),
                "area_m2": round(area, 1),
                "building_age": age,
                "lat": lat2_deg,
                "lon": lon2_deg,
                "posted_at": posted_at.isoformat(),
                "url": f"https://example.com/listing/{i+1}",
                # Rastgele emlak türü: apartman, müstakil, villa vb.
                "property_type": random.choice(["apartment", "house", "villa"]),
            }
        )
    return listings


# Global dummy dataset cache (merkez koordinata göre yeniden üretilebilir)
_DUMMY_CACHE: Dict[str, List[Dict[str, Any]]] = {}


def get_cached_listings(lat: float, lon: float) -> List[Dict[str, Any]]:
    """
    Merkez nokta için önceden üretilen veya yeni üretilen dummy ilanları döndürür.
    """
    key = f"{round(lat, 4)}_{round(lon, 4)}"
    if key not in _DUMMY_CACHE:
        _DUMMY_CACHE[key] = generate_dummy_listings(lat, lon)
    return _DUMMY_CACHE[key]


@app.get("/parcel")
async def get_parcel(
    il: str = Query(..., description="İl adı (örn. MUĞLA)", alias="il"),
    ilce: str = Query(..., description="İlçe adı", alias="ilce"),
    mahalle: str = Query(..., description="Mahalle adı", alias="mahalle"),
    ada: int = Query(..., description="Ada numarası", alias="ada"),
    parsel: int = Query(..., description="Parsel numarası", alias="parsel"),
) -> Dict[str, Any]:
    """
    Parsel centroid ve poligonunu döndürür.

    Bu demo gerçek TKGM WFS servisine bağlanmaz; verilen parametrelere bakılmaksızın
    sabit bir merkez noktası ve dörtgen poligon döndürür. Gerçek uygulamada
    `cql_filter` parametresiyle WFS `GetFeature` isteği yapılacaktır【889834947397644†L118-L133】.
    """
    # Örnek merkez: Muğla/Ortaca/Dalyan çevresinden kabaca alınmış koordinat
    center_lat = 36.8347
    center_lon = 28.6526
    # Basit dörtgen poligon (yaklaşık 100 m x 100 m)
    delta = 0.001
    polygon = {
        "type": "Polygon",
        "coordinates": [
            [
                [center_lon - delta, center_lat - delta],
                [center_lon + delta, center_lat - delta],
                [center_lon + delta, center_lat + delta],
                [center_lon - delta, center_lat + delta],
                [center_lon - delta, center_lat - delta],
            ]
        ],
    }
    return {
        "centroid": {"lat": center_lat, "lon": center_lon},
        "polygon": polygon,
    }


@app.get("/listings")
async def get_listings(
    lat: float = Query(..., description="Merkez noktanın enlemi"),
    lon: float = Query(..., description="Merkez noktanın boylamı"),
    r: float = Query(35000.0, description="Yarıçap (metre)"),
    min_m2: float = Query(0.0, description="Minimum alan m²"),
    max_m2: float = Query(1e9, description="Maksimum alan m²"),
    max_age: Optional[int] = Query(None, description="Maksimum bina yaşı"),
    sort: str = Query("price_per_m2", description="Sıralama ölçütü: price_per_m2 veya price_try"),
    property_type: Optional[str] = Query(None, description="Emlak türü filtresi (apartment, house, villa)"),
    currency: str = Query("TRY", description="Fiyatları çevireceğiniz para birimi (TRY, USD, EUR)"),
    remove_outliers: bool = Query(False, description="IQR yöntemiyle aykırı değerleri çıkarmak için true"),
) -> Dict[str, Any]:
    """
    Merkez noktadan belirli bir yarıçap içerisindeki ilanları listeler ve özet istatistikler döndürür.

    Argümanlar:
        lat, lon: Merkez noktanın koordinatları.
        r: Yarıçap (metre).
        min_m2, max_m2: Alan filtrelemesi.
        max_age: Bina yaşı üst sınırı (opsiyonel).
        sort: Sıralama ölçütü (`price_per_m2` veya `price_try`).
    """
    dataset = get_cached_listings(lat, lon)
    filtered = []
    # Döviz kuru sözlüğü (demo amaçlı sabit oranlar). Gerçek uygulamada bir döviz kuru servisi kullanılmalıdır.
    currency_rates = {
        "TRY": 1.0,
        "USD": 0.031,  # 1 TRY ~ 0.031 USD (örnek)
        "EUR": 0.029,  # 1 TRY ~ 0.029 EUR (örnek)
    }
    if currency not in currency_rates:
        raise ValueError("Desteklenmeyen para birimi")
    rate = currency_rates[currency]

    for item in dataset:
        # Mesafe hesapla
        dist = haversine(lon, lat, item["lon"], item["lat"])
        if dist > r:
            continue
        if not (min_m2 <= item["area_m2"] <= max_m2):
            continue
        if max_age is not None and item["building_age"] > max_age:
            continue
        if property_type is not None and item.get("property_type") != property_type:
            continue
        # m² fiyatı hesapla
        price_try = item["price_try"]
        price_per_m2 = price_try / item["area_m2"] if item["area_m2"] else None
        # Para birimini dönüştür
        price_converted = price_try * rate
        price_ppm2_converted = price_per_m2 * rate if price_per_m2 is not None else None
        entry = item.copy()
        # Yeni alanlar: dönüştürülmüş fiyatlar
        entry["currency"] = currency
        entry["price"] = round(price_converted, 2)
        entry["price_per_m2"] = round(price_ppm2_converted, 2) if price_ppm2_converted is not None else None
        filtered.append(entry)

    # Aykırı değer temizleme: IQR yöntemi
    ppm2_values_full = [f["price_per_m2"] for f in filtered if f.get("price_per_m2") is not None]
    lower_bound, upper_bound = None, None
    if remove_outliers and ppm2_values_full:
        q25_full, q75_full = statistics.quantiles(ppm2_values_full, n=4)[0], statistics.quantiles(ppm2_values_full, n=4)[2]
        iqr = q75_full - q25_full
        lower_bound = q25_full - 1.5 * iqr
        upper_bound = q75_full + 1.5 * iqr
        filtered = [f for f in filtered if f.get("price_per_m2") is None or (lower_bound <= f["price_per_m2"] <= upper_bound)]

    # Sıralama
    reverse = True
    if sort in {"price_per_m2", "price", "price_try"}:
        # price_try or price refers to original or converted? Using converted price for sorting.
        key_func = None
        if sort == "price_per_m2":
            key_func = lambda x: x.get("price_per_m2") or 0
        elif sort == "price":
            key_func = lambda x: x.get("price") or 0
        elif sort == "price_try":
            key_func = lambda x: x.get("price_try") or 0
        filtered.sort(key=key_func, reverse=reverse)

    # Özet istatistikler (dönüştürülmüş birim üzerinden)
    ppm2_values = [f["price_per_m2"] for f in filtered if f.get("price_per_m2") is not None]
    count = len(ppm2_values)
    if count > 0:
        mean_ppm2 = statistics.mean(ppm2_values)
        median_ppm2 = statistics.median(ppm2_values)
        q25, q75 = statistics.quantiles(ppm2_values, n=4)[0], statistics.quantiles(ppm2_values, n=4)[2]
    else:
        mean_ppm2 = median_ppm2 = q25 = q75 = None
    stats = {
        "count": count,
        "mean_ppm2": round(mean_ppm2, 2) if mean_ppm2 is not None else None,
        "median_ppm2": round(median_ppm2, 2) if median_ppm2 is not None else None,
        "p25": round(q25, 2) if q25 is not None else None,
        "p75": round(q75, 2) if q75 is not None else None,
        "currency": currency,
        "outliers_removed": remove_outliers,
    }

    return {
        "items": filtered,
        "stats": stats,
    }


@app.get("/stats")
async def get_stats(
    lat: float = Query(..., description="Merkez noktanın enlemi"),
    lon: float = Query(..., description="Merkez noktanın boylamı"),
    r: float = Query(35000.0, description="Yarıçap (metre)"),
    min_m2: float = Query(0.0, description="Minimum alan m²"),
    max_m2: float = Query(1e9, description="Maksimum alan m²"),
    max_age: Optional[int] = Query(None, description="Maksimum bina yaşı"),
    property_type: Optional[str] = Query(None, description="Emlak türü filtresi (apartment, house, villa)"),
    currency: str = Query("TRY", description="Fiyatları çevireceğiniz para birimi (TRY, USD, EUR)"),
    remove_outliers: bool = Query(False, description="IQR yöntemiyle aykırı değerleri çıkarmak için true"),
) -> Dict[str, Any]:
    """
    Sadece özet istatistikleri döndürür. `/listings` uç noktasının istatistik
    bölümündeki yapı kullanılır.
    """
    data = await get_listings(
        lat=lat,
        lon=lon,
        r=r,
        min_m2=min_m2,
        max_m2=max_m2,
        max_age=max_age,
        sort="price_per_m2",
        property_type=property_type,
        currency=currency,
        remove_outliers=remove_outliers,
    )
    return data["stats"]


# Mount static files
if os.path.exists("static"):
    app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
async def read_root():
    """Serve the main HTML interface"""
    if os.path.exists("static/index.html"):
        return FileResponse("static/index.html")
    else:
        return {"message": "API is running. Visit /docs for API documentation."}