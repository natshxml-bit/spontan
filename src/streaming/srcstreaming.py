import requests as req
from flask import Blueprint, jsonify, request, Response
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
import urllib.parse
import time
import threading

streaming_bp = Blueprint('streaming', __name__)

# ==========================================
# 1. SETUP CACHE 
# ==========================================
video_cache = {}
CACHE_EXPIRE = 7200

# ==========================================
# 2. SETUP SELENIUM (EXTREME LIGHTWEIGHT MODE)
# ==========================================
chrome_options = Options()
chrome_options.add_argument('--headless')
chrome_options.add_argument('--no-sandbox')
chrome_options.add_argument('--disable-dev-shm-usage')
chrome_options.add_argument('--disable-gpu')
chrome_options.add_argument('--mute-audio')
chrome_options.add_argument('--disable-extensions')
chrome_options.add_argument('--disable-notifications')
chrome_options.add_argument('--disable-blink-features=AutomationControlled')

# 🚀 TAMBAHAN FLAG OPTIMASI CPU & RAM EKSTREM
chrome_options.add_argument('--disable-background-networking')
chrome_options.add_argument('--disable-background-timer-throttling')
chrome_options.add_argument('--disable-client-side-phishing-detection')
chrome_options.add_argument('--disable-default-apps')
chrome_options.add_argument('--disable-hang-monitor')
chrome_options.add_argument('--disable-popup-blocking')
chrome_options.add_argument('--disable-prompt-on-repost')
chrome_options.add_argument('--disable-sync')
chrome_options.add_argument('--metrics-recording-only')
chrome_options.add_argument('--no-first-run')
chrome_options.add_argument('--safebrowsing-disable-auto-update')
chrome_options.add_argument('--disable-features=site-per-process') # Hemat RAM drastis
chrome_options.add_argument('--blink-settings=imagesEnabled=false') # Matiin render gambar dari mesinnya langsung

chrome_options.page_load_strategy = 'eager'

prefs = {
    "profile.managed_default_content_settings.images": 2, 
    "profile.managed_default_content_settings.stylesheets": 2, 
    "profile.managed_default_content_settings.fonts": 2,
    "profile.default_content_setting_values.popups": 2,
    "profile.managed_default_content_settings.media_stream": 2 # Blokir pre-load media bawaan
}
chrome_options.add_experimental_option("prefs", prefs)

chrome_options.binary_location = '/data/data/com.termux/files/usr/bin/chromium-browser'
service = Service('/data/data/com.termux/files/usr/bin/chromedriver')

print("🔥 Menyiapkan Browser Standby Extreme Ringan...")
global_driver = webdriver.Chrome(service=service, options=chrome_options)
driver_lock = threading.Lock()

# ========================================================
# JURUS RAHASIA: BRUTAL CDP NETWORK BLOCKER
# ========================================================
global_driver.execute_cdp_cmd('Network.enable', {})
global_driver.execute_cdp_cmd('Network.setBlockedURLs', {
    'urls': [
        # Blokir layanan pihak ketiga
        '*googletagmanager.com*', '*telegram.org*', '*kuramachat.com*', '*onesignal.com*', 
        '*google-analytics.com*', '*doubleclick.net*', '*facebook.net*',
        # Blokir SEMUA ekstensi file statis (Bikin load HTML instan)
        '*.jpg', '*.jpeg', '*.png', '*.gif', '*.webp', '*.svg', '*.ico', 
        '*.css', '*.woff', '*.woff2', '*.ttf', '*.eot',
        '*.xml', '*banner*'
    ]
})
print("✅ Browser Ready & Mode Brutal Aktif!")

# ==========================================
# 3. ROUTE PROXY
# ==========================================
@streaming_bp.route("/proxy_play")
def proxy_play():
    video_url = request.args.get('url')
    if not video_url: return "URL tidak ditemukan", 400
    session = req.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Mobile Safari/537.36", 
        "Referer": "https://v18.kuramanime.ing/", 
        "Origin": "https://v18.kuramanime.ing"
    })
    range_header = request.headers.get('Range', None)
    if range_header: session.headers['Range'] = range_header
    try:
        resp = session.get(video_url, stream=True, verify=False, timeout=30, allow_redirects=True)
        excluded = ['content-encoding', 'content-length', 'transfer-encoding', 'connection']
        resp_headers = [(name, value) for (name, value) in resp.raw.headers.items() if name.lower() not in excluded]
        if 'content-length' in resp.headers: resp_headers.append(('Content-Length', resp.headers['content-length']))
        return Response(resp.iter_content(chunk_size=1024 * 1024), status=resp.status_code, content_type=resp.headers.get('content-type', 'video/mp4'), headers=resp_headers)
    except Exception as e:
        return f"Error Proxy: {str(e)}", 500

# ==========================================
# 4. ROUTE STREAMING UTAMA
# ==========================================
@streaming_bp.route("/<path:slug_streaming>", methods=["GET"])
def get_video(slug_streaming):
    current_time = time.time()
    if slug_streaming in video_cache:
        if current_time - video_cache[slug_streaming]['timestamp'] < CACHE_EXPIRE:
            return jsonify(video_cache[slug_streaming]['data'])
        else:
            del video_cache[slug_streaming] 

    try:
        domain_utama = "https://v18.kuramanime.ing"
        slug_clean = slug_streaming.strip('/')
        url_target = f"{domain_utama}/anime/{slug_clean}"
        
        with driver_lock:
            global_driver.get(url_target)
            
            try:
                # 🚀 KUNCI SPEED: poll_frequency=0.1 bikin dia ngecek per 100ms. 
                # Begitu video muncul di detik 1.1, dia langsung tangkep tanpa nunggu genap.
                WebDriverWait(global_driver, 2.5, poll_frequency=0.1).until(
                    lambda d: d.execute_script("return document.querySelectorAll('video source').length > 0 || document.querySelectorAll('video').length > 0")
                )
            except:
                pass 
            
            js_extracted = global_driver.execute_script("""
                var results = {};
                var sources = document.querySelectorAll('video source');
                for (var i = 0; i < sources.length; i++) {
                    var src = sources[i].src;
                    if (!src || src.startsWith('blob:')) continue;
                    var res = sources[i].getAttribute('size') || sources[i].getAttribute('label');
                    if (!res) {
                        if (src.includes('720p')) res = '720p';
                        else if (src.includes('480p')) res = '480p';
                        else if (src.includes('360p')) res = '360p';
                    } else res = res + (String(res).includes('p') ? '' : 'p');
                    if (res) results[res] = src;
                }
                if (Object.keys(results).length === 0) {
                    var vids = document.querySelectorAll('video');
                    for(var i=0; i<vids.length; i++){
                        var src = vids[i].src || vids[i].currentSrc;
                        if (src && !src.startsWith('blob:')) {
                            if (src.includes('720p')) results['720p'] = src;
                            else if (src.includes('480p')) results['480p'] = src;
                            else if (src.includes('360p')) results['360p'] = src;
                            else results['Default'] = src;
                        }
                    }
                }
                return results;
            """)

        video_urls = {}
        raw_urls = {}

        if js_extracted:
            for label, vid_url in js_extracted.items():
                if '.my.id' in vid_url or 'google' in vid_url or 'drive' in vid_url:
                    video_urls[label] = f"/api/streaming/proxy_play?url={urllib.parse.quote(vid_url)}"
                    raw_urls[label] = vid_url

        if video_urls and len(video_urls) == 1:
            only_key = list(video_urls.keys())[0]
            only_raw_url = raw_urls[only_key]
            if '480p.mp4' in only_raw_url:
                url_720, url_360 = only_raw_url.replace('480p.mp4', '720p.mp4'), only_raw_url.replace('480p.mp4', '360p.mp4')
                video_urls['720p'], raw_urls['720p'] = f"/api/streaming/proxy_play?url={urllib.parse.quote(url_720)}", url_720
                video_urls['360p'], raw_urls['360p'] = f"/api/streaming/proxy_play?url={urllib.parse.quote(url_360)}", url_360
                if only_key == "Default":
                    video_urls['480p'] = video_urls.pop('Default')
                    raw_urls['480p'] = raw_urls.pop('Default')

        if not video_urls:
            return jsonify({"detail": "Gagal nge-scrape. Video gak nemu."}), 404
        
        best_url = next((video_urls[p] for p in ['720p', '480p', '360p'] if p in video_urls), list(video_urls.values())[0])

        response_data = {
            "status": "success",
            "server_type": "proxy_multi_resolution_balanced",
            "video_url": best_url,         
            "semua_resolusi": video_urls,  
            "raw_urls": raw_urls
        }
        
        video_cache[slug_streaming] = {'timestamp': time.time(), 'data': response_data}
        return jsonify(response_data)

    except Exception as e:
        return jsonify({"detail": f"Error Server: {str(e)}"}), 500
