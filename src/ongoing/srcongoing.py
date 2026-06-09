import requests as req
from bs4 import BeautifulSoup
from flask import Blueprint, jsonify, request
import traceback

ongoing_bp = Blueprint('ongoing', __name__)

@ongoing_bp.route("/ongoing", methods=["GET"])
def get_ongoing():
    page = request.args.get('page', 1)
    url = f"https://v18.kuramanime.ing/quick/ongoing?order_by=updated&page={page}"
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": "https://v18.kuramanime.ing/",
        "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8"
    }
    
    try:
        res = req.get(url, headers=headers, timeout=15)
        res.raise_for_status()

        if "Just a moment" in res.text or "cf-browser-verification" in res.text:
            return jsonify({
                "status": "error", 
                "message": "Kena blokir Cloudflare (Challenge Page)! Nggak bisa pake requests biasa."
            }), 403

        soup = BeautifulSoup(res.text, 'html.parser')
        ongoing_list = []
        
        # --- CARA BARU YANG LEBIH AMAN ---
        # Fokus cari elemen pembungkus utama tiap anime
        anime_items = soup.select('.col-lg-3, .col-md-4, .col-sm-6, .product__item, .anime__item')
        
        for item in anime_items:
            # Cari link UTAMA (biasanya tag <a> pertama yang ngebungkus gambar/judul)
            a_tag = item.find('a', href=True)
            if not a_tag or '/anime/' not in a_tag['href']:
                # Coba cari link di dalam elemen h5 (khusus Kuramanime)
                h5_a = item.select_one('h5 a, h4 a, h3 a')
                if h5_a and '/anime/' in h5_a['href']:
                    a_tag = h5_a
                else:
                    continue

            href = a_tag['href']
            
            # Ambil slug dan bersihkan dari /episode/xx
            raw_slug = href.split('/anime/')[-1].strip('/')
            if not raw_slug or "v18" in raw_slug: continue
            base_slug = raw_slug.split('/episode/')[0] if '/episode/' in raw_slug else raw_slug

            # 1. Ekstrak Judul
            title = ""
            # Prioritas 1: Cari dari tag Header (Paling Akurat)
            title_tag = item.select_one('h5, h4, h3')
            if title_tag:
                title = title_tag.text.strip()
            
            # Prioritas 2: Cari atribut 'title' pada gambar/link
            if not title or title == "Loading...":
                img = item.find('img')
                if img and img.get('title'):
                    title = img.get('title')
                elif a_tag.get('title'):
                    title = a_tag.get('title')
            
            # Bersihkan judul jika masih kotor
            if title:
                lines = [l.strip() for l in title.split('\n') if l.strip()]
                # Ambil string terpanjang yang bukan "Loading..." atau "SELESAI"
                clean_lines = [l for l in lines if l != "Loading..." and l != "SELESAI" and not l.startswith("Ep ")]
                if clean_lines:
                    title = max(clean_lines, key=len)

            # Jika masih kosong atau Loading, lewati anime ini biar JSON tetap rapi
            if not title or title == "Loading...":
                continue

            # 2. Ekstrak Gambar Cover
            cover_url = ""
            img_tag = item.find('img')
            if img_tag:
                cover_url = img_tag.get('src') or img_tag.get('data-src', '')
            else:
                bg_div = item.select_one('.set-bg')
                if bg_div and bg_div.get('data-setbg'):
                    cover_url = bg_div.get('data-setbg')
                    
            # 3. Ekstrak Label / Nomor Episode
            ep_tag = item.select_one('.ep, .episode')
            episode_text = ep_tag.text.strip() if ep_tag else ""

            # Cegah duplikat
            if not any(d.get('slug') == base_slug for d in ongoing_list):
                ongoing_list.append({
                    "judul": title,
                    "slug": base_slug,
                    "cover": cover_url,
                    "label": episode_text,
                })

        return jsonify({
            "status": "success",
            "page": int(page),
            "total_ditemukan": len(ongoing_list),
            "data": ongoing_list
        })
        
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": f"Error Scraper: {str(e)}",
            "traceback": traceback.format_exc()
        }), 500
