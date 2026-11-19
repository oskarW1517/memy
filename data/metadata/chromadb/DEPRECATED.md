# Deprecated — do not use in V1

`data/metadata/chromadb/` exists only because the PRD folder tree lists it.

**Meme Engine V1 stores vectors in SQLite** via native **sqlite-vec** (primary) or **sqlite-vss** (fallback).  
Do not add ChromaDB clients, collections, or sync logic here unless the PRD is explicitly revised.

See `modules/database/` and README § Database & vectors.
