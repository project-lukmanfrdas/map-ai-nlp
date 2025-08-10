import os
from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import httpx
from config import settings

app = FastAPI(title="Maps Backend API", version="1.0.0")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify your frontend domain
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class Place(BaseModel):
    name: str
    address: str
    latitude: float
    longitude: float
    osm_link: str

class SearchResponse(BaseModel):
    query: str
    results: list[Place]
    ai_processed: bool
    model_used: str

class ModelInfo(BaseModel):
    id: str
    name: str
    object: str
    created: int
    owned_by: str
    connection_type: str
    tags: list
    actions: list
    filters: list

class ModelsResponse(BaseModel):
    data: list[ModelInfo]

async def get_available_models() -> list[ModelInfo]:
    """Get available models from OpenWebUI"""
    try:
        async with httpx.AsyncClient(timeout=settings.AI_REQUEST_TIMEOUT) as client:
            headers = {
                "Authorization": f"Bearer {settings.OPENWEBUI_API_KEY}",
                "Content-Type": "application/json"
            }
            
            # Get models from OpenWebUI
            resp = await client.get(f"{settings.OPENWEBUI_API_URL.replace('/chat/completions', '/models')}", headers=headers)
            
            if resp.status_code == 200:
                data = resp.json()
                models = []
                
                # Process OpenWebUI models
                for model in data.get("data", []):
                    model_info = ModelInfo(
                        id=model.get("id", ""),
                        name=model.get("name", ""),
                        object=model.get("object", "model"),
                        created=model.get("created", 0),
                        owned_by=model.get("owned_by", "ollama"),
                        connection_type=model.get("connection_type", "local"),
                        tags=model.get("tags", []),
                        actions=model.get("actions", []),
                        filters=model.get("filters", [])
                    )
                    models.append(model_info)
                
                return models
            else:
                # Fallback: return default model if API fails
                return [
                    ModelInfo(
                        id="mistral-7b-instruct-v0.2.Q2_K:latest",
                        name="mistral-7b-instruct-v0.2.Q2_K:latest",
                        object="model",
                        created=1754822014,
                        owned_by="ollama",
                        connection_type="local",
                        tags=[],
                        actions=[],
                        filters=[]
                    )
                ]
                
    except Exception as e:
        print(f"Error getting models: {e}")
        # Return default model as fallback
        return [
            ModelInfo(
                id="mistral-7b-instruct-v0.2.Q2_K:latest",
                name="mistral-7b-instruct-v0.2.Q2_K:latest",
                object="model",
                created=1754822014,
                owned_by="ollama",
                connection_type="local",
                tags=[],
                actions=[],
                filters=[]
            )
        ]

async def query_openwebui(prompt: str, model: str = "mistral-7b-instruct-v0.2.Q2_K:latest") -> str:
    """Query OpenWebUI for natural language processing"""
    try:
        async with httpx.AsyncClient(timeout=settings.AI_REQUEST_TIMEOUT) as client:
            payload = {
                "messages": [{"role": "user", "content": prompt}],
                "stream": False,
                "model": model
            }
            
            headers = {
                "Authorization": f"Bearer {settings.OPENWEBUI_API_KEY}",
                "Content-Type": "application/json"
            }
            
            resp = await client.post(settings.OPENWEBUI_API_URL, json=payload, headers=headers)
            
            if resp.status_code == 200:
                data = resp.json()
                if "choices" in data and len(data["choices"]) > 0:
                    return data["choices"][0]["message"]["content"].strip()
            
            # Fallback: try without model specification
            if resp.status_code == 400:
                fallback_payload = {"messages": [{"role": "user", "content": prompt}], "stream": False}
                resp2 = await client.post(settings.OPENWEBUI_API_URL, json=fallback_payload, headers=headers)
                if resp2.status_code == 200:
                    data2 = resp2.json()
                    if "choices" in data2 and len(data2["choices"]) > 0:
                        return data2["choices"][0]["message"]["content"].strip()
            
            return prompt
                
    except Exception as e:
        print(f"OpenWebUI error: {e}")
        return prompt

def improve_search_query(query: str) -> str:
    """Improve search query for better Nominatim results"""
    translations = {
        "restaurant terdekat": "restaurant", "restoran terdekat": "restaurant",
        "makanan terdekat": "restaurant food", "warung makan": "food stall restaurant",
        "cafe terdekat": "cafe coffee", "kafe terdekat": "cafe coffee",
        "hotel terdekat": "hotel", "penginapan": "hotel accommodation",
        "atm terdekat": "atm bank", "bank terdekat": "bank",
        "rumah sakit": "hospital", "klinik": "clinic medical",
        "apotek": "pharmacy drugstore", "toko": "shop store",
        "mall": "shopping mall", "pasar": "market",
        "stasiun": "train station", "terminal": "bus terminal",
        "bandara": "airport", "pelabuhan": "port harbor"
    }
    
    query_lower = query.lower().strip()
    
    # Check for location context first
    indonesian_locations = [
        "jakarta", "jakarta selatan", "jakarta utara", "jakarta barat", 
        "jakarta timur", "jakarta pusat", "bandung", "surabaya", 
        "medan", "semarang", "yogyakarta", "makassar"
    ]
    
    # Remove location context for query improvement
    clean_query = query_lower
    for loc in indonesian_locations:
        if loc in clean_query:
            clean_query = clean_query.replace(loc, "").strip()
            break
    
    # Apply translations to clean query
    for indo, eng in translations.items():
        if indo in clean_query:
            return eng
    
    # Extract key words from clean query
    if any(word in clean_query for word in ["restaurant", "restoran"]):
        return "restaurant"
    elif any(word in clean_query for word in ["cafe", "kafe"]):
        return "cafe coffee"
    elif any(word in clean_query for word in ["hotel", "penginapan"]):
        return "hotel"
    elif any(word in clean_query for word in ["atm", "bank"]):
        return "atm bank"
    elif any(word in clean_query for word in ["makanan", "makan"]):
        return "restaurant food"
    
    return clean_query if clean_query else query

async def query_nominatim_search(query: str, limit: int = 5):
    """Search for places using Nominatim"""
    # Extract location context from query
    query_lower = query.lower()
    location_context = ""
    
    # Check for Indonesian city/area names with bounding boxes
    indonesian_locations = {
        "jakarta": {"name": "Jakarta, Indonesia", "bbox": "106.489,-6.381,107.095,-5.889"},
        "jakarta selatan": {"name": "Jakarta Selatan, Jakarta, Indonesia", "bbox": "106.783,-6.266,106.851,-6.208"},
        "jakarta utara": {"name": "Jakarta Utara, Jakarta, Indonesia", "bbox": "106.789,-6.138,106.951,-6.105"},
        "jakarta barat": {"name": "Jakarta Barat, Jakarta, Indonesia", "bbox": "106.739,-6.169,106.789,-6.138"},
        "jakarta timur": {"name": "Jakarta Timur, Jakarta, Indonesia", "bbox": "106.951,-6.266,107.095,-6.208"},
        "jakarta pusat": {"name": "Jakarta Pusat, Jakarta, Indonesia", "bbox": "106.789,-6.208,106.851,-6.169"},
        "bandung": {"name": "Bandung, West Java, Indonesia", "bbox": "107.5,-6.95,107.7,-6.8"},
        "surabaya": {"name": "Surabaya, East Java, Indonesia", "bbox": "112.6,-7.35,112.8,-7.2"},
        "medan": {"name": "Medan, North Sumatra, Indonesia", "bbox": "98.6,3.5,98.7,3.7"},
        "semarang": {"name": "Semarang, Central Java, Indonesia", "bbox": "110.4,-7.05,110.5,-6.95"},
        "yogyakarta": {"name": "Yogyakarta, Indonesia", "bbox": "110.3,-7.85,110.4,-7.75"},
        "makassar": {"name": "Makassar, South Sulawesi, Indonesia", "bbox": "119.4,-5.2,119.5,-5.1"}
    }
    
    # Find location in query
    selected_location = None
    for loc, location_info in indonesian_locations.items():
        if loc in query_lower:
            selected_location = location_info
            # Remove location from search query to focus on place type
            query = query.replace(loc, "").strip()
            break
    
    # Build search parameters
    if selected_location:
        # Search with location context and bounding box
        search_query = f"{query} {selected_location['name']}" if query else selected_location['name']
        params = {
            "q": search_query, "format": "json", "limit": limit,
            "addressdetails": 1, "extratags": 1, "namedetails": 1,
            "bounded": 1, "viewbox": selected_location['bbox']
        }
    else:
        # Global search
        search_query = query
        params = {
            "q": search_query, "format": "json", "limit": limit,
            "addressdetails": 1, "extratags": 1, "namedetails": 1
        }
    
    headers = {"User-Agent": "MyApp/1.0"}
    
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(settings.NOMINATIM_URL, params=params, headers=headers)
            
            if resp.status_code != 200:
                return []
            
            data = resp.json()
            
            # If no results with location context, try broader search
            if len(data) == 0 and selected_location:
                # Try without bounding box but with location name
                params.pop("bounded", None)
                params.pop("viewbox", None)
                resp2 = await client.get(settings.NOMINATIM_URL, params=params, headers=headers)
                if resp2.status_code == 200:
                    data = resp2.json()
            
            # If still no results, try generic search
            if len(data) == 0:
                generic_params = params.copy()
                generic_params["q"] = query.split()[0] if query.split() else "restaurant"
                resp3 = await client.get(settings.NOMINATIM_URL, params=generic_params, headers=headers)
                if resp3.status_code == 200:
                    data = resp3.json()
            
            results = []
            for item in data:
                name = item.get("display_name", "Unknown")
                lat, lon = float(item["lat"]), float(item["lon"])
                
                # Build address from components
                address = item.get("address", {})
                address_parts = []
                for key in ["road", "city", "town", "village", "state", "country"]:
                    if key in address:
                        address_parts.append(address[key])
                        if key in ["city", "town", "village"]:
                            break  # Only use one location type
                
                full_address = ", ".join(address_parts) if address_parts else name
                osm_link = f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=18/{lat}/{lon}"
                
                results.append(Place(
                    name=name, address=full_address,
                    latitude=lat, longitude=lon, osm_link=osm_link
                ))
            
            return results
    except Exception as e:
        print(f"Nominatim error: {e}")
        return []

@app.get("/models", response_model=ModelsResponse)
async def get_models():
    """Get available AI models"""
    try:
        models = await get_available_models()
        return ModelsResponse(data=models)
    except Exception as e:
        print(f"Error getting models: {e}")
        raise HTTPException(status_code=500, detail="Failed to get models")

@app.get("/search", response_model=SearchResponse)
async def search(q: str = Query(..., min_length=3), limit: int = 5, model: str = Query(..., description="AI model to use for processing")):
    """Search for places using AI-powered query processing and Nominatim geocoding"""
    try:
        # AI processing with selected model
        parsed_query = await query_openwebui(q, model)
        ai_processed = parsed_query != q
        
        # Improve query and search
        improved_query = improve_search_query(parsed_query)
        places = await query_nominatim_search(improved_query, limit=limit)
        
        # Fallback searches
        if not places:
            places = await query_nominatim_search(parsed_query, limit=limit)
            if not places:
                places = await query_nominatim_search(q, limit=limit)
                if not places:
                    raise HTTPException(status_code=404, detail="No places found")
                ai_processed = False
                parsed_query = q
        
        return SearchResponse(query=parsed_query, results=places, ai_processed=ai_processed, model_used=model)
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Search error: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@app.get("/", response_model=dict)
async def root():
    """Root endpoint with API information"""
    return {
        "message": "Maps Backend API",
        "version": "1.0.0",
        "endpoints": ["/search", "/models", "/health", "/test-openwebui", "/test-search"]
    }

@app.get("/health", response_model=dict)
async def health_check():
    """Health check endpoint"""
    from datetime import datetime
    
    # Check services
    openwebui_status = "unknown"
    nominatim_status = "unknown"
    
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            # OpenWebUI check
            headers = {"Authorization": f"Bearer {settings.OPENWEBUI_API_KEY}"}
            resp = await client.get("http://localhost:3000/api/models", headers=headers)
            openwebui_status = "healthy" if resp.status_code == 200 else "unhealthy"
            
            # Nominatim check
            resp2 = await client.get(settings.NOMINATIM_URL, params={"q": "test", "limit": 1})
            nominatim_status = "healthy" if resp2.status_code == 200 else "unhealthy"
    except Exception as e:
        openwebui_status = f"unreachable: {str(e)}"
        nominatim_status = f"unreachable: {str(e)}"
    
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "openwebui_status": openwebui_status,
        "nominatim_status": nominatim_status
    }

@app.get("/test-openwebui")
async def test_openwebui():
    """Test OpenWebUI connection"""
    try:
        result = await query_openwebui("test message")
        return {"success": True, "result": result}
    except Exception as e:
        return {"success": False, "error": str(e)}

@app.get("/test-search")
async def test_search():
    """Test search functionality"""
    test_queries = [
        "restaurant", 
        "restaurant jakarta selatan", 
        "cafe bandung", 
        "hotel surabaya", 
        "atm medan"
    ]
    results = {}
    
    for query in test_queries:
        try:
            places = await query_nominatim_search(query, limit=3)
            results[query] = {
                "success": True,
                "count": len(places),
                "query_used": query,
                "places": [{"name": p.name, "address": p.address, "lat": p.latitude, "lon": p.longitude} for p in places]
            }
        except Exception as e:
            results[query] = {"success": False, "error": str(e)}
    
    return {"test_results": results}
