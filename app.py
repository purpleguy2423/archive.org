from flask import Flask, render_template, request, redirect, url_for, jsonify, flash
import requests
import os
import subprocess
from urllib.parse import quote

app = Flask(__name__)
app.config['SECRET_KEY'] = 'archive-browser-key'
DOWNLOAD_DIR = os.path.join(os.getcwd(), 'downloads')

@app.route('/download_to_server', methods=['POST'])
def download_to_server():
    identifier = request.form.get('identifier')
    filename = request.form.get('filename')
    download_url = request.form.get('download_url')
    
    if not identifier or not filename or not download_url:
        flash('Missing download information', 'error')
        return redirect(url_for('item_details', identifier=identifier))
    
    # Ensure download directory exists
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
    
    # Run curl in background
    target_path = os.path.join(DOWNLOAD_DIR, filename)
    try:
        # Quote the URL to avoid shell/curl parsing issues
        subprocess.Popen(['curl', '-L', download_url, '-o', target_path])
        flash(f'Download started for {filename}. It will be saved in the downloads folder.', 'success')
    except Exception as e:
        flash(f'Error starting download: {str(e)}', 'error')
        
    return redirect(url_for('item_details', identifier=identifier))

ARCHIVE_API = "https://archive.org"
ARCHIVE_SEARCH_API = "https://archive.org/advancedsearch.php"
ARCHIVE_METADATA_API = "https://archive.org/metadata"

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/search')
def search():
    query = request.args.get('q', '')
    page = int(request.args.get('page', 1))
    media_type = request.args.get('mediatype', '')
    rows = 20
    
    if not query:
        return render_template('search.html', results=[], query='', page=1, total_pages=0)
    
    search_query = query
    if media_type:
        search_query = f"{query} AND mediatype:{media_type}"
    
    params = {
        'q': search_query,
        'fl[]': ['identifier', 'title', 'description', 'mediatype', 'creator', 'date', 'downloads'],
        'sort[]': 'downloads desc',
        'rows': rows,
        'page': page,
        'output': 'json'
    }
    
    try:
        response = requests.get(ARCHIVE_SEARCH_API, params=params, timeout=15)
        data = response.json()
        results = data.get('response', {}).get('docs', [])
        total = data.get('response', {}).get('numFound', 0)
        total_pages = (total + rows - 1) // rows
    except Exception as e:
        results = []
        total_pages = 0
        print(f"Search error: {e}")
    
    return render_template('search.html', 
                         results=results, 
                         query=query, 
                         page=page, 
                         total_pages=total_pages,
                         media_type=media_type)

@app.route('/item/<identifier>')
def item_details(identifier):
    try:
        response = requests.get(f"{ARCHIVE_METADATA_API}/{identifier}", timeout=15)
        data = response.json()
        metadata = data.get('metadata', {})
        files = data.get('files', [])
        
        downloadable_files = []
        for f in files:
            if f.get('name') and not f.get('name', '').endswith('_meta.xml'):
                file_info = {
                    'name': f.get('name'),
                    'size': f.get('size', 'Unknown'),
                    'format': f.get('format', 'Unknown'),
                    'download_url': f"https://archive.org/download/{identifier}/{quote(f.get('name', ''))}"
                }
                downloadable_files.append(file_info)
        
        return render_template('item.html', 
                             identifier=identifier,
                             metadata=metadata, 
                             files=downloadable_files)
    except Exception as e:
        return render_template('error.html', error=str(e))

@app.route('/browse')
def browse():
    collection = request.args.get('collection', '')
    page = int(request.args.get('page', 1))
    rows = 20
    
    popular_collections = [
        {'id': 'movies', 'name': 'Movies', 'icon': '🎬'},
        {'id': 'audio', 'name': 'Audio', 'icon': '🎵'},
        {'id': 'texts', 'name': 'Books & Texts', 'icon': '📚'},
        {'id': 'software', 'name': 'Software', 'icon': '💾'},
        {'id': 'image', 'name': 'Images', 'icon': '🖼️'},
        {'id': 'etree', 'name': 'Live Music Archive', 'icon': '🎸'},
        {'id': 'oldtimeradio', 'name': 'Old Time Radio', 'icon': '📻'},
        {'id': 'tvarchive', 'name': 'TV Archive', 'icon': '📺'},
    ]
    
    if not collection:
        return render_template('browse.html', collections=popular_collections, items=[], collection='')
    
    params = {
        'q': f'mediatype:{collection}',
        'fl[]': ['identifier', 'title', 'description', 'mediatype', 'creator', 'date', 'downloads'],
        'sort[]': 'downloads desc',
        'rows': rows,
        'page': page,
        'output': 'json'
    }
    
    try:
        response = requests.get(ARCHIVE_SEARCH_API, params=params, timeout=15)
        data = response.json()
        items = data.get('response', {}).get('docs', [])
        total = data.get('response', {}).get('numFound', 0)
        total_pages = (total + rows - 1) // rows
    except Exception as e:
        items = []
        total_pages = 0
        print(f"Browse error: {e}")
    
    return render_template('browse.html', 
                         collections=popular_collections,
                         items=items, 
                         collection=collection,
                         page=page,
                         total_pages=total_pages)

def format_size(size):
    try:
        size = int(size)
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
    except:
        return size

app.jinja_env.filters['format_size'] = format_size

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
