import spotipy
from spotipy.oauth2 import SpotifyOAuth
from flask import Flask, render_template, request, jsonify
import sqlite3
from datetime import datetime

app = Flask(__name__)

# --- Spotify API設定 ---
CLIENT_ID = 'd7f521583e9f4a60a419198031ae4c4e'
CLIENT_SECRET = 'c765cc1ca3374fc2900f8f8f48601480'
REDIRECT_URI = 'http://MyMusic.com:5000/callback'

sp_oauth = SpotifyOAuth(CLIENT_ID, CLIENT_SECRET, REDIRECT_URI, scope="user-library-read")

def get_db():
    conn = sqlite3.connect('music.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        conn.execute('''CREATE TABLE IF NOT EXISTS Songs (
            spotify_id TEXT PRIMARY KEY,
            track_name TEXT NOT NULL,
            artist_name TEXT NOT NULL,
            user_tag TEXT,
            memo TEXT,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )''')

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/callback')
def callback():
    # Spotifyから送られてくる code を使ってトークンを取得
    code = request.args.get('code')
    if code:
        sp_oauth.get_access_token(code)
    # 認証が終わったらメイン画面へ戻す
    return '<script>window.location.href="/";</script>'

# 1. 楽曲検索機能（ここでSpotify認証のチェックを行います）
@app.route('/api/search')
def search():
    q = request.args.get('q', '')
    token_info = sp_oauth.get_cached_token()
    
    # もし認証トークンがない、または期限切れなら認証URLをフロントに返す
    if not token_info:
        auth_url = sp_oauth.get_authorize_url()
        return jsonify({"auth_url": auth_url}), 401

    # トークンがある場合はSpotifyで検索を実行
    sp = spotipy.Spotify(auth=token_info['access_token'])
    results = sp.search(q=q, limit=10, type='track')
    
    tracks = []
    for item in results['tracks']['items']:
        tracks.append({
            'spotify_id': item['id'],
            'track_name': item['name'],
            'artist_name': item['artists'][0]['name']
        })
    return jsonify(tracks)

# 全件取得 (updated_at 降順)
@app.route('/api/songs', methods=['GET'])
def get_songs():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM Songs ORDER BY updated_at DESC").fetchall()
        return jsonify([dict(row) for row in rows])

# 特定の1件を取得 (修正時のDB再読込用)
@app.route('/api/songs/<sid>', methods=['GET'])
def get_song(sid):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM Songs WHERE spotify_id = ?", (sid,)).fetchone()
        return jsonify(dict(row)) if row else (jsonify({"error": "Not found"}), 404)

# DB内キーワード検索
@app.route('/api/songs/db_search')
def db_search():
    keyword = request.args.get('q', '')
    with get_db() as conn:
        query = "SELECT * FROM Songs WHERE artist_name LIKE ? OR user_tag LIKE ? ORDER BY updated_at DESC"
        rows = conn.execute(query, (f'%{keyword}%', f'%{keyword}%')).fetchall()
        return jsonify([dict(row) for row in rows])

# データベース登録
@app.route('/api/songs', methods=['POST'])
def register_song():
    data = request.json
    sid = data.get('spotify_id')
    with get_db() as conn:
        exists = conn.execute("SELECT 1 FROM Songs WHERE spotify_id = ?", (sid,)).fetchone()
        if exists:
            return jsonify({"message": "この曲は既に登録済みです"}), 409
        
        conn.execute('''
            INSERT INTO Songs (spotify_id, track_name, artist_name, user_tag, memo, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (sid, data['track_name'], data['artist_name'], data.get('user_tag'), data.get('memo'), datetime.now()))
    return jsonify({"message": "登録完了"}), 201

# 今日の一曲
@app.route('/api/songs/random')
def random_song():
    with get_db() as conn:
        row = conn.execute("SELECT * FROM Songs ORDER BY RANDOM() LIMIT 1").fetchone()
        if not row:
            return jsonify({"message": "まずは曲を検索して登録してください"}), 404
        return jsonify(dict(row))

# 更新
@app.route('/api/songs/<sid>', methods=['PUT'])
def update_song(sid):
    data = request.json
    with get_db() as conn:
        conn.execute("UPDATE Songs SET user_tag = ?, memo = ?, updated_at = ? WHERE spotify_id = ?",
                     (data.get('user_tag'), data.get('memo'), datetime.now(), sid))
    return jsonify({"message": "更新完了"})

# 削除
@app.route('/api/songs/<sid>', methods=['DELETE'])
def delete_song(sid):
    with get_db() as conn:
        conn.execute("DELETE FROM Songs WHERE spotify_id = ?", (sid,))
    return jsonify({"message": "削除しました"})

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5000, host='0.0.0.0')