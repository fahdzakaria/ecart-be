"""ÉcartBE — API de comparaison de fichiers Excel.

Phase 0 : squelette FastAPI avec endpoint de santé.
Le moteur de comparaison (lib pure `ecartbe`) arrive en Phase 1,
les endpoints métier (upload, mapping, comparaison, export) en Phase 2.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="ÉcartBE",
    description="Comparateur de fichiers Excel assisté par IA",
    version="0.1.0",
)

# En dev, le front Next.js tourne sur 3020 ; en prod les appels passent
# par le proxy Next (rewrites), donc ce CORS ne sert qu'au confort de dev.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3020"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "service": "ecart-be", "version": app.version}
