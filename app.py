# Python 3.11, Flask, zsign, iOS IPA re-signer web UI
import os, uuid, shutil, subprocess, zipfile, plistlib
from pathlib import Path
from flask import Flask, request, render_template_string, send_file, jsonify, url_for
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.urandom(24)

BASE   = Path(__file__).parent
UPLOAD = BASE / "uploads"
SIGNED = BASE / "signed"
CERTS  = BASE / "certs"
for d in [UPLOAD, SIGNED, CERTS]: d.mkdir(exist_ok=True)

PROFILES = {
    "beihang": {
        "name": "Beihang University",
        "p12":  str(CERTS / "beihang.p12"),
        "prov": str(CERTS / "beihang.mobileprovision"),
        "password": "AppleP12.com",
        "team": "ZXB3TS7QD4",
        "expires": "2026-12-03",
    },
    "rakuten": {
        "name": "Rakuten Securities",
        "p12":  str(CERTS / "rakuten.p12"),
        "prov": str(CERTS / "rakuten.mobileprovision"),
        "password": "Applejr.net",
        "team": "HWK767YYMF",
        "expires": "2028-11-04",
    },
}

HTML = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>IPA Signer</title>
<style>
:root{--bg:#0d0d0f;--surface:#18181c;--border:#2a2a30;--accent:#6c63ff;--accent2:#a78bfa;--text:#e8e8ed;--muted:#6b6b7a;--success:#34d399;--error:#f87171;--radius:14px}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;background:var(--bg);color:var(--text);min-height:100dvh;padding:env(safe-area-inset-top,0px) 20px env(safe-area-inset-bottom,40px)}
.wrap{max-width:480px;margin:0 auto;padding:32px 0 60px}
.logo{font-size:22px;font-weight:700;letter-spacing:-.5px;margin-bottom:32px;background:linear-gradient(135deg,var(--accent),var(--accent2));-webkit-background-clip:text;-webkit-text-fill-color:transparent}
.logo span{font-weight:300;-webkit-text-fill-color:var(--muted)}
.card{background:var(--surface);border:1px solid var(--border);border-radius:var(--radius);padding:24px;margin-bottom:16px}
.card h2{font-size:13px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.8px;margin-bottom:16px}
.profiles{display:grid;gap:10px}
.profile-opt{display:flex;align-items:center;gap:12px;padding:14px 16px;border:1.5px solid var(--border);border-radius:10px;cursor:pointer;transition:border-color .15s,background .15s}
.profile-opt input{display:none}
.profile-opt.selected{border-color:var(--accent);background:rgba(108,99,255,.08)}
.profile-dot{width:10px;height:10px;border-radius:50%;border:2px solid var(--muted);flex-shrink:0;transition:background .15s,border-color .15s}
.profile-opt.selected .profile-dot{background:var(--accent);border-color:var(--accent)}
.profile-name{font-size:15px;font-weight:500}
.profile-meta{font-size:12px;color:var(--muted);margin-top:2px}
.drop-zone{border:2px dashed var(--border);border-radius:10px;padding:36px 20px;text-align:center;cursor:pointer;transition:border-color .2s,background .2s;position:relative}
.drop-zone input[type=file]{position:absolute;inset:0;opacity:0;cursor:pointer;width:100%;height:100%}
.drop-icon{font-size:36px;margin-bottom:10px}
.drop-label{font-size:15px;font-weight:500}
.drop-sub{font-size:13px;color:var(--muted);margin-top:4px}
.drop-zone.has-file{border-color:var(--success)}
.file-info{margin-top:12px;background:rgba(52,211,153,.08);border:1px solid rgba(52,211,153,.2);border-radius:8px;padding:10px 14px;font-size:13px;color:var(--success);display:none;word-break:break-all}
.file-info.visible{display:block}
.btn{width:100%;padding:16px;background:linear-gradient(135deg,var(--accent),var(--accent2));color:#fff;font-size:16px;font-weight:600;border:none;border-radius:12px;cursor:pointer;transition:opacity .15s,transform .1s;margin-top:4px}
.btn:active{transform:scale(.98);opacity:.9}
.btn:disabled{opacity:.4;cursor:default}
.progress-wrap{display:none;margin-top:20px}
.progress-wrap.visible{display:block}
.progress-bar-bg{background:var(--border);border-radius:99px;height:6px;overflow:hidden}
.progress-bar{height:100%;border-radius:99px;background:linear-gradient(90deg,var(--accent),var(--accent2));width:0%;transition:width .3s}
.progress-label{font-size:13px;color:var(--muted);margin-top:8px}
.result{display:none;margin-top:16px}
.result.visible{display:block}
.result-ok{background:rgba(52,211,153,.08);border:1px solid rgba(52,211,153,.25);border-radius:10px;padding:16px 18px}
.result-err{background:rgba(248,113,113,.08);border:1px solid rgba(248,113,113,.25);border-radius:10px;padding:16px 18px}
.result-title{font-size:15px;font-weight:600;margin-bottom:8px}
.result-ok .result-title{color:var(--success)}
.result-err .result-title{color:var(--error)}
.result-body{font-size:13px;color:var(--muted);line-height:1.5}
.dl-btn{display:block;margin-top:14px;padding:12px;background:var(--success);color:#0d1f17;font-size:15px;font-weight:700;border-radius:10px;text-align:center;text-decoration:none}
.warn{background:rgba(248,113,113,.08);border:1px solid rgba(248,113,113,.25);border-radius:10px;padding:12px 16px;font-size:13px;color:var(--error)}
</style>
</head>
<body>
<div class="wrap">
<div class="logo">IPA Signer <span>by Hacking Everything</span></div>

{% if missing_certs %}
<div class="warn" style="margin-bottom:16px">
  ⚠ Certificats manquants : {{ missing_certs|join(', ') }}<br>
  <span style="color:var(--muted)">Upload tes .p12 + .mobileprovision via /upload-cert</span>
</div>
{% endif %}

<div class="card">
  <h2>Profil de signature</h2>
  <div class="profiles" id="profiles">
    {% for pid, p in profiles.items() %}
    <label class="profile-opt {% if loop.first %}selected{% endif %}" data-pid="{{ pid }}">
      <input type="radio" name="profile" value="{{ pid }}" {% if loop.first %}checked{% endif %}>
      <div class="profile-dot"></div>
      <div>
        <div class="profile-name">{{ p.name }}</div>
        <div class="profile-meta">Team: {{ p.team }} · Expire: {{ p.expires }}</div>
      </div>
    </label>
    {% endfor %}
  </div>
</div>

<div class="card">
  <h2>Fichier IPA</h2>
  <div class="drop-zone" id="dropZone">
    <input type="file" id="ipaFile" accept=".ipa">
    <div class="drop-icon">📦</div>
    <div class="drop-label">Appuie pour choisir un .ipa</div>
    <div class="drop-sub">Depuis Fichiers iPhone</div>
  </div>
  <div class="file-info" id="fileInfo"></div>
</div>

<button class="btn" id="signBtn" disabled>Signer l'IPA</button>

<div class="progress-wrap" id="progressWrap">
  <div class="progress-bar-bg"><div class="progress-bar" id="progressBar"></div></div>
  <div class="progress-label" id="progressLabel">Envoi en cours…</div>
</div>
<div class="result" id="result"></div>
</div>

<script>
let selectedFile=null,selectedPid=document.querySelector('input[name=profile]:checked')?.value||"rakuten";
document.querySelectorAll(".profile-opt").forEach(o=>{
  o.addEventListener("click",()=>{
    document.querySelectorAll(".profile-opt").forEach(x=>x.classList.remove("selected"));
    o.classList.add("selected");o.querySelector("input").checked=true;selectedPid=o.dataset.pid;
  });
});
document.getElementById("ipaFile").addEventListener("change",e=>handleFile(e.target.files[0]));
function handleFile(f){
  if(!f||!f.name.endsWith(".ipa")){alert("Fichier .ipa requis");return;}
  selectedFile=f;
  document.getElementById("dropZone").classList.add("has-file");
  const fi=document.getElementById("fileInfo");
  fi.textContent="✓ "+f.name+" ("+(f.size/1024/1024).toFixed(1)+" MB)";
  fi.classList.add("visible");
  document.getElementById("signBtn").disabled=false;
}
document.getElementById("signBtn").addEventListener("click",async()=>{
  if(!selectedFile)return;
  document.getElementById("signBtn").disabled=true;
  document.getElementById("progressWrap").classList.add("visible");
  document.getElementById("result").classList.remove("visible");
  setProgress(10,"Envoi de l'IPA…");
  const fd=new FormData();fd.append("ipa",selectedFile);fd.append("profile",selectedPid);
  const xhr=new XMLHttpRequest();
  xhr.upload.onprogress=e=>{if(e.lengthComputable)setProgress(Math.round(e.loaded/e.total*60),"Envoi en cours…");};
  xhr.onload=()=>{
    setProgress(90,"Signature…");
    let data;try{data=JSON.parse(xhr.responseText);}catch{data={ok:false,error:xhr.responseText};}
    setTimeout(()=>{setProgress(100,"Terminé");document.getElementById("progressWrap").classList.remove("visible");showResult(data);document.getElementById("signBtn").disabled=false;},400);
  };
  xhr.onerror=()=>{document.getElementById("progressWrap").classList.remove("visible");showResult({ok:false,error:"Erreur réseau"});document.getElementById("signBtn").disabled=false;};
  xhr.open("POST","/sign");xhr.send(fd);
});
function setProgress(p,l){document.getElementById("progressBar").style.width=p+"%";document.getElementById("progressLabel").textContent=l;}
function showResult(d){
  const div=document.getElementById("result");
  div.innerHTML=d.ok
    ?`<div class="result-ok"><div class="result-title">✓ Signé avec succès</div><div class="result-body">${d.filename}</div><a class="dl-btn" href="${d.dl_url}" download="${d.filename}">⬇ Télécharger l'IPA signé</a></div>`
    :`<div class="result-err"><div class="result-title">✗ Erreur</div><div class="result-body">${d.error}</div></div>`;
  div.classList.add("visible");
}
</script>
</body>
</html>"""

def missing_certs():
    out = []
    for pid, p in PROFILES.items():
        if not Path(p["p12"]).exists(): out.append(f"{pid}.p12")
        if not Path(p["prov"]).exists(): out.append(f"{pid}.mobileprovision")
    return out

def sign(ipa_in, ipa_out, profile):
    zsign = shutil.which("zsign")
    if not zsign: return False, "zsign introuvable"
    if not Path(profile["p12"]).exists(): return False, f"p12 manquant"
    if not Path(profile["prov"]).exists(): return False, f"mobileprovision manquant"
    r = subprocess.run([
        zsign, "-k", profile["p12"], "-p", profile["password"],
        "-m", profile["prov"], "-o", ipa_out, "-z", "9", ipa_in
    ], capture_output=True, text=True, timeout=180)
    return (True, "") if r.returncode == 0 else (False, r.stderr or r.stdout)

@app.route("/")
def index():
    profiles_safe = {k: {kk: vv for kk, vv in v.items() if kk != "password"} for k, v in PROFILES.items()}
    return render_template_string(HTML, profiles=profiles_safe, missing_certs=missing_certs())

@app.route("/sign", methods=["POST"])
def sign_route():
    if "ipa" not in request.files: return jsonify({"ok": False, "error": "Aucun fichier"}), 400
    f   = request.files["ipa"]
    pid = request.form.get("profile", "rakuten")
    if pid not in PROFILES: return jsonify({"ok": False, "error": "Profil inconnu"}), 400
    if not f.filename.endswith(".ipa"): return jsonify({"ok": False, "error": ".ipa requis"}), 400
    job   = uuid.uuid4().hex[:12]
    fname = secure_filename(f.filename)
    ipa_in  = str(UPLOAD / f"{job}_{fname}")
    ipa_out = str(SIGNED / f"{job}_signed_{fname}")
    f.save(ipa_in)
    ok, err = sign(ipa_in, ipa_out, PROFILES[pid])
    try: os.remove(ipa_in)
    except: pass
    if not ok: return jsonify({"ok": False, "error": err}), 500
    return jsonify({"ok": True, "job_id": job, "filename": f"signed_{fname}",
                    "dl_url": url_for("download", job_id=job, filename=f"signed_{fname}")})

@app.route("/download/<job_id>/<filename>")
def download(job_id, filename):
    fname = secure_filename(filename)
    orig  = fname[len("signed_"):] if fname.startswith("signed_") else fname
    path  = SIGNED / f"{job_id}_signed_{orig}"
    if not path.exists(): return "Introuvable", 404
    return send_file(str(path), as_attachment=True, download_name=fname)

@app.route("/upload-cert", methods=["GET", "POST"])
def upload_cert():
    if request.method == "POST":
        for key in ["p12", "prov"]:
            if key in request.files:
                f = request.files[key]
                pid = request.form.get("profile", "rakuten")
                ext = ".p12" if key == "p12" else ".mobileprovision"
                f.save(str(CERTS / f"{pid}{ext}"))
        return jsonify({"ok": True})
    return """<html><body style="background:#0d0d0f;color:#e8e8ed;font-family:-apple-system;padding:30px">
    <h2>Upload certificats</h2>
    <form method="POST" enctype="multipart/form-data">
      Profil: <select name="profile"><option value="beihang">Beihang</option><option value="rakuten">Rakuten</option></select><br><br>
      .p12: <input type="file" name="p12"><br><br>
      .mobileprovision: <input type="file" name="prov"><br><br>
      <button type="submit">Upload</button>
    </form></body></html>"""

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
