#!/usr/bin/env python3
"""Build Pinterest catalog feeds for swimaquamarine.com.

feeds/feed_vn_vnd.csv  - Vietnam market, VND prices
feeds/feed_us_usd.csv  - United States market, USD prices

Prices are read from each product page exactly as shown to a Vietnam
visitor (ui-price__vnd / ui-price__usd), so they match the website.
"""
import csv, html, os, re, sys, time
import requests

STORE = "https://www.swimaquamarine.com"
BRAND = "Aquamarine"
CATEGORY = "Apparel & Accessories > Clothing > Swimwear"
OUT_DIR = "feeds"
FIELDS = ["id", "item_group_id", "title", "description", "link", "image_link",
          "additional_image_link", "price", "sale_price", "availability", "brand",
          "condition", "product_type", "google_product_category", "size", "color",
          "age_group", "gender"]
KIDS = re.compile(r"\b(kid|kids|girl|girls|boy|boys|baby|babies|child|children|toddler)\b", re.I)
GIRL = re.compile(r"\b(girl|girls)\b", re.I)
BOY = re.compile(r"\b(boy|boys)\b", re.I)
MEN = re.compile(r"\b(men|mens|men's|male)\b", re.I)

s = requests.Session()
s.headers["User-Agent"] = "Mozilla/5.0 (compatible; AquamarineFeedBuilder/1.0)"


def get(url, **kw):
    for attempt in range(5):
        r = s.get(url, timeout=30, **kw)
        if r.status_code in (429, 502, 503):
            time.sleep(5 * (attempt + 1))
            continue
        r.raise_for_status()
        return r
    r.raise_for_status()


def set_country(code):
    s.post(f"{STORE}/localization", timeout=30, data={
        "form_type": "localization", "_method": "put",
        "country_code": code, "return_to": "/"})


def all_products():
    out, page = [], 1
    while True:
        batch = get(f"{STORE}/products.json", params={"limit": 250, "page": page}).json()["products"]
        if not batch:
            return out
        out += batch
        page += 1


def clean(text):
    text = html.unescape(re.sub(r"<[^>]+>", " ", text or ""))
    return re.sub(r"\s+", " ", text).strip()[:10000]


def number(text):
    """'790.000₫' -> 790000 ; 'US$36' -> 36.0 ; 'US$36.50' -> 36.5"""
    t = re.sub(r"[^\d.,]", "", text)
    if re.fullmatch(r"\d{1,3}([.,]\d{3})+", t):
        return float(re.sub(r"[.,]", "", t))
    return float(t.replace(",", ""))


def part(block, cls):
    m = re.search(r'class="' + cls + r'"[^>]*>(.*?)</span>\s*</span>', block, re.S)
    if not m:
        return None, None
    inner = m.group(1)
    now = re.search(r'ui-price__now[^>]*>([^<]+)', inner)
    was = re.search(r'ui-price__(?:was|compare|old)[^>]*>([^<]+)', inner)
    return (number(now.group(1)) if now else None,
            number(was.group(1)) if was else None)


def page_prices(handle):
    page = get(f"{STORE}/products/{handle}").text
    m = re.search(r'class="pdp__price".{0,1500}', page, re.S)
    if not m:
        return None
    block = m.group(0)
    vnd_now, vnd_was = part(block, "ui-price__vnd")
    usd_now, usd_was = part(block, "ui-price__usd")
    if vnd_now is None or usd_now is None:
        return None
    return {"vnd": (vnd_now, vnd_was), "usd": (usd_now, usd_was)}


def opt(product, variant, names):
    for i, o in enumerate(product.get("options", []), start=1):
        if o["name"].strip().lower() in names:
            return variant.get(f"option{i}") or ""
    return ""


def fmt(value, cur):
    return f"{int(round(value))} VND" if cur == "VND" else f"{value:.2f} USD"


def rows_for(product, prices, cur):
    text = " ".join([product["title"], product.get("product_type", ""), " ".join(product.get("tags", []))])
    kids = bool(KIDS.search(text))
    gender = ("female" if GIRL.search(text) else "male" if BOY.search(text) else "unisex") if kids \
        else ("male" if MEN.search(text) else "female")
    images = product.get("images", [])
    by_id = {img["id"]: img["src"] for img in images}
    variants = product["variants"]
    shown = next((v for v in variants if v.get("available")), variants[0])
    now, was = prices["vnd" if cur == "VND" else "usd"]
    rows, skipped = [], 0
    for v in variants:
        if v["price"] != shown["price"]:
            skipped += 1  # page only shows one price; skip variants priced differently
            continue
        img = by_id.get(v.get("image_id")) or (images[0]["src"] if images else "")
        if not img:
            skipped += 1
            continue
        extra = [i["src"] for i in images if i["src"] != img][:10]
        size = opt(product, v, {"size", "kích thước", "kich thuoc"})
        color = opt(product, v, {"color", "colour", "màu", "mau", "màu sắc"})
        suffix = " - ".join(x for x in (size, color) if x)
        on_sale = was is not None and was > now
        rows.append({
            "id": v["id"], "item_group_id": product["id"],
            "title": (product["title"] + (" - " + suffix if suffix else ""))[:500],
            "description": clean(product.get("body_html")) or product["title"],
            "link": f"{STORE}/products/{product['handle']}?variant={v['id']}",
            "image_link": img, "additional_image_link": ",".join(extra),
            "price": fmt(was if on_sale else now, cur),
            "sale_price": fmt(now, cur) if on_sale else "",
            "availability": "in stock" if v.get("available") else "out of stock",
            "brand": BRAND, "condition": "new",
            "product_type": product.get("product_type", ""),
            "google_product_category": CATEGORY,
            "size": size, "color": color,
            "age_group": "kids" if kids else "adult", "gender": gender,
        })
    return rows, skipped


def write(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def main():
    set_country("VN")
    products = all_products()
    print(f"Products found: {len(products)}")
    if not products:
        sys.exit("No products returned - not overwriting feeds.")
    vn, us, failed, skipped = [], [], [], 0
    for p in products:
        try:
            prices = page_prices(p["handle"])
        except requests.RequestException as e:
            prices = None
            print(f"  ! {p['handle']}: {e}")
        if not prices:
            failed.append(p["handle"])
            continue
        r1, s1 = rows_for(p, prices, "VND")
        r2, _ = rows_for(p, prices, "USD")
        vn += r1
        us += r2
        skipped += s1
        time.sleep(0.3)
    if len(failed) > 0.2 * len(products):
        sys.exit(f"Could not read prices for {len(failed)} of {len(products)} products - not overwriting feeds.")
    os.makedirs(OUT_DIR, exist_ok=True)
    write(os.path.join(OUT_DIR, "feed_vn_vnd.csv"), vn)
    write(os.path.join(OUT_DIR, "feed_us_usd.csv"), us)
    kids = sum(1 for r in vn if r["age_group"] == "kids")
    print(f"VND rows: {len(vn)} | USD rows: {len(us)} | kids rows: {kids} | adult rows: {len(vn) - kids}")
    print(f"Variants skipped (different price or no image): {skipped}")
    if failed:
        print(f"Products with no readable price ({len(failed)}): {', '.join(failed)}")
    for r in vn[:3] + us[:3]:
        print(f"  {r['title']} | {r['price']} {r['sale_price']} | {r['availability']} | {r['age_group']}/{r['gender']}")


if __name__ == "__main__":
    main()
