import requests as req
from bs4 import BeautifulSoup
from flask import Blueprint, jsonify, request
import re
import traceback
from datetime import datetime, timedelta

schedule_bp = Blueprint('schedule', __name__)

def clean_text(text):
    if not text:
        return ""
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

def extract_judul_dari_teks(text):
    """Bersihin teks dari pattern non-judul"""
    text = re.sub(r'Loading\.\.\.\s*', '', text, flags=re.IGNORECASE)
    text = re.sub(r'Selanjutnya:\s*', '', text, flags=re.IGNORECASE)
    text = re.sub(r'Ep\s*\d+\s*', '', text, flags=re.IGNORECASE)
    text = re.sub(r'(Senin|Selasa|Rabu|Kamis|Jumat|Sabtu|Minggu)[,\s]*\(?\s*\d{2}:\d{2}\s*WIB\)?', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\d{2}:\d{2}\s*WIB', '', text, flags=re.IGNORECASE)
    text = re.sub(r'TV\s*HD', '', text, flags=re.IGNORECASE)
    text = re.sub(r'ONA\s*WEB-DL', '', text, flags=re.IGNORECASE)
    text = re.sub(r'TV\s*WEB-DL', '', text, flags=re.IGNORECASE)
    text = re.sub(r'BD', '', text, flags=re.IGNORECASE)
    text = re.sub(r'^\d+\.\d+\s*', '', text)
    text = re.sub(r'\s*\d+\.\d+\s*$', '', text)
    return clean_text(text)

def infer_status(waktu_rilis, scheduled_day):
    """Infer status dari waktu rilis vs waktu sekarang (WIB)"""
    if not waktu_rilis:
        return ""
    
    try:
        time_match = re.search(r'(\d{2}):(\d{2})', waktu_rilis)
        if not time_match:
            return ""
        
        hour, minute = int(time_match.group(1)), int(time_match.group(2))
        
        now = datetime.utcnow() + timedelta(hours=7)
        release_time = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        
        if now >= release_time:
            return "Sudah Tayang"
        else:
            return "Belum Tayang"
    except:
        return ""

@schedule_bp.route("/schedule", methods=["GET"])
def get_schedule():
    day = request.args.get('day', 'sunday')
    
    day_map = {
        'senin': 'monday', 'selasa': 'tuesday', 'rabu': 'wednesday',
        'kamis': 'thursday', 'jumat': 'friday', 'sabtu': 'saturday',
        'minggu': 'sunday', 'tidak_tentu': 'unknown', 'mode_teks': 'text',
        'semua': 'all', 'all': 'all'
    }
    scheduled_day = day_map.get(day.lower(), day.lower())
    url = f"https://v18.kuramanime.ing/schedule?scheduled_day={scheduled_day}"
    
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
        schedule_list = []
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
                link_text = clean_text(link.get_text(separator=' ', strip=True))
                title = extract_judul_dari_teks(link_text)
            if not title or len(title) < 3:
                title = base_slug.split('/')[-1].replace('-', ' ').title()
            
            bad_keywords = ['dilihat terbanyak', 'lihat semua', 'loading...', 'jadwal rilis', 'hari:', 'mode teks', 'selanjutnya']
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
            
            # Fallback: cari div/picture dengan background image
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

            # === WAKTU RILIS ===
            waktu_rilis = ""
            match = re.search(
                r'(Senin|Selasa|Rabu|Kamis|Jumat|Sabtu|Minggu)[,\s]*\(?\s*(\d{2}:\d{2})\s*WIB\)?', 
                card_text, re.IGNORECASE
            )
            if match:
                waktu_rilis = f"{match.group(1)} ({match.group(2)} WIB)"
            else:
                match2 = re.search(r'(\d{2}:\d{2})\s*WIB', card_text)
                if match2:
                    waktu_rilis = f"{match2.group(1)} WIB"

            # === STATUS ===
            status_tayang = infer_status(waktu_rilis, scheduled_day)

            # === EPISODE ===
            episode = ""
            ep_match = re.search(r'Selanjutnya:\s*Ep\s*(\d+)', card_text, re.IGNORECASE)
            if not ep_match:
                ep_match = re.search(r'Ep\s*(\d+)', card_text, re.IGNORECASE)
            if ep_match:
                episode = f"Ep {ep_match.group(1)}"

            schedule_list.append({
                "judul": title,
                "slug": base_slug,
                "cover": cover_url,
                "waktu_rilis": waktu_rilis,
                "status": status_tayang,
                "episode_selanjutnya": episode,
            })

        return jsonify({
            "status": "success",
            "day": day,
            "scheduled_day": scheduled_day,
            "total_ditemukan": len(schedule_list),
            "data": schedule_list
        })
        
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": f"Error Scraper: {str(e)}",
            "traceback": traceback.format_exc()
        }), 500
