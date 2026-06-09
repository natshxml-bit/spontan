import re
import requests
from bs4 import BeautifulSoup
from flask import Blueprint, jsonify

detail_bp = Blueprint('detail', __name__)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7",
}

@detail_bp.route("/<path:slug>", methods=["GET"])
def get_info(slug):
    if not slug:
        return jsonify({"detail": "Slug anime tidak ditemukan di URL"}), 400

    try:
        domain_utama = "https://v18.kuramanime.ing"
        slug_clean = slug.strip('/')
        url_target = f"{domain_utama}/anime/{slug_clean}"
        
        response = requests.get(url_target, headers=HEADERS)
        if response.status_code != 200:
            return jsonify({"detail": f"Halaman tidak ditemukan (Status: {response.status_code})"}), 404
            
        soup = BeautifulSoup(response.text, "html.parser")
        
        # --- 1. AMBIL DATA DASAR ---
        title_container = soup.find("div", class_="anime__details__title")
        title = title_container.find("h3").text.strip() if title_container and title_container.find("h3") else "Judul Tidak Ditemukan"
        
        synopsis_tag = soup.find("p", id="synopsisField")
        synopsis = synopsis_tag.text.strip() if synopsis_tag else "Tidak ada sinopsis."
        
        cover_tag = soup.find("div", class_=lambda c: c and "anime__details__pic" in c and "set-bg" in c)
        cover_url = cover_tag.get("data-setbg") if cover_tag else ""

        # --- 2. AMBIL METADATA ---
        metadata = {}
        widget_tag = soup.find("div", class_="anime__details__widget")
        if widget_tag:
            for row in widget_tag.find_all("div", class_="row"):
                col3 = row.find("div", class_="col-3")
                col9 = row.find("div", class_="col-9")
                if col3 and col9:
                    label = col3.text.replace(":", "").strip()
                    value = " ".join(col9.text.split())
                    metadata[label.lower().replace(" ", "_")] = value

        # --- 3. AMBIL EPISODE (JURUS PUKAT HARIMAU + AUTO-GENERATE) ---
        episode_list = []
        seen_eps = set()
        max_ep_found = 0
        
        # Cari semua link episode pakai Regex
        pattern = rf"/anime/{re.escape(slug_clean)}/episode/(\d+)"
        for match in re.finditer(pattern, response.text):
            ep_number = int(match.group(1))
            if ep_number > max_ep_found:
                max_ep_found = ep_number
            
            slug_streaming = f"{slug_clean}/episode/{ep_number}"
            if slug_streaming not in seen_eps:
                seen_eps.add(slug_streaming)
                episode_list.append({"episode_text": f"Ep {ep_number}", "slug_streaming": slug_streaming})

        # Cek metadata episode
        meta_ep_int = int(metadata.get("episode", "0")) if metadata.get("episode", "0").isdigit() else 0
        true_total = max(max_ep_found, meta_ep_int)
        
        # Auto-generate kalau jumlah hasil scrape kurang dari total sebenarnya
        if true_total > len(episode_list):
            episode_list = [{"episode_text": f"Ep {i}", "slug_streaming": f"{slug_clean}/episode/{i}"} for i in range(1, true_total + 1)]
        else:
            episode_list.sort(key=lambda x: int(x["slug_streaming"].split("/")[-1]))

        return jsonify({
            "status": "success",
            "data": {
                "title": title,
                "slug_detail": slug_clean,
                "cover_url": cover_url,
                "synopsis": synopsis,
                "metadata": metadata,
                "total_episodes": len(episode_list),
                "episodes": episode_list
            }
        })

    except Exception as e:
        return jsonify({"detail": f"Error Internal Server: {str(e)}"}), 500
