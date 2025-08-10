# Maps Backend API

Backend service untuk pencarian lokasi dengan AI-powered query processing menggunakan OpenWebUI dan Nominatim geocoding.

## Fitur

- 🔍 Pencarian lokasi dengan query natural language
- 🤖 AI-powered query processing via OpenWebUI
- 🗺️ Geocoding menggunakan Nominatim
- 🌏 Support untuk query bahasa Indonesia
- 📍 Fallback mechanism untuk hasil yang lebih baik

## Setup

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Setup Environment
```bash
cp env.example .env
```

Edit `.env`:
```env
OPENWEBUI_API_URL=http://localhost:3000/api/chat/completions
OPENWEBUI_API_KEY=your_api_key_here
DEBUG=true
HOST=0.0.0.0
PORT=8000
```

### 3. Run Application
```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

## API Endpoints

- `GET /search?q=<query>&limit=<number>` - Pencarian lokasi
- `GET /health` - Health check
- `GET /test-openwebui` - Test OpenWebUI connection
- `GET /test-search` - Test search functionality

## Frontend Interface

File `index.html` menyediakan antarmuka web yang user-friendly:

- 🎨 Modern UI dengan responsive design
- 🔍 Search interface dengan model AI selection
- 📊 Result display dalam grid layout
- 🌐 Direct link ke OpenStreetMap

**Cara pakai:**
1. Buka `index.html` di browser
2. Load models AI
3. Masukkan query pencarian
4. Pilih limit hasil
5. Klik "Cari Lokasi"

## Contoh Query

**Bahasa Indonesia:**
- `restaurant terdekat`, `cafe terdekat`, `hotel terdekat`, `atm terdekat`, `rumah sakit`

**Bahasa Inggris:**
- `restaurant`, `cafe`, `hotel`, `atm`, `hospital`

## Response Format

```json
{
  "query": "restaurant",
  "results": [
    {
      "name": "Restaurant Name",
      "address": "Street, City, State, Country",
      "latitude": -6.2088,
      "longitude": 106.8456,
      "osm_link": "https://www.openstreetmap.org/..."
    }
  ],
  "ai_processed": true
}
```

## Troubleshooting

- **OpenWebUI Issues**: Pastikan service berjalan dan API key valid
- **No Results**: Coba query yang lebih spesifik
- **Environment**: Restart app setelah edit `.env`

## Security

- Jangan commit file `.env`
- Gunakan environment variables untuk production
- Rotate API keys secara berkala
