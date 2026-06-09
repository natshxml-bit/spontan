import cloudscraper
from bs4 import BeautifulSoup
from flask import Blueprint, jsonify
import re

home_bp = Blueprint('home', __name__)

DOMAIN = "https://v18.kuramanime.ing/"

def parse_card(item, domain):
    link = item.get("href", "")
    if not link or "/anime/" not in link:
        return None
    
    if link.startswith('/'):
        link = domain.rstrip('/') + link
    
    m = re.search(r'/anime/(\d+)/([^/]+)', link)
    if not m:
        return None
    anime_id = m.group(1)
    slug = m.group(2)
    full_slug = f"{anime_id}/{slug}"
    
    judul = "Unknown"
    for h5 in item.find_all("h5"):
        classes = h5.get("class") or []
        if any("sidebar-title" in c for c in classes):
            judul = h5.get_text(strip=True)
            break
    if judul == "Unknown":
        h5 = item.find("h5")
        if h5:
            judul = h5.get_text(strip=True)
    
    cover = ""
    bg = item.find("div", class_=lambda x: x and "set-bg" in x.split())
    if bg:
        cover = bg.get("data-setbg", "")
    if not cover:
        img = item.find("img")
        if img:
            cover = img.get("src") or img.get("data-src", "")
    
    ep = item.find("div", class_="ep")
    label = ep.get_text(strip=True) if ep else ""
    
    view = item.find("div", class_="view")
    quality = view.get_text(strip=True) if view else ""
    
    trending = bool(item.find("i", class_=re.compile("fa-fire")))
    
    status = ""
    dnone = item.find("div", class_="d-none")
    if dnone:
        status = dnone.get_text(strip=True)
    
    return {
        "judul": judul,
        "slug": full_slug,
        "anime_id": anime_id,
        "cover": cover,
        "label": label,
        "quality": quality,
        "is_trending": trending,
        "status": status,
        "url": link
    }

@home_bp.route("/", methods=["GET"])
def get_home():
    try:
        # === CLOUDSCRAPER: bypass Cloudflare / anti-bot ===
        scraper = cloudscraper.create_scraper()
        r = scraper.get(DOMAIN, timeout=15)
        
        if r.status_code != 200:
            return jsonify({"status": "error", "detail": f"HTTP {r.status_code}"}), r.status_code
        
        soup = BeautifulSoup(r.text, "html.parser")
        
        hasil = {
            "sedang_tayang": [],
            "selesai_tayang": [],
            "film_layar_lebar": []
        }
        
        containers = soup.find_all("div", class_="trending__product")
        
        for container in containers:
            h4 = container.find("h4")
            if not h4:
                continue
            
            text = h4.get_text(strip=True).upper()
            
            if "SEDANG TAYANG" in text:
                target = hasil["sedang_tayang"]
            elif "SELESAI TAYANG" in text:
                target = hasil["selesai_tayang"]
            elif "FILM LAYAR LEBAR" in text or "FILM" in text:
                target = hasil["film_layar_lebar"]
            else:
                continue
            
            gallery = container.find("div", class_="filter__gallery")
            if not gallery:
                continue
            
            seen = set()
            for item in gallery.find_all("a", href=re.compile(r"/anime/\d+/[^/]+")):
                link = item.get("href", "")
                if link in seen:
                    continue
                seen.add(link)
                
                card = parse_card(item, DOMAIN)
                if card:
                    target.append(card)
        
        return jsonify({
            "status": "success",
            "metadata": {
                "total_sedang_tayang": len(hasil["sedang_tayang"]),
                "total_selesai_tayang": len(hasil["selesai_tayang"]),
                "total_film": len(hasil["film_layar_lebar"]),
                "containers_found": len(containers),
                "response_len": len(r.text)
            },
            "data": hasil
        })
        
    except Exception as e:
        return jsonify({"status": "error", "detail": str(e)}), 500
