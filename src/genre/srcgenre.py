import requests as req
from bs4 import BeautifulSoup
from flask import Blueprint, jsonify, request
import re
import traceback

genre_bp = Blueprint('genre', __name__)

def clean_text(text):
    if not text:
        return ""
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

@genre_bp.route("/genre", methods=["GET"])
def get_genre():
    url = "https://v18.kuramanime.ing/properties/genre"
    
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
                "message": "Kena blokir Cloudflare!"
            }), 403

        soup = BeautifulSoup(res.text, 'html.parser')
        genre_list = []
        processed_slugs = set()
        
        for link in soup.find_all('a', href=re.compile(r'/(genre|properties/genre)/')):
            href = link.get('href', '').strip()
            if not href:
                continue
            
            # Extract slug bersih (tanpa query string)
            slug = href.strip('/').split('/')[-1].split('?')[0]
            if not slug or slug == 'genre' or slug in processed_slugs:
                continue
            processed_slugs.add(slug)
            
            # Nama genre dari teks link
            name = clean_text(link.get_text())
            
            # Kalau teks kosong, coba dari title attribute
            if not name:
                name = clean_text(link.get('title') or '')
            
            # Fallback: format slug jadi readable
            if not name:
                name = slug.replace('-', ' ').replace('_', ' ').title()
            
            # Skip item aneh
            bad_keywords = ['loading...', 'lihat semua', 'dilihat terbanyak']
            if any(k in name.lower() for k in bad_keywords):
                continue
            
            # Hitung jumlah anime (kalau ada di teks sekitar)
            count = ""
            link_text = clean_text(link.get_text(separator=' ', strip=True))
            count_match = re.search(r'[\(\-]\s*([\d,\.]+)\s*\)?', link_text)
            if count_match:
                count = count_match.group(1).replace(',', '').replace('.', '')
            
            # Bersihin URL
            full_url = href if href.startswith('http') else f"https://v18.kuramanime.ing{href}"
            
            genre_list.append({
                "nama": name,
                "slug": slug,
                "jumlah_anime": count or "N/A",
                "url": full_url
            })

        # Sort alphabetically
        genre_list.sort(key=lambda x: x['nama'].lower())

        return jsonify({
            "status": "success",
            "total_genre": len(genre_list),
            "data": genre_list
        })
        
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": f"Error Scraper: {str(e)}",
            "traceback": traceback.format_exc()
        }), 500


@genre_bp.route("/genre/<path:slug>", methods=["GET"])
def get_genre_detail(slug):
    page = request.args.get('page', 1, type=int)
    order_by = request.args.get('order_by', 'ascending')
    
    # Bersihin slug kalau kebawa query string
    clean_slug = slug.split('?')[0]
    
    url = f"https://v18.kuramanime.ing/properties/genre/{clean_slug}?order_by={order_by}&page={page}"
    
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
                "message": "Kena blokir Cloudflare!"
            }), 403

        soup = BeautifulSoup(res.text, 'html.parser')
        anime_list = []
        processed_slugs = set()
        
        for card in soup.find_all(['div', 'article', 'li']):
            classes = ' '.join(card.get('class', []))
            
            if not any(k in classes for k in ['col-lg-4', 'col-md-6', 'col-sm-6']):
                continue
            
            if any(k in classes for k in ['sidebar', 'widget', 'comment']):
                continue
            
            links = card.find_all('a', href=re.compile(r'/anime/'))
            if not links:
                continue
            
            link = links[0]
            href = link.get('href', '')
            if not href or '/anime/' not in href:
                continue
                
            raw_slug = href.split('/anime/')[-1].strip('/')
            if not raw_slug or "v18" in raw_slug:
                continue
            base_slug = raw_slug.split('/episode/')[0] if '/episode/' in raw_slug else raw_slug
            
            if base_slug in processed_slugs:
                continue
            processed_slugs.add(base_slug)
            
            img = card.find('img')
            card_text = clean_text(card.get_text(separator=' ', strip=True))
            
            # === JUDUL ===
            title = ""
            if img:
                title = clean_text(img.get('alt') or img.get('title') or '')
            if not title:
                title = clean_text(link.get('title') or '')
            if not title:
                for tag in ['h5', 'h4', 'h3', 'h2', 'h1']:
                    t = card.select_one(tag)
                    if t:
                        title = clean_text(t.get_text())
                        if title and len(title) > 3:
                            break
            if not title or len(title) < 3:
                title = base_slug.split('/')[-1].replace('-', ' ').title()
            
            bad_keywords = ['dilihat terbanyak', 'lihat semua', 'loading...', 'jadwal rilis']
            if any(k in title.lower() for k in bad_keywords):
                continue

            # === COVER ===
            cover_url = ""
            if img:
                cover_url = (img.get('src') or 
                           img.get('data-src') or 
                           img.get('data-original') or 
                           img.get('data-setbg') or 
                           img.get('data-bg') or 
                           img.get('data-background') or
                           img.get('srcset', '').split(',')[0].strip().split(' ')[0])
            
            if not cover_url:
                bg_el = card.select_one('[data-setbg], [data-bg], [data-background], [style*="background"], picture source')
                if bg_el:
                    cover_url = (bg_el.get('data-setbg') or 
                                bg_el.get('data-bg') or 
                                bg_el.get('data-background') or
                                bg_el.get('srcset', '').split(',')[0].strip().split(' ')[0])
                    if not cover_url:
                        style = bg_el.get('style', '')
                        url_match = re.search(r'url\(["\']?(.*?)["\']?\)', style)
                        if url_match:
                            cover_url = url_match.group(1)

            # === RATING ===
            rating = ""
            rating_match = re.search(r'(\d+\.\d{1,2})', card_text)
            if rating_match:
                rating = rating_match.group(1)

            # === STATUS ===
            status = ""
            if "completed" in card_text.lower() or "selesai" in card_text.lower():
                status = "Completed"
            elif "ongoing" in card_text.lower() or "berjalan" in card_text.lower():
                status = "Ongoing"

            # === TYPE ===
            anime_type = ""
            type_match = re.search(r'\b(TV|ONA|OVA|Movie|Special|BD)\b', card_text, re.IGNORECASE)
            if type_match:
                anime_type = type_match.group(1).upper()

            anime_list.append({
                "judul": title,
                "slug": base_slug,
                "cover": cover_url,
                "rating": rating or "N/A",
                "status": status,
                "type": anime_type,
            })

        return jsonify({
            "status": "success",
            "genre": clean_slug,
            "page": page,
            "total_ditemukan": len(anime_list),
            "data": anime_list
        })
        
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": f"Error Scraper: {str(e)}",
            "traceback": traceback.format_exc()
        }), 500
