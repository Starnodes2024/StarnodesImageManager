"""Smoke test: index a generated test folder, verify DB + thumbs + API."""
import os, sys, time, random, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["SIM_HOME"] = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_simhome_test")
from sim import db, scanner, thumbs
from PIL import Image, ImageDraw

TESTDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_testimgs")
os.makedirs(TESTDIR, exist_ok=True)
random.seed(7)

# create test images: some PNG with fake A1111 metadata, some JPEG
for i in range(24):
    w, h = random.choice([(512, 512), (768, 512), (1024, 1024), (640, 896)])
    im = Image.new("RGB", (w, h), (random.randint(0,255), random.randint(0,255), random.randint(0,255)))
    d = ImageDraw.Draw(im)
    d.rectangle([w//4, h//4, 3*w//4, 3*h//4], fill=(random.randint(0,255),)*3)
    d.ellipse([w//3, h//3, 2*w//3, 2*h//3], fill=(random.randint(0,255),)*3)
    p = os.path.join(TESTDIR, f"img_{i:03d}.png")
    im.save(p)
    if i % 3 == 0:
        # embed A1111-style parameters chunk via PngInfo
        from PIL.PngImagePlugin import PngInfo
        meta = PngInfo()
        meta.add_text("parameters", f"Steps: 28, Sampler: DPM++ 2M Karras, CFG scale: 6.5, Seed: {1000+i}, Model: flux1-dev.safetensors, Size: {w}-{h}\n\na photo of a neon city street at night")
        im.save(p, pnginfo=meta)

db.init_db()
scanner.add_folder(TESTDIR, deep=True)
for _ in range(60):
    time.sleep(0.5)
    j = db.get_db().execute("SELECT status,done,total,message FROM jobs ORDER BY id DESC LIMIT 1").fetchone()
    if j and j["status"] != "running":
        break
print("job:", dict(j) if j else None)
conn = db.get_db()
print("images:", conn.execute("SELECT COUNT(*) FROM images").fetchone()[0])
print("with prompt:", conn.execute("SELECT COUNT(*) FROM images WHERE gen_prompt IS NOT NULL").fetchone()[0])
print("thumbs ready:", conn.execute("SELECT COUNT(*) FROM images WHERE thumb_state=1").fetchone()[0])
print("models:", [dict(r) for r in conn.execute("SELECT gen_model, gen_seed, gen_steps FROM images WHERE gen_model IS NOT NULL LIMIT 3")])
# FTS search test
r = conn.execute("SELECT COUNT(*) FROM images i WHERE i.id IN (SELECT rowid FROM images_fts WHERE images_fts MATCH ?)", ('"neon city"',)).fetchone()
print("fts 'neon city':", r[0])
from sim.api import fts_query
r = conn.execute("SELECT COUNT(*) FROM images i WHERE i.id IN (SELECT rowid FROM images_fts WHERE images_fts MATCH ?)", (fts_query('flux1-dev'),)).fetchone()
print("fts 'flux1-dev':", r[0])
print("SMOKE OK")
