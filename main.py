from flask import Flask, jsonify
from flask_cors import CORS

# Import Blueprint dari folder src
from src.home.srchome import home_bp
from src.streaming.srcstreaming import streaming_bp
from src.detail.srcdetail import detail_bp
from src.ongoing.srcongoing import ongoing_bp
from src.completed.srccompleted import completed_bp
from src.movie.srcmovie import movie_bp
from src.az.srcaz import az_bp
from src.popular.srcpopular import popular_bp
from src.schedule.srcschedule import schedule_bp
from src.donghua.srcdonghua import donghua_bp
from src.genre.srcgenre import genre_bp
from src.search.srcsearch import search_bp  # <--- IMPORT SEARCH BP

app = Flask(__name__)
CORS(app)
app.config['JSON_AS_ASCII'] = False

# Daftarkan router dan pasang prefix URL-nya
app.register_blueprint(home_bp, url_prefix='/api/home')
app.register_blueprint(detail_bp, url_prefix='/api/detail') 
app.register_blueprint(streaming_bp, url_prefix='/api/streaming')
app.register_blueprint(ongoing_bp, url_prefix='/api')
app.register_blueprint(completed_bp, url_prefix='/api')
app.register_blueprint(movie_bp, url_prefix='/api')
app.register_blueprint(az_bp, url_prefix='/api')
app.register_blueprint(popular_bp, url_prefix='/api')
app.register_blueprint(schedule_bp, url_prefix='/api')
app.register_blueprint(donghua_bp, url_prefix='/api')
app.register_blueprint(genre_bp, url_prefix='/api')
app.register_blueprint(search_bp, url_prefix='/api')  # <--- REGISTER SEARCH BP

@app.route("/", methods=["GET"])
def index():
    return jsonify({
        "author": "natshi",
        "status": "online",
        "message": "Gunakan secara bijak",
        "available_endpoints": {
            "home": "/api/home",
            "ongoing": "/api/ongoing",
            "completed": "/api/completed",
            "movie": "/api/movie",
            "az": "/api/az",
            "popular": "/api/popular",
            "schedule": "/api/schedule?day=sunday",
            "donghua": "/api/donghua?page=1",
            "genre": "/api/genre",
            "genre_detail": "/api/genre/action?page=1",
            "search": "/api/search?query=youkoso&page=1",  # <--- INFO ENDPOINT SEARCH
            "detail": "/api/detail/<slug_anime>", 
            "streaming": "/api/streaming/<slug_streaming>" 
        }
    })

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
