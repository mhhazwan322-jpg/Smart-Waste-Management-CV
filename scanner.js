(() => {
  const $ = (id) => document.getElementById(id);
  const video = $("video"), statusEl = $("status");
  const startBtn = $("startBtn"), scanBtn = $("scanBtn"), autoScan = $("autoScan");
  const resultEl = $("result");

  let model = null, stream = null, busy = false, timer = null;
  let current = null; // last classification shown

  const setStatus = (t) => (statusEl.textContent = t);

  async function loadModel() {
    if (model) return model;
    setStatus("Loading AI model (first time only)…");
    model = await mobilenet.load({ version: 2, alpha: 1.0 });
    return model;
  }

  async function startCamera() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setStatus("Camera needs HTTPS. Open the https:// link from Codespaces, or use “Use photo”.");
      return;
    }
    try {
      startBtn.disabled = true;
      stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 } },
        audio: false,
      });
      video.srcObject = stream;
      await video.play();
      await loadModel();
      scanBtn.disabled = false;
      autoScan.disabled = false;
      startBtn.textContent = "Camera on";
      setStatus("Point at one item and tap “Scan item”");
    } catch (err) {
      startBtn.disabled = false;
      setStatus("Camera error: " + err.message + ". You can still use “Use photo”.");
    }
  }

  async function classifyElement(el, source) {
    if (busy) return;
    busy = true;
    try {
      await loadModel();
      const preds = await model.classify(el, 8);
      const res = await fetch("/api/classify", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ predictions: preds }),
      }).then((r) => r.json());
      res.source = source;
      show(res);
    } catch (e) {
      setStatus("Scan failed: " + e.message);
    } finally {
      busy = false;
    }
  }

  function show(res) {
    current = res;
    resultEl.classList.remove("hidden");
    resultEl.dataset.cat = res.category;
    const badge = $("resBadge");
    if (res.category === "unknown") badge.textContent = "❓ Not sure";
    else if (res.recyclable) badge.textContent = "♻️ Recyclable";
    else if (res.stream === "compost") badge.textContent = "🌱 Compostable (not recyclable)";
    else badge.textContent = "🗑️ Non-recyclable";
    $("resName").textContent = res.name;
    const pct = res.confidence != null ? ` · ${Math.round(res.confidence * 100)}% sure` : "";
    $("resLabel").textContent = res.label ? `Looks like: ${res.label}${pct}` : "";
    $("resBin").textContent = res.bin ? "Bin: " + res.bin : "";
    $("resTip").textContent = res.tip || "";
    $("logBtn").disabled = res.category === "unknown";
    $("logBtn").textContent = "Log this item";
    if (navigator.vibrate) navigator.vibrate(60);
  }

  async function log(category, corrected) {
    const info = window.CATEGORIES[category];
    const body = {
      category,
      label: current && current.label,
      confidence: corrected ? null : current && current.confidence,
      source: (current && current.source) || "camera",
      corrected,
    };
    const r = await fetch("/api/scans", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (r.ok) {
      show({ ...current, category, ...info, confidence: corrected ? 1 : current.confidence });
      $("logBtn").textContent = "Logged ✓";
      $("logBtn").disabled = true;
    } else {
      setStatus("Could not save scan");
    }
  }

  // ---- events ----
  startBtn.addEventListener("click", startCamera);
  scanBtn.addEventListener("click", () => classifyElement(video, "camera"));

  autoScan.addEventListener("change", () => {
    clearInterval(timer);
    if (autoScan.checked) timer = setInterval(() => classifyElement(video, "camera"), 1500);
  });

  $("logBtn").addEventListener("click", () => current && log(current.category, false));

  $("fixChips").addEventListener("click", (e) => {
    const cat = e.target.dataset && e.target.dataset.cat;
    if (cat) log(cat, true);
  });

  $("photoInput").addEventListener("change", (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const img = $("photoPreview");
    img.onload = () => classifyElement(img, "photo");
    img.src = URL.createObjectURL(file);
    setStatus("Analysing photo…");
  });

  $("lookupForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const q = $("lookupInput").value.trim();
    if (!q) return;
    const r = await fetch("/api/lookup?q=" + encodeURIComponent(q));
    if (r.ok) {
      const res = await r.json();
      res.source = "manual";
      show(res);
    } else {
      show({
        category: "unknown", name: "Not sure", label: q, confidence: 0,
        tip: "No match. Use “Wrong? Choose the correct type” below to log it yourself.",
      });
    }
  });

  window.addEventListener("beforeunload", () => {
    if (stream) stream.getTracks().forEach((t) => t.stop());
  });
})();
